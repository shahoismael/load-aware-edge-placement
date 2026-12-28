package com.github.hennas.eisim.defaultclasses;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import org.jgrapht.GraphPath;

import com.github.hennas.eisim.EisimSimulationParameters;
import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.network.InfrastructureGraph;
import com.github.hennas.eisim.core.network.NetworkLink;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters.TYPES;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;
import com.github.hennas.eisim.core.taskorchestrator.Orchestrator;

/**
 * All placement rules of the study. The rule is set with {@code -Drule}.
 * <p>
 * Every rule that reads load uses the same estimate of the completion time of a
 * task at a node: network time, waiting time and execution time. Waiting time is
 * the unfinished work ahead of the task divided by the speed of the node.
 * <pre>
 *  severity selects the tier
 *   pinned        Low to devices, Medium to edge, High to cloud
 *   pinned-edge   Low to devices, Medium to cloud, High to edge
 *   escalate      as pinned; a task predicted to be late moves up (device, edge, cloud)
 *   recourse      as pinned; High may fall back to edge and Medium to devices
 *  severity acts on load-aware placement
 *   yield         Low takes the slowest node within its time budget (-Dbudget)
 *   reserve       load-aware, but only High tasks may use the cloud
 *   load-aware with -Dqueue=high-first: High tasks are served first at every node
 *  severity is ignored, load is read
 *   load-aware    fastest node over all tiers
 *   no-devices    fastest node over edge and cloud
 *   edge          fastest edge datacentre
 *  neither severity nor load is read
 *   idle-speed    fastest node if every node were idle
 *   random-device random device in range
 *   random-edge   random edge datacentre
 *   own-device    the device that created the task
 * </pre>
 * A rule places every task for which a node is in reach, even when the deadline
 * cannot be met.
 */
public class PlacementRules extends Orchestrator {

    protected static final String RULE = System.getProperty("rule");
    protected static final double BUDGET = Double.parseDouble(System.getProperty("budget", "0.85"));
    /** Seconds for which one reading of a node's load is reused. 0 reads it every time. */
    protected static final double REFRESH = Double.parseDouble(System.getProperty("refresh", "0"));
    /** Share of the devices that run tasks of other devices. */
    protected static final double SHARE = Double.parseDouble(System.getProperty("share", "1"));

    protected final List<Integer> devices = new ArrayList<>();
    protected final List<Integer> edges = new ArrayList<>();
    protected int cloud = -1;
    protected final Random random = new Random(7919L * EisimSimulationParameters.seed + 17);
    protected final Map<Integer, double[]> readings = new HashMap<>();
    protected final Map<Long, Integer> hops = new HashMap<>();
    protected final Map<Integer, double[]> predicted = new HashMap<>();

    public PlacementRules(SimulationManager simulationManager) {
        super(simulationManager);
        if (!"ALL".equals(architectureName)) {
            throw new IllegalArgumentException("orchestration_architectures must be ALL");
        }
        Random owners = new Random(104729L * EisimSimulationParameters.seed + 31);
        for (int i = 0; i < nodeList.size(); i++) {
            ComputingNode n = nodeList.get(i);
            if (n.getType() == TYPES.EDGE_DEVICE) {
                if (owners.nextDouble() < SHARE) {
                    devices.add(i);
                }
            } else if (n.getType() == TYPES.CLOUD) {
                cloud = i;
            } else if (n.getMipsPerCore() > 1) {      // access points do not execute tasks
                edges.add(i);
            }
        }
        System.out.printf("[PlacementRules] rule=%s budget=%.2f refresh=%.1f share=%.2f devices=%d edge=%d%n",
                RULE, BUDGET, REFRESH, SHARE, devices.size(), edges.size());
    }

    // ------------------------------------------------------------------ rules

    @Override
    protected int findComputingNode(String[] layers, Task task) {
        int severity = LoadReportingNode.rank(task);      // 0 High, 1 Medium, 2 Low
        switch (RULE) {
            case "pinned":
                return bestIn(tierFor(severity), task, true);
            case "pinned-edge":
                return bestIn(severity == 0 ? TYPES.EDGE_DATACENTER
                        : severity == 1 ? TYPES.CLOUD : TYPES.EDGE_DEVICE, task, true);
            case "escalate":
                return firstInTime(task, severity == 0 ? new TYPES[] {TYPES.CLOUD}
                        : severity == 1 ? new TYPES[] {TYPES.EDGE_DATACENTER, TYPES.CLOUD}
                        : new TYPES[] {TYPES.EDGE_DEVICE, TYPES.EDGE_DATACENTER, TYPES.CLOUD});
            case "recourse":
                return firstInTime(task, severity == 0 ? new TYPES[] {TYPES.CLOUD, TYPES.EDGE_DATACENTER}
                        : severity == 1 ? new TYPES[] {TYPES.EDGE_DATACENTER, TYPES.EDGE_DEVICE}
                        : new TYPES[] {TYPES.EDGE_DEVICE});
            case "yield":
                return severity == 2 ? slowestInBudget(task) : best(task, true, true, true, true);
            case "reserve":
                return best(task, true, true, severity == 0, true);
            case "load-aware":
                return best(task, true, true, true, true);
            case "no-devices":
                return best(task, false, true, true, true);
            case "edge":
                return bestIn(TYPES.EDGE_DATACENTER, task, true);
            case "idle-speed":
                return best(task, true, true, true, false);
            case "random-device": {
                List<Integer> near = inRange(task);
                return near.isEmpty() ? -1 : near.get(random.nextInt(near.size()));
            }
            case "random-edge":
                return edges.get(random.nextInt(edges.size()));
            case "own-device":
                return ownIndex(task.getEdgeDevice());
            default:
                throw new IllegalArgumentException("Unknown -Drule='" + RULE + "'");
        }
    }

    protected final Map<Integer, Integer> indexOf = new HashMap<>();

    protected int ownIndex(ComputingNode own) {
        return indexOf.computeIfAbsent(own.getId(), k -> nodeList.indexOf(own));
    }

    protected static TYPES tierFor(int severity) {
        return severity == 0 ? TYPES.CLOUD : severity == 1 ? TYPES.EDGE_DATACENTER : TYPES.EDGE_DEVICE;
    }

    /** Devices within range of the creator of the task, in node order. */
    protected List<Integer> inRange(Task task) {
        ComputingNode own = task.getEdgeDevice();
        List<Integer> near = new ArrayList<>();
        for (int i : candidates(own)) {
            ComputingNode n = nodeList.get(i);
            if (n != own && !n.isDead() && sameLocation(n, own, SimulationParameters.edgeDevicesRange)) {
                near.add(i);
            }
        }
        return near;
    }

    /*
     * Checking 4,000 distances for every task is slow. Devices are therefore sorted
     * into square cells every CELL_AGE seconds. A cell is wide enough that a device in
     * range now cannot have been outside the neighbouring cells when they were filled.
     */
    protected static final double CELL_AGE = 5.0;
    protected static final double MAX_SPEED = 2.0;     // m/s, above the fastest device
    protected final double cellSize = SimulationParameters.edgeDevicesRange + 2 * MAX_SPEED * (CELL_AGE + 1);
    protected final Map<Long, List<Integer>> cells = new HashMap<>();
    protected final Map<Integer, Long> cellOf = new HashMap<>();
    protected double cellsFilled = -1e9;

    /** -Dcheckrange=true tests every device instead. Same result, slow. */
    protected static final boolean TEST_ALL = Boolean.getBoolean("checkrange");

    protected List<Integer> candidates(ComputingNode own) {
        if (TEST_ALL) {
            return devices;
        }
        double now = simulationManager.getSimulation().clock();
        if (now - cellsFilled >= CELL_AGE) {
            cells.clear();
            cellOf.clear();
            for (int i = 0; i < nodeList.size(); i++) {
                ComputingNode n = nodeList.get(i);
                if (n.getType() == TYPES.EDGE_DEVICE) {
                    long x = (long) Math.floor(n.getMobilityModel().getCurrentLocation().getXPos() / cellSize);
                    long y = (long) Math.floor(n.getMobilityModel().getCurrentLocation().getYPos() / cellSize);
                    cellOf.put(n.getId(), x * 100000 + y);
                }
            }
            for (int i : devices) {
                cells.computeIfAbsent(cellOf.get(nodeList.get(i).getId()), k -> new ArrayList<>()).add(i);
            }
            cellsFilled = now;
        }
        long c = cellOf.get(own.getId());
        List<Integer> out = new ArrayList<>();
        for (int dx = -1; dx <= 1; dx++) {
            for (int dy = -1; dy <= 1; dy++) {
                out.addAll(cells.getOrDefault(c + dx * 100000L + dy, List.of()));
            }
        }
        java.util.Collections.sort(out);
        return out;
    }

    protected List<Integer> nodesOf(TYPES tier, Task task) {
        return tier == TYPES.EDGE_DEVICE ? inRange(task) : tier == TYPES.EDGE_DATACENTER ? edges : List.of(cloud);
    }

    /** Node of one tier with the shortest estimated completion time, or -1. */
    protected int bestIn(TYPES tier, Task task, boolean readLoad) {
        int best = -1;
        double bestTime = Double.MAX_VALUE;
        for (int i : nodesOf(tier, task)) {
            double t = completion(i, task, readLoad);
            if (t < bestTime) {
                bestTime = t;
                best = i;
            }
        }
        return best;
    }

    protected int best(Task task, boolean useDevices, boolean useEdge, boolean useCloud, boolean readLoad) {
        int best = -1;
        double bestTime = Double.MAX_VALUE;
        for (int i : new int[] {
                useDevices ? bestIn(TYPES.EDGE_DEVICE, task, readLoad) : -1,
                useEdge ? bestIn(TYPES.EDGE_DATACENTER, task, readLoad) : -1,
                useCloud ? cloud : -1}) {
            if (i != -1 && completion(i, task, readLoad) < bestTime) {
                bestTime = completion(i, task, readLoad);
                best = i;
            }
        }
        return best;
    }

    /** First tier of the chain that is predicted to meet the deadline, else the first tier. */
    protected int firstInTime(Task task, TYPES[] chain) {
        for (TYPES tier : chain) {
            int i = bestIn(tier, task, true);
            if (i != -1 && completion(i, task, true) <= task.getMaxLatency()) {
                return i;
            }
        }
        return bestIn(chain[0], task, true);
    }

    /** Of the best nodes of the three tiers, the slowest one within the budget, else the fastest. */
    protected int slowestInBudget(Task task) {
        int slowest = -1;
        double slowestTime = -1;
        for (TYPES tier : new TYPES[] {TYPES.EDGE_DEVICE, TYPES.EDGE_DATACENTER, TYPES.CLOUD}) {
            int i = bestIn(tier, task, true);
            if (i == -1) {
                continue;
            }
            double t = completion(i, task, true);
            if (t <= BUDGET * task.getMaxLatency() && t > slowestTime) {
                slowestTime = t;
                slowest = i;
            }
        }
        return slowest != -1 ? slowest : best(task, true, true, true, true);
    }

    // --------------------------------------------------------------- estimate

    protected double completion(int i, Task task, boolean readLoad) {
        ComputingNode n = nodeList.get(i);
        return networkTime(n, task) + task.getLength() / n.getMipsPerCore() + (readLoad ? waiting(i, task) : 0.0);
    }

    protected double waiting(int i, Task task) {
        LoadReportingNode n = (LoadReportingNode) nodeList.get(i);
        if (REFRESH <= 0) {
            return n.waitFor(task);
        }
        double now = simulationManager.getSimulation().clock();
        double[] r = readings.computeIfAbsent(i, k -> new double[] {-1e9, 0});
        if (now - r[0] >= REFRESH) {
            r[0] = now;
            r[1] = n.waitFor(task);
        }
        return r[1];
    }

    /** Transfer of the request and the result over an uncongested path, plus link delays. */
    protected double networkTime(ComputingNode n, Task task) {
        ComputingNode own = task.getEdgeDevice();
        if (n == own) {
            return 0.0;
        }
        double bits = task.getFileSizeInBits() + task.getOutputSizeInBits();
        double wifi = 2 * SimulationParameters.wifiLatency + bits / SimulationParameters.wifiBandwidthBitsPerSecond;
        if (n.getType() == TYPES.EDGE_DEVICE) {
            return wifi;
        }
        if (n.getType() == TYPES.CLOUD) {
            // The topology has two wide-area links in each direction: device, router, cloud.
            return 2 * (2 * SimulationParameters.wanLatency + bits / SimulationParameters.wanBandwidthBitsPerSecond);
        }
        InfrastructureGraph g = simulationManager.getDataCentersManager().getTopology();
        ComputingNode access = own.getCurrentUpLink().getDst();
        long id = g.getUniqueId(access.getId(), n.getId());
        int h = hops.computeIfAbsent(id, k -> {
            GraphPath<ComputingNode, NetworkLink> p = g.getPathsMap().get(k);
            return p.getEdgeList().size();
        });
        return wifi + h * (2 * SimulationParameters.manLatency + bits / SimulationParameters.manBandwidthBitsPerSecond);
    }

    // -------------------------------------------------------------- simulator

    @Override
    protected void assignTaskToComputingNode(Task task, String[] layers) {
        int i = findComputingNode(layers, task);
        if (i == -1) {
            return;
        }
        ComputingNode node = nodeList.get(i);
        predicted.put(task.getId(), new double[] {networkTime(node, task), ((LoadReportingNode) node).waitFor(task)});
        task.setOffloadingDestination(node);
        ((EisimTask) task).setIntermediateOffloadingDestination(node);
    }

    @Override
    public void resultsReturned(Task task) {
        OutcomeLog.record(task, predicted.remove(task.getId()));
    }

    @Override
    protected void startInternal() {
    }

    @Override
    protected void onSimulationEnd() {
        String stem = simulationManager.getSimulationLogger().getFileName("");
        OutcomeLog.write(new java.io.File(stem).getParentFile(), simulationManager.getScenario().getDevicesCount());
    }

    @Override
    protected void processEvent(Event e) {
    }
}

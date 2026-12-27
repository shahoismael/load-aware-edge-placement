package com.github.hennas.eisim.defaultclasses;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;
import com.github.hennas.eisim.core.taskorchestrator.Orchestrator;

/**
 * Offline plan: placement fixed before the run.
 * <p>
 * Each device is assigned to its nearest mist neighbour in range and to the reachable
 * edge datacentre that carries the fewest devices so far. Classes use the same tiers
 * as in {@link SeverityAwareOrchestrator}. At run time the plan is only looked up. The
 * rule never reads queues, load or availability and never revises an assignment.
 */
public class OfflineOrchestratorV2 extends Orchestrator {

    /** Medium-class task length and deadline, from applications.xml. */
    protected static final double MEDIUM_MI = 4000.0;
    protected static final double MEDIUM_DEADLINE = 1.0;

    protected static final String TYPE_LOW = "App_Low";
    protected static final String TYPE_MEDIUM = "App_Medium";
    protected static final String TYPE_HIGH = "App_High";

    /** deviceId -> {mistIndex, edgeIndex, cloudIndex}, computed once, never revised. */
    protected final Map<Integer, int[]> plan = new HashMap<>();

    protected List<Integer> mistNodes = new ArrayList<>();
    protected List<Integer> edgeNodes = new ArrayList<>();
    protected int cloudIndex = -1;
    protected int planned = 0, unreachableEdge = 0, unreachableMist = 0;

    public OfflineOrchestratorV2(SimulationManager simulationManager) {
        super(simulationManager);
        if (!"ALL".equals(this.architectureName)) {
            throw new IllegalArgumentException(getClass().getSimpleName()
                + " requires orchestration_architectures=ALL, but found '"
                + this.architectureName + "'.");
        }
        for (int i = 0; i < this.nodeList.size(); i++) {
            ComputingNode n = this.nodeList.get(i);
            if (n.isSensor()) continue;
            if (n.getType() == SimulationParameters.TYPES.EDGE_DEVICE) mistNodes.add(i);
            else if (n.getType() == SimulationParameters.TYPES.EDGE_DATACENTER) edgeNodes.add(i);
            else if (n.getType() == SimulationParameters.TYPES.CLOUD && cloudIndex == -1) cloudIndex = i;
        }
        System.out.printf("[OfflineOrchestratorV2] topology-aware offline plan: "
            + "Mist=%d Edge=%d Cloud=%s%n", mistNodes.size(), edgeNodes.size(), cloudIndex);
        if (mistNodes.isEmpty() || edgeNodes.isEmpty() || cloudIndex == -1) {
            throw new IllegalStateException(getClass().getSimpleName() + " - a tier has no nodes.");
        }
    }

    /**
     * Builds the whole plan once, before any task is dispatched.
     * <p>
     * Mist: nearest in-range peer device. Edge: least-loaded reachable peripheral
     * datacentre, so expected demand is spread across the tier rather than piling
     * onto whichever datacentre happens to be closest. Cloud: the cloud node.
     * <p>
     * This uses only static information
     * and never runtime state.
     */
    protected void buildPlan() {
        double range = SimulationParameters.edgeDevicesRange;
        double dcRange = SimulationParameters.edgeDataCentersRange;

        List<Integer> peripheral = new ArrayList<>();
        for (int idx : edgeNodes) {
            ComputingNode c = this.nodeList.get(idx);
            // A plan may only assign devices to datacentres
            // that can execute the Medium-class task the plan sends them. The
            // 1 MIPS LAN attachment points are peripheral but not executable.
            if (c.isPeripheral() && c.getMipsPerCore() >= MEDIUM_MI / MEDIUM_DEADLINE) {
                peripheral.add(idx);
            }
        }
        System.out.printf("[OfflineOrchestratorV2] executable peripheral Edge DCs: %d of %d%n",
            peripheral.size(), edgeNodes.size());
        if (peripheral.isEmpty()) peripheral = edgeNodes;

        Map<Integer, Integer> edgeLoad = new HashMap<>();
        for (int idx : peripheral) edgeLoad.put(idx, 0);

        for (int di : mistNodes) {
            ComputingNode device = this.nodeList.get(di);

            int bestMist = -1;
            double bestMistD = Double.MAX_VALUE;
            for (int idx : mistNodes) {
                if (idx == di) continue;
                ComputingNode n = this.nodeList.get(idx);
                if (n.isSensor()) continue;
                double d = n.getMobilityModel().distanceTo(device);
                if (d <= range && d < bestMistD) { bestMistD = d; bestMist = idx; }
            }
            if (bestMist == -1) unreachableMist++;

            // Among reachable peripheral datacentres pick the one carrying the
            // fewest devices so far; ties break on distance.
            int bestEdge = -1;
            int bestLoad = Integer.MAX_VALUE;
            double bestEdgeD = Double.MAX_VALUE;
            boolean anyReachable = false;
            for (int idx : peripheral) {
                double d = device.getMobilityModel().distanceTo(this.nodeList.get(idx));
                if (d > dcRange) continue;
                anyReachable = true;
                int load = edgeLoad.get(idx);
                if (load < bestLoad || (load == bestLoad && d < bestEdgeD)) {
                    bestLoad = load; bestEdgeD = d; bestEdge = idx;
                }
            }
            if (!anyReachable) {
                unreachableEdge++;
                for (int idx : peripheral) {          // globally least-loaded fallback
                    int load = edgeLoad.get(idx);
                    if (load < bestLoad) { bestLoad = load; bestEdge = idx; }
                }
            }
            edgeLoad.put(bestEdge, edgeLoad.get(bestEdge) + 1);

            plan.put(device.getId(), new int[]{bestMist, bestEdge, cloudIndex});
            planned++;
        }

        int mn = Integer.MAX_VALUE, mx = 0;
        for (int v : edgeLoad.values()) { mn = Math.min(mn, v); mx = Math.max(mx, v); }
        System.out.printf("[OfflineOrchestratorV2] plan frozen for %d devices across %d "
            + "peripheral Edge DCs (devices per DC: min %d, max %d); "
            + "%d without an in-range Mist peer, %d without a reachable Edge DC%n",
            planned, peripheral.size(), mn, mx, unreachableMist, unreachableEdge);
    }

    protected int[] planFor(ComputingNode device) {
        if (plan.isEmpty()) buildPlan();
        int[] p = plan.get(device.getId());
        if (p == null) {                 // device absent at plan time
            p = new int[]{-1, edgeNodes.get(0), cloudIndex};
            plan.put(device.getId(), p);
        }
        return p;
    }

    @Override
    protected void assignTaskToComputingNode(Task task, String[] architectureLayers) {
        int nodeIndex = findComputingNode(architectureLayers, task);
        if (nodeIndex != -1) {
            ComputingNode node = this.nodeList.get(nodeIndex);
            try { checkComputingNode(node); } catch (Exception e) { e.printStackTrace(); }
            task.setOffloadingDestination(node);
            ((EisimTask) task).setIntermediateOffloadingDestination(node);
        }
    }

    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        int[] p = planFor(task.getEdgeDevice());
        String type = task.getType();
        // Fixed lookup only. No queue inspection, no availability check, no
        // escalation: that absence is what makes this policy offline.
        if (TYPE_LOW.equals(type))    return p[0] != -1 ? p[0] : p[1];
        if (TYPE_MEDIUM.equals(type)) return p[1];
        if (TYPE_HIGH.equals(type))   return p[2];
        throw new IllegalArgumentException(getClass().getSimpleName()
            + " - unknown task type '" + type + "'.");
    }

    /**
     * Records the outcome of every returned task against its severity class.
     * Per-class completion is measured here rather than inferred from the
     * execution tier, which only equals the class for the tier-pinned policy.
     */
    @Override
    public void resultsReturned(Task task) {
        ClassCounters.record(task, task.getStatus() == Task.Status.SUCCESS);
    }

    @Override protected void startInternal() { }

    @Override
    protected void onSimulationEnd() {
        System.out.printf("[OfflineOrchestratorV2] planned %d devices; "
            + "%d had no in-range Mist peer, %d had no in-range peripheral Edge DC%n",
            planned, unreachableMist, unreachableEdge);
        String stem = simulationManager.getSimulationLogger().getFileName("");
        java.io.File parent = new java.io.File(stem).getParentFile();
        ClassCounters.dump(
            parent != null ? parent.getAbsolutePath() : ".",
            getClass().getSimpleName(),
            simulationManager.getScenario().getDevicesCount());
    }
    @Override protected void processEvent(Event e) { }
}

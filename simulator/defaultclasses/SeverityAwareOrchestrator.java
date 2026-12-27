package com.github.hennas.eisim.defaultclasses;

import java.util.ArrayList;
import java.util.List;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;
import com.github.hennas.eisim.core.taskorchestrator.Orchestrator;

/**
 * Severity-pinned placement: Low to mist, Medium to edge, High to cloud.
 * <p>
 * Within the tier of its class a task goes to the feasible node with the shortest
 * queue. With {@code -Descalation=off} a task that has no feasible node there stays
 * unplaced. With {@code -Descalation=on} it may move up, from mist to edge and from
 * edge to cloud, which is the unbounded escalation experiment.
 * <p>
 * Requires orchestration_architectures=ALL in simulation_parameters.properties, so
 * that the node list holds mist, edge and cloud nodes.
 */
public class SeverityAwareOrchestrator extends Orchestrator {

    // Maps severity-tier task types to their target computing-node type
    protected static final String TYPE_LOW = "App_Low";
    protected static final String TYPE_MEDIUM = "App_Medium";
    protected static final String TYPE_HIGH = "App_High";

    public SeverityAwareOrchestrator(SimulationManager simulationManager) {
        super(simulationManager);
        if (!"ALL".equals(this.architectureName)) {
            throw new IllegalArgumentException(getClass().getSimpleName()
                + " requires orchestration_architectures=ALL, but found '"
                + this.architectureName + "'. Please update simulation_parameters.properties.");
        }

        // DIAGNOSTIC: print composition of nodeList to verify Mist/Edge/Cloud nodes
        // are actually present as expected.
        int mistCount = 0, edgeCount = 0, cloudCount = 0, otherCount = 0;
        for (ComputingNode node : this.nodeList) {
            if (node.getType() == SimulationParameters.TYPES.EDGE_DEVICE) mistCount++;
            else if (node.getType() == SimulationParameters.TYPES.EDGE_DATACENTER) edgeCount++;
            else if (node.getType() == SimulationParameters.TYPES.CLOUD) cloudCount++;
            else otherCount++;
        }
        System.out.println("[DIAGNOSTIC] SeverityAwareOrchestrator nodeList composition: "
            + "Mist(EDGE_DEVICE)=" + mistCount
            + ", Edge(EDGE_DATACENTER)=" + edgeCount
            + ", Cloud=" + cloudCount
            + ", Other=" + otherCount
            + ", Total=" + this.nodeList.size());
    }

    /** On by default; the runner always sets -Descalation explicitly. */
    protected static final boolean ESCALATION_ENABLED =
        !"off".equalsIgnoreCase(System.getProperty("escalation", "on"));

    // DIAGNOSTIC: counter to limit debug output to first few tasks only
    private static int debugTaskCounter = 0;

    /**
     * Sets the selected execution location as the task's offloading destination.
     * <p>
     * Overridden (following the same pattern as {@link EisimOrchestrator}) to avoid
     * calling {@code setApplicationPlacementLocation}, which registers a persistent
     * network link between the edge device and the chosen node. Since severity-driven
     * routing selects the destination independently for every task rather than fixing
     * a single placement for all of a device's future tasks, this call is unnecessary
     * and can trigger an invalid self-loop in the network topology graph.
     */
    @Override
    protected void assignTaskToComputingNode(Task task, String[] architectureLayers) {
        int nodeIndex = findComputingNode(architectureLayers, task);

        if (nodeIndex != -1) {
            ComputingNode node = this.nodeList.get(nodeIndex);
            try {
                checkComputingNode(node);
            } catch (Exception e) {
                e.printStackTrace();
            }
            task.setOffloadingDestination(node);
            ((EisimTask) task).setIntermediateOffloadingDestination(node);

            // DIAGNOSTIC: print resource details for first 20 assignments
            if (debugAssignCounter < 20) {
                debugAssignCounter++;
                System.out.println("[DIAGNOSTIC-ASSIGN] Task#" + task.getId()
                    + " node=" + node.getType()
                    + " nodeAvailableStorage=" + node.getAvailableStorage()
                    + " nodeAvailableRam=" + node.getAvailableRam()
                    + " taskContainerSizeMBytes=" + task.getContainerSizeInMBytes()
                    + " nodeIsDead=" + node.isDead()
                    + " offloadingDestSetTo=" + task.getOffloadingDestination().getType());
            }
        } else if (debugAssignCounter < 20) {
            debugAssignCounter++;
            System.out.println("[DIAGNOSTIC-ASSIGN] Task#" + task.getId() + " nodeIndex=-1, NOT assigned");
        }
    }

    private static int debugAssignCounter = 0;

    /**
     * Is this node able to finish this task within the
     * task's own deadline, with no queue ahead of it?
     * <p>
     * EISim's edge tier contains LAN attachment points declared as datacentres
     * with one core at 1 MIPS. They exist so devices have an uplink, not to
     * execute work. Reachability is not capability, and a shortest-queue
     * selector prefers them precisely because they never drain. Any node that
     * cannot clear one task alone is not a placement option.
     */
    protected static boolean canExecuteWithinDeadline(ComputingNode node, Task task) {
        double mips = node.getMipsPerCore();
        if (mips <= 0) {
            return false;
        }
        return (task.getLength() / mips) <= task.getMaxLatency();
    }


    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        SimulationParameters.TYPES targetType = targetTypeForTask(task);
        int selected = selectNodeOfType(task, architectureLayers, targetType);

        // Unbounded escalation. Used only in the escalation experiment.
        if (ESCALATION_ENABLED) {
            if (selected == -1 && targetType == SimulationParameters.TYPES.EDGE_DEVICE) {
                selected = selectNodeOfType(task, architectureLayers, SimulationParameters.TYPES.EDGE_DATACENTER);
            }
            if (selected == -1 && (targetType == SimulationParameters.TYPES.EDGE_DEVICE
                    || targetType == SimulationParameters.TYPES.EDGE_DATACENTER)) {
                selected = selectNodeOfType(task, architectureLayers, SimulationParameters.TYPES.CLOUD);
            }
        }

        // DIAGNOSTIC: print details for first 20 tasks
        if (debugTaskCounter < 20) {
            debugTaskCounter++;
            System.out.println("[DIAGNOSTIC] Task#" + task.getId()
                + " type=" + task.getType()
                + " targetType=" + targetType
                + " selectedIndex=" + selected
                + " edgeDevice=" + task.getEdgeDevice()
                + " nodeListSize=" + this.nodeList.size());
        }

        return selected;
    }

    /**
     * Maps a task's application type (severity tier) to the computing-node
     * type it is pinned to: Low -> Mist (edge device), Medium -> Edge (edge
     * datacenter), High -> Cloud.
     */
    protected SimulationParameters.TYPES targetTypeForTask(Task task) {
        String type = task.getType();
        if (TYPE_LOW.equals(type)) {
            return SimulationParameters.TYPES.EDGE_DEVICE;
        } else if (TYPE_MEDIUM.equals(type)) {
            return SimulationParameters.TYPES.EDGE_DATACENTER;
        } else if (TYPE_HIGH.equals(type)) {
            return SimulationParameters.TYPES.CLOUD;
        } else {
            throw new IllegalArgumentException(getClass().getSimpleName()
                + " - Unknown task type '" + type + "'. Expected one of: "
                + TYPE_LOW + ", " + TYPE_MEDIUM + ", " + TYPE_HIGH
                + ". Check applications.xml.");
        }
    }

    /**
     * Among the nodes in nodeList matching the given target type and for
     * which the node is feasible for this task, selects the one with the
     * shortest task queue (least-loaded-node placement within the tier).
     * <p>
     * Uses custom feasibility logic rather than the inherited
     * {@code offloadingIsPossible()} helper, because that helper's Edge-tier
     * check requires the node to be the device's current uplink access
     * point, a constraint designed for decentralized/hybrid orchestration,
     * not for centralized severity-based routing where any reachable Edge
     * or Cloud datacenter is a valid destination.
     *
     * @return the index of the selected node in nodeList, or -1 if none available.
     */
    protected int selectNodeOfType(Task task, String[] architectureLayers, SimulationParameters.TYPES targetType) {
        int selectedIndex = -1;
        int minQueueLength = Integer.MAX_VALUE;

        for (int i = 0; i < this.nodeList.size(); i++) {
            ComputingNode node = this.nodeList.get(i);

            if (node == task.getEdgeDevice()) {
                continue;
            }
            if (node.getType() != targetType || node.isDead()) {
                continue;
            }

            boolean feasible;
            if (targetType == SimulationParameters.TYPES.EDGE_DEVICE) {
                // Mist tier: require physical proximity, consistent with the
                // definition of Mist computing (nearby device-to-device offload).
                feasible = !node.isSensor()
                        && sameLocation(node, task.getEdgeDevice(), SimulationParameters.edgeDevicesRange);
            } else {
                // Cloud and Edge datacenters are reachable via WAN/MAN regardless
                // of the device's physical location. Reachable is not the same as
                // able: see canExecuteWithinDeadline.
                feasible = canExecuteWithinDeadline(node, task);
            }

            if (feasible) {
                int queueLength = node.getTasksQueue().size();
                if (queueLength < minQueueLength) {
                    minQueueLength = queueLength;
                    selectedIndex = i;
                }
            }
        }
        return selectedIndex;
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

    @Override
    protected void startInternal() {
        // No scheduled events needed at simulation start.
    }

    @Override
    protected void onSimulationEnd() {
        // getFileName("") returns the run's output path stem, so the parent
        // directory is where every other result file for this run already sits.
        String stem = simulationManager.getSimulationLogger().getFileName("");
        java.io.File parent = new java.io.File(stem).getParentFile();
        ClassCounters.dump(
            parent != null ? parent.getAbsolutePath() : ".",
            getClass().getSimpleName(),
            simulationManager.getScenario().getDevicesCount());
    }

    @Override
    protected void processEvent(Event e) {
        // No custom events processed by this orchestrator.
    }
}

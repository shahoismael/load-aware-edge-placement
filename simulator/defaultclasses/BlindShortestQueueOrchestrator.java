package com.github.hennas.eisim.defaultclasses;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Load-aware placement, the rule that ignores severity.
 * <p>
 * In each tier it takes the feasible node with the shortest queue, estimates how
 * long the task would take there and picks the fastest of the three. The severity
 * class is never read. Node feasibility and the queue comparison are inherited from
 * {@link SeverityAwareOrchestrator}, so the two rules differ only in how the tier is
 * chosen.
 */
public class BlindShortestQueueOrchestrator extends SeverityAwareOrchestrator {

    public BlindShortestQueueOrchestrator(SimulationManager simulationManager) {
        super(simulationManager);
        System.out.println("[BlindShortestQueueOrchestrator] severity ignored; "
            + "shortest executable queue across Mist, Edge and Cloud");
    }

    /**
     * Considers every tier and returns the shortest executable queue found in
     * any of them, ranked by expected completion time rather than raw queue
     * length.
     * <p>
     * Raw queue length cannot compare tiers of unequal speed: a mist device is
     * almost always idle, so every task would go there. The estimate
     * <em>(queue / cores + 1) x task length / clock + network delay</em> is the
     * time the task would take on that node given what is already waiting.
     */
    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        int best = -1;
        double bestTime = Double.MAX_VALUE;

        SimulationParameters.TYPES[] tiers = {
            SimulationParameters.TYPES.EDGE_DEVICE,
            SimulationParameters.TYPES.EDGE_DATACENTER,
            SimulationParameters.TYPES.CLOUD
        };

        for (SimulationParameters.TYPES tier : tiers) {
            int idx = selectNodeOfType(task, architectureLayers, tier);
            if (idx == -1) {
                continue;
            }
            ComputingNode node = this.nodeList.get(idx);
            double mips = node.getMipsPerCore();
            if (mips <= 0) {
                continue;
            }
            double cores = Math.max(1.0, node.getNumberOfCPUCores());
            double ahead = node.getTasksQueue().size() / cores;
            double expected = (ahead + 1.0) * task.getLength() / mips
                            + reachLatency(tier);
            if (expected < bestTime) {
                bestTime = expected;
                best = idx;
            }
        }
        return best;
    }

    /**
     * Round-trip network cost of reaching a tier, in seconds.
     * <p>
     * The delays are the ones the network model itself uses.
     */
    public static double reachLatency(SimulationParameters.TYPES tier) {
        if (tier == SimulationParameters.TYPES.CLOUD) {
            return 2.0 * (SimulationParameters.wanLatency + SimulationParameters.wifiLatency);
        }
        if (tier == SimulationParameters.TYPES.EDGE_DATACENTER) {
            return 2.0 * (SimulationParameters.manLatency + SimulationParameters.wifiLatency);
        }
        return 2.0 * SimulationParameters.wifiLatency;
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
        // No scheduled events at simulation start.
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
        // No custom events.
    }
}

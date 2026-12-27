package com.github.hennas.eisim.defaultclasses;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Severity-pinned placement with bounded recourse.
 * <ul>
 *   <li>High may use the cloud, then the edge.</li>
 *   <li>Medium may use the edge, then mist.</li>
 *   <li>Low may use mist only.</li>
 * </ul>
 * A task falls back only when its preferred tier is predicted to miss the deadline.
 * If neither tier meets it, the task stays in the preferred tier. No class can enter
 * a tier that a more severe class is pinned to.
 */
public class BoundedFallbackOrchestrator extends SeverityAwareOrchestrator {

    public BoundedFallbackOrchestrator(SimulationManager simulationManager) {
        super(simulationManager);
        System.out.println("[BoundedFallbackOrchestrator] pinned with a one-tier "
            + "fallback; no class may fall back into a tier a higher class depends on");
    }

    /** Ordered fallback chain for each severity class. */
    protected SimulationParameters.TYPES[] chainFor(Task task) {
        String t = task.getType();
        if (TYPE_HIGH.equals(t)) {
            return new SimulationParameters.TYPES[]{
                SimulationParameters.TYPES.CLOUD,
                SimulationParameters.TYPES.EDGE_DATACENTER};
        }
        if (TYPE_MEDIUM.equals(t)) {
            return new SimulationParameters.TYPES[]{
                SimulationParameters.TYPES.EDGE_DATACENTER,
                SimulationParameters.TYPES.EDGE_DEVICE};
        }
        return new SimulationParameters.TYPES[]{
            SimulationParameters.TYPES.EDGE_DEVICE};
    }

    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        for (SimulationParameters.TYPES tier : chainFor(task)) {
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
                            + BlindShortestQueueOrchestrator.reachLatency(tier);
            if (expected <= task.getMaxLatency()) {
                return idx;
            }
        }
        // Nothing in the chain can meet the deadline: keep the preferred tier
        // rather than spilling outside it, so the policy stays pinned.
        return selectNodeOfType(task, architectureLayers, chainFor(task)[0]);
    }

    @Override
    public void resultsReturned(Task task) {
        ClassCounters.record(task, task.getStatus() == Task.Status.SUCCESS);
    }

    @Override
    protected void startInternal() {
    }

    @Override
    protected void onSimulationEnd() {
        String stem = simulationManager.getSimulationLogger().getFileName("");
        java.io.File parent = new java.io.File(stem).getParentFile();
        ClassCounters.dump(
            parent != null ? parent.getAbsolutePath() : ".",
            getClass().getSimpleName(),
            simulationManager.getScenario().getDevicesCount());
    }

    @Override
    protected void processEvent(Event e) {
    }
}

package com.github.hennas.eisim.defaultclasses;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;
import com.github.hennas.eisim.core.taskorchestrator.Orchestrator;

/**
 * Static edge: every task goes to the edge node with the shortest queue.
 * <p>
 * Severity is ignored, and the rule does not check whether the node can meet the
 * deadline.
 */
public class StaticSingleTierOrchestrator extends Orchestrator {

    public StaticSingleTierOrchestrator(SimulationManager simulationManager) {
        super(simulationManager);
        if (!"ALL".equals(this.architectureName)) {
            throw new IllegalArgumentException(getClass().getSimpleName()
                + " requires orchestration_architectures=ALL, but found '"
                + this.architectureName + "'. Please update simulation_parameters.properties.");
        }
    }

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
        }
    }

    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        // Ignores task severity type entirely: always selects the
        // least-loaded Edge-tier node, regardless of App_Low/Medium/High.
        int selectedIndex = -1;
        int minQueueLength = Integer.MAX_VALUE;

        for (int i = 0; i < this.nodeList.size(); i++) {
            ComputingNode node = this.nodeList.get(i);
            if (node.getType() == SimulationParameters.TYPES.EDGE_DATACENTER && !node.isDead()) {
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
    }
}

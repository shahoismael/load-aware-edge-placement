package com.github.hennas.eisim.defaultclasses;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Severity-priority placement: severity sets a deadline budget, not a tier.
 * <p>
 * Candidates are found and timed exactly as in
 * {@link BlindShortestQueueOrchestrator}. High and Medium tasks take the fastest
 * candidate within their budget. A Low task takes the slowest candidate within its
 * budget, to leave faster ones to the other classes. If no candidate fits the budget,
 * the task takes the fastest one.
 */
public class SeverityPriorityOrchestrator extends SeverityAwareOrchestrator {

    /**
     * Fraction of its deadline a class is permitted to spend on placement.
     * <p>
     * The value for Medium and Low is set with {@code -Dbudget}. The primary runs
     * use 0.85, and the sensitivity test uses 0.70, 0.95 and 1.00.
     */
    protected static final double BUDGET_HIGH = 1.00;
    protected static final double BUDGET_MEDIUM =
        Double.parseDouble(System.getProperty("budget", "0.85"));
    protected static final double BUDGET_LOW = BUDGET_MEDIUM;

    public SeverityPriorityOrchestrator(SimulationManager simulationManager) {
        super(simulationManager);
        System.out.println("[SeverityPriorityOrchestrator] expected-time placement; "
            + "severity sets the deadline budget and makes Low yield fast capacity");
    }

    protected double budgetFor(Task task) {
        String t = task.getType();
        if (TYPE_HIGH.equals(t)) {
            return BUDGET_HIGH;
        }
        if (TYPE_MEDIUM.equals(t)) {
            return BUDGET_MEDIUM;
        }
        return BUDGET_LOW;
    }

    @Override
    protected int findComputingNode(String[] architectureLayers, Task task) {
        SimulationParameters.TYPES[] tiers = {
            SimulationParameters.TYPES.EDGE_DEVICE,
            SimulationParameters.TYPES.EDGE_DATACENTER,
            SimulationParameters.TYPES.CLOUD
        };

        boolean yield = TYPE_LOW.equals(task.getType());
        double budget = budgetFor(task) * task.getMaxLatency();

        int best = -1;
        double bestTime = yield ? -1.0 : Double.MAX_VALUE;
        int fallback = -1;
        double fallbackTime = Double.MAX_VALUE;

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
                            + BlindShortestQueueOrchestrator.reachLatency(tier);

            // Fastest option overall, used when nothing fits the budget.
            if (expected < fallbackTime) {
                fallbackTime = expected;
                fallback = idx;
            }

            if (expected > budget) {
                continue;                 // would not meet this task's own bar
            }
            if (yield) {
                // Low severity: take the slowest acceptable placement, so the
                // fast tiers stay free for Medium and High.
                if (expected > bestTime) {
                    bestTime = expected;
                    best = idx;
                }
            } else if (expected < bestTime) {
                bestTime = expected;
                best = idx;
            }
        }

        // Nothing met the budget: take the fastest option rather than dropping.
        return best != -1 ? best : fallback;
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

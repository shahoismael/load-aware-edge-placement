package com.github.hennas.eisim.defaultclasses;

import java.util.ArrayList;
import java.util.List;

import com.github.hennas.eisim.core.simulationengine.Event;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Computing node that can report its unfinished work.
 * <p>
 * Tasks wait in arrival order. With {@code -Dqueue=high-first} a waiting High task
 * is served before waiting Medium and Low tasks, and Medium before Low. A running
 * task is never interrupted.
 */
public class LoadReportingNode extends EisimComputingNode {

    protected static final boolean HIGH_FIRST = "high-first".equals(System.getProperty("queue", "fifo"));

    /** Length of the waiting tasks in million instructions, by urgency rank (0 = High). */
    protected final double[] waitingWork = new double[3];
    protected final int[] waitingCount = new int[3];
    protected final List<Task> running = new ArrayList<>();

    public LoadReportingNode(SimulationManager simulationManager) {
        super(simulationManager);
    }

    public LoadReportingNode(SimulationManager simulationManager, double mipsPerCore, int cores,
            double storage, double ram, int cluster, boolean clusterHead) {
        super(simulationManager, mipsPerCore, cores, storage, ram, cluster, clusterHead);
    }

    public LoadReportingNode(SimulationManager simulationManager, double mipsPerCore, int cores,
            double storage, double ram) {
        super(simulationManager, mipsPerCore, cores, storage, ram);
    }

    protected static int rank(Task task) {
        String type = task.getType();
        return "App_High".equals(type) ? 0 : "App_Medium".equals(type) ? 1 : 2;
    }

    /**
     * Seconds until a task arriving now would start: zero if a core is idle,
     * otherwise the unfinished work ahead of it divided by the speed of the node.
     */
    public double waitFor(Task task) {
        if (availableCores > 0) {
            return 0.0;
        }
        double now = getSimulation().clock();
        double work = 0.0;
        for (Task t : running) {
            work += Math.max(0.0, t.getLength() - (now - t.getExecStartTime()) * mipsPerCore);
        }
        int last = HIGH_FIRST ? rank(task) : 2;
        for (int r = 0; r <= last; r++) {
            work += waitingWork[r];
        }
        return work / (numberOfCPUCores * mipsPerCore);
    }

    @Override
    public void submitTask(Task task) {
        int before = tasksQueue.size();
        super.submitTask(task);
        if (tasksQueue.size() == before) {
            return;                                  // started at once
        }
        int r = rank(task);
        if (HIGH_FIRST) {
            int position = 0;
            for (int i = 0; i <= r; i++) {
                position += waitingCount[i];
            }
            tasksQueue.remove(tasksQueue.size() - 1);
            tasksQueue.add(position, task);
        }
        waitingWork[r] += task.getLength();
        waitingCount[r]++;
    }

    @Override
    protected void executionFinished(Event e) {
        running.remove((Task) e.getData());
        if (!tasksQueue.isEmpty()) {
            Task next = tasksQueue.get(0);           // the parent class starts this one
            int r = rank(next);
            waitingCount[r]--;
            waitingWork[r] = waitingCount[r] == 0 ? 0.0 : waitingWork[r] - next.getLength();
        }
        super.executionFinished(e);
    }

    @Override
    protected void startExecution(Task task) {
        running.add(task);
        super.startExecution(task);
    }
}

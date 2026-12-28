package com.github.hennas.eisim.defaultclasses;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Counts the outcome of every returned task by class and tier and writes
 * outcomes.csv. A task that was never placed does not return.
 */
public final class OutcomeLog {

    /** returned, in time, within 10 s, 60 s, 300 s, sums of delay, network, wait and their estimates */
    private static final Map<String, double[]> ROWS = new TreeMap<>();

    private OutcomeLog() {
    }

    public static synchronized void record(Task task, double[] predicted) {
        double[] r = ROWS.computeIfAbsent(task.getType().substring(4) + ","
                + task.getOffloadingDestination().getType(), k -> new double[10]);
        double delay = task.getTotalDelay();
        r[0]++;
        r[1] += task.getStatus() == Task.Status.SUCCESS ? 1 : 0;
        r[2] += delay <= 10 ? 1 : 0;
        r[3] += delay <= 60 ? 1 : 0;
        r[4] += delay <= 300 ? 1 : 0;
        r[5] += delay;
        r[6] += task.getActualNetworkTime();
        r[7] += task.getWatingTime();
        if (predicted != null) {
            r[8] += predicted[0];
            r[9] += predicted[1];
        }
    }

    public static synchronized void write(File folder, int devices) {
        File f = new File(folder, "outcomes.csv");
        boolean fresh = !f.exists();
        try (FileWriter w = new FileWriter(f, true)) {
            if (fresh) {
                w.write("devices,class,tier,returned,in_time,within_10s,within_60s,within_300s,"
                        + "delay_s,network_s,wait_s,network_estimate_s,wait_estimate_s\n");
            }
            for (Map.Entry<String, double[]> e : ROWS.entrySet()) {
                double[] r = e.getValue();
                w.write(String.format(Locale.ROOT, "%d,%s,%.0f,%.0f,%.0f,%.0f,%.0f,%.3f,%.3f,%.3f,%.3f,%.3f%n",
                        devices, e.getKey(), r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]));
            }
        } catch (IOException ex) {
            throw new IllegalStateException("could not write outcomes.csv", ex);
        }
        ROWS.clear();
    }
}

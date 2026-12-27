package com.github.hennas.eisim.defaultclasses;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

import com.github.hennas.eisim.core.taskgenerator.Task;

/**
 * Counts returned and successful tasks for each severity class.
 * <p>
 * The class is the application type set by the task generator. Counts are written to
 * per_class.csv beside the other output of the run. A task for which no feasible node
 * was found never returns and is not counted here. The analysis adds those tasks to
 * the denominator from the workload file.
 */
public final class ClassCounters {

    private static final Map<String, long[]> COUNTS = new LinkedHashMap<>();
    private static final Map<String, Long> TIER_OF = new LinkedHashMap<>();

    private ClassCounters() {
    }

    /** Called once per returned task. index 0 = seen, 1 = succeeded. */
    public static synchronized void record(Task task, boolean success) {
        String cls = task.getType();
        if (cls == null) {
            cls = "unknown";
        }
        long[] c = COUNTS.computeIfAbsent(cls, k -> new long[2]);
        c[0]++;
        if (success) {
            c[1]++;
        }
        // Where the class actually executed, so tier and class can be compared
        // rather than assumed equal.
        try {
            String tier = String.valueOf(task.getOffloadingDestination().getType());
            TIER_OF.merge(cls + "|" + tier, 1L, Long::sum);
        } catch (Exception ignored) {
            // A task that never got a destination has no tier to record.
        }
    }

    public static synchronized void reset() {
        COUNTS.clear();
        TIER_OF.clear();
    }

    /**
     * Appends this iteration's counts. Appending rather than overwriting
     * matters: EISim sweeps device counts as iterations inside one run, and
     * overwriting would leave only the last of them.
     */
    public static synchronized void dump(String outputFolder, String policy, int devices) {
        if (COUNTS.isEmpty()) {
            return;
        }
        File f = new File(outputFolder, "per_class.csv");
        boolean fresh = !f.exists();
        try (FileWriter w = new FileWriter(f, true)) {
            if (fresh) {
                w.write("policy,devices,class,seen,succeeded,rate_pct,tier_breakdown\n");
            }
            for (Map.Entry<String, long[]> e : COUNTS.entrySet()) {
                long seen = e.getValue()[0];
                long ok = e.getValue()[1];
                StringBuilder tiers = new StringBuilder();
                for (Map.Entry<String, Long> t : TIER_OF.entrySet()) {
                    if (t.getKey().startsWith(e.getKey() + "|")) {
                        if (tiers.length() > 0) {
                            tiers.append(' ');
                        }
                        tiers.append(t.getKey().substring(e.getKey().length() + 1))
                             .append(':').append(t.getValue());
                    }
                }
                w.write(String.format("%s,%d,%s,%d,%d,%.4f,%s%n",
                        policy, devices, e.getKey(), seen, ok,
                        seen == 0 ? 0.0 : 100.0 * ok / seen, tiers));
            }
        } catch (IOException ex) {
            System.out.println("[ClassCounters] could not write per_class.csv: " + ex);
        }
        System.out.println("[ClassCounters] " + policy + " @" + devices + " devices: " + summary());
        reset();
    }

    public static synchronized String summary() {
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<String, long[]> e : COUNTS.entrySet()) {
            long seen = e.getValue()[0];
            long ok = e.getValue()[1];
            sb.append(e.getKey()).append('=')
              .append(String.format("%.2f%%(%d)", seen == 0 ? 0.0 : 100.0 * ok / seen, seen))
              .append(' ');
        }
        return sb.toString().trim();
    }
}

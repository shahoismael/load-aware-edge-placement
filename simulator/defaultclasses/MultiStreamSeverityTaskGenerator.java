package com.github.hennas.eisim.defaultclasses;

import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationengine.FutureQueue;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;
import com.github.hennas.eisim.core.taskgenerator.Task;
import com.github.hennas.eisim.core.taskgenerator.TaskGenerator;

/**
 * Task generator in which every device follows its own severity stream.
 * <p>
 * A matrix of K correlated severity streams is read from the file given by
 * {@code -Ddevice.tiers.path} (built by {@code src/demand/build_device_traces.py}).
 * Device i follows stream {@code i % K} for the whole run. At each of the T time
 * steps every device creates one task, typed by the class of its stream at that
 * step, at a random moment within the step. The task count is {@code devices x T}.
 * With T = 60 and a simulation of 60 minutes, one simulated minute represents one
 * hour of sensing.
 */
public class MultiStreamSeverityTaskGenerator extends TaskGenerator {

    protected static final String TYPE_LOW = "App_Low";
    protected static final String TYPE_MEDIUM = "App_Medium";
    protected static final String TYPE_HIGH = "App_High";

    protected static final boolean CONSTANT_LENGTH =
        "constant".equals(System.getProperty("length", "exponential"));

    protected Random random;
    protected int id = 0;

    /** tiers[t][k] = severity tier of stream k at timestep t. */
    protected String[][] tiers;

    public MultiStreamSeverityTaskGenerator(SimulationManager simulationManager) {
        super(simulationManager);
        random = new Random();
        random.setSeed(((EisimSimulationManager) simulationManager).seedGenerator.nextLong());
        setCustomTaskClass(EisimTask.class);
    }

    @Override
    public FutureQueue<Task> generate() {
        int dev = 0;
        while (dev < devicesList.size()) {
            if (!devicesList.get(dev).isGeneratingTasks()) devicesList.remove(dev);
            else dev++;
        }
        int devicesCount = devicesList.size();
        if (devicesCount == 0) return this.getTaskList();

        tiers = loadTierMatrix();
        if (tiers == null || tiers.length == 0) {
            throw new IllegalStateException(
                "No device severity streams loaded. Set -Ddevice.tiers.path to device_tiers.csv");
        }
        int steps = tiers.length;
        int streams = tiers[0].length;
        double duration = SimulationParameters.simulationDuration;
        double dt = duration / steps;

        int[] tierCount = new int[3];
        for (int t = 0; t < steps; t++) {
            // Spread each timestep's tasks across its interval so that all
            // devices do not submit at precisely the same instant.
            for (int d = 0; d < devicesCount; d++) {
                String tier = tiers[t][d % streams];
                int app = appIndexForTier(tier);
                if (app == -1) continue;
                double time = t * dt + random.nextDouble() * dt;
                if (time >= duration) time = duration - 1e-6;
                insert(time, app, devicesList.get(d));
                if ("Low".equals(tier)) tierCount[0]++;
                else if ("Medium".equals(tier)) tierCount[1]++;
                else tierCount[2]++;
            }
        }

        int total = tierCount[0] + tierCount[1] + tierCount[2];
        System.out.printf("[MultiStreamSeverityTaskGenerator] %d tasks from %d devices "
            + "x %d timesteps (%d streams). Tier mix Low/Medium/High = %.1f/%.1f/%.1f%%%n",
            taskList.size(), devicesCount, steps, streams,
            100.0 * tierCount[0] / total, 100.0 * tierCount[1] / total, 100.0 * tierCount[2] / total);

        return this.getTaskList();
    }

    protected int appIndexForTier(String tier) {
        for (int app = 0; app < SimulationParameters.applicationList.size(); app++) {
            String type = SimulationParameters.applicationList.get(app).getType();
            if ("Low".equals(tier) && TYPE_LOW.equals(type)) return app;
            if ("Medium".equals(tier) && TYPE_MEDIUM.equals(type)) return app;
            if ("High".equals(tier) && TYPE_HIGH.equals(type)) return app;
        }
        return -1;
    }

    /** Reads device_tiers.csv: first column is a timestamp, remaining columns are streams. */
    protected String[][] loadTierMatrix() {
        String path = System.getProperty("device.tiers.path", "device_tiers.csv");
        List<String[]> rows = new ArrayList<>();
        try (BufferedReader r = new BufferedReader(new FileReader(path))) {
            String header = r.readLine();
            if (header == null) return null;
            String line;
            while ((line = r.readLine()) != null) {
                String[] f = line.split(",");
                if (f.length < 2) continue;
                String[] row = new String[f.length - 1];
                for (int i = 1; i < f.length; i++) row[i - 1] = f[i].trim();
                rows.add(row);
            }
        } catch (IOException e) {
            throw new IllegalStateException("Cannot read device tier matrix: " + path, e);
        }
        return rows.toArray(new String[0][]);
    }

    /** Task construction identical to EisimTaskGenerator. */
    protected void insert(double time, int app, ComputingNode dev) {
        var a = SimulationParameters.applicationList.get(app);
        long avgLength = a.getTaskLength();
        long taskLength = (long) ((-avgLength) * Math.log(1 - random.nextDouble()));
        if (CONSTANT_LENGTH) taskLength = avgLength;
        long minReq = a.getRequestSizeMin(), maxReq = a.getRequestSizeMax();
        long requestSize = minReq < maxReq ? random.nextLong(minReq, maxReq + 1) : maxReq;
        long minC = a.getContainerSizeMin(), maxC = a.getContainerSizeMax();
        long containerSize = (minC == 0) ? requestSize
            : (minC < maxC ? random.nextLong(minC, maxC + 1) : maxC);
        double minR = a.getResultRatioMin(), maxR = a.getResultRatioMax();
        double ratio = minR < maxR ? random.nextDouble(minR, maxR) : maxR;

        id++;
        Task task = createTask(id);
        task.setType(a.getType());
        task.setTime(time);
        task.setFileSizeInBits(requestSize).setOutputSizeInBits((long) (requestSize * ratio));
        task.setContainerSizeInBits(containerSize);
        task.setApplicationID(app);
        task.setMaxLatency(a.getLatency());
        task.setLength(taskLength);
        task.setEdgeDevice(dev);
        taskList.add(task);
    }

    /** Creates an instance of the class passed to setCustomTaskClass. */
    protected Task createTask(int id) {
        try {
            return (Task) taskClass.getConstructor(int.class).newInstance(id);
        } catch (Exception e) {
            e.printStackTrace();
            return null;
        }
    }
}

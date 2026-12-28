package com.github.hennas.eisim;

import org.nd4j.linalg.factory.Nd4j;

import com.github.hennas.eisim.core.simulationmanager.Simulation;
import com.github.hennas.eisim.defaultclasses.LoadReportingNode;
import com.github.hennas.eisim.defaultclasses.MultiStreamSeverityTaskGenerator;
import com.github.hennas.eisim.defaultclasses.PlacementRules;
import com.github.hennas.eisim.defaultclasses.SeverityAwareTopologyCreator;
import com.github.hennas.eisim.helpers.ArgumentParser;

/**
 * Entry point. The experiment is chosen at run time through system properties.
 * <pre>
 *   -Drule=NAME                see PlacementRules
 *   -Ddevice.tiers.path=FILE   severity class of each stream at each time step
 *   -Dbudget=VALUE             share of the deadline that the yield rule may use
 *   -Dqueue=fifo|high-first    order in which waiting tasks are served
 *   -Drefresh=SECONDS          time for which one reading of the load is reused
 *   -Dshare=VALUE              share of the devices that run tasks of others
 *   -Dlength=exponential|constant   task lengths
 *   -Dcheckpaths=true          compute network paths on the full graph (slow)
 * </pre>
 * One RUN_BANNER line on standard output records what was executed.
 */
public class Main {

    public static void main(String[] args) {
        ArgumentParser parser = new ArgumentParser();
        if (parser.parseArguments(args)) {
            start();
        }
    }

    private static void start() {
        String rule = System.getProperty("rule");
        String tiersPath = System.getProperty("device.tiers.path", "device_tiers.csv");

        if (rule == null) {
            throw new IllegalArgumentException(
                "-Drule is required; there is no default.");
        }

        if (!EisimSimulationParameters.useSeed) {
            throw new IllegalArgumentException(
                "A seed is required for reproducible runs. Pass --seed <n>.");
        }

        System.out.println("RUN_BANNER"
            + " rule=" + rule
            + " queue=" + System.getProperty("queue", "fifo")
            + " budget=" + System.getProperty("budget", "0.85")
            + " refresh=" + System.getProperty("refresh", "0")
            + " share=" + System.getProperty("share", "1")
            + " length=" + System.getProperty("length", "exponential")
            + " generator=" + MultiStreamSeverityTaskGenerator.class.getName()
            + " topology=" + SeverityAwareTopologyCreator.class.getName()
            + " seed=" + EisimSimulationParameters.seed
            + " settings=" + EisimSimulationParameters.settingFolder
            + " output=" + EisimSimulationParameters.outputFolder
            + " tiers=" + tiersPath
            + " train=" + EisimSimulationParameters.train);

        String backend = Nd4j.getBackend().getEnvironment().isCPU() ? "CPU" : "GPU";
        System.out.println("Backend: " + backend + ", heap: " + Runtime.getRuntime().maxMemory());

        Simulation sim = new Simulation();
        sim.setCustomSettingsFolder(EisimSimulationParameters.settingFolder);
        sim.setCustomOutputFolder(EisimSimulationParameters.outputFolder);
        sim.setCustomTaskGenerator(MultiStreamSeverityTaskGenerator.class);
        sim.setCustomTopologyCreator(SeverityAwareTopologyCreator.class);
        sim.setCustomComputingNode(LoadReportingNode.class);
        sim.setCustomEdgeOrchestrator(PlacementRules.class);
        sim.launchSimulation();
    }
}

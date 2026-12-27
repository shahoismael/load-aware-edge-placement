package com.github.hennas.eisim;

import org.nd4j.linalg.factory.Nd4j;

import com.github.hennas.eisim.core.simulationmanager.Simulation;
import com.github.hennas.eisim.core.taskorchestrator.Orchestrator;
import com.github.hennas.eisim.helpers.ArgumentParser;
import com.github.hennas.eisim.defaultclasses.BlindShortestQueueOrchestrator;
import com.github.hennas.eisim.defaultclasses.BoundedFallbackOrchestrator;
import com.github.hennas.eisim.defaultclasses.OfflineOrchestratorV2;
import com.github.hennas.eisim.defaultclasses.MultiStreamSeverityTaskGenerator;
import com.github.hennas.eisim.defaultclasses.SeverityAwareOrchestrator;
import com.github.hennas.eisim.defaultclasses.SeverityAwareTopologyCreator;
import com.github.hennas.eisim.defaultclasses.SeverityPriorityOrchestrator;
import com.github.hennas.eisim.defaultclasses.StaticSingleTierOrchestrator;

/**
 * Entry point. The condition is chosen at run time through system properties.
 * <pre>
 *   -Dcondition=severity|priority|bounded|blind|static|offline
 *   -Ddevice.tiers.path=FILE   severity class of each stream at each time step
 *   -Descalation=on|off        unbounded escalation (condition severity)
 *   -Dbudget=VALUE             deadline budget for Medium and Low (condition priority)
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

    private static Class<? extends Orchestrator> resolveOrchestrator(String condition) {
        switch (condition) {
            case "severity": return SeverityAwareOrchestrator.class;
            case "priority": return SeverityPriorityOrchestrator.class;
            case "bounded":  return BoundedFallbackOrchestrator.class;
            case "blind":    return BlindShortestQueueOrchestrator.class;
            case "static":   return StaticSingleTierOrchestrator.class;
            case "offline":  return OfflineOrchestratorV2.class;
            default:
                throw new IllegalArgumentException("Unknown -Dcondition='" + condition
                    + "'. Expected one of: severity, priority, bounded, blind, static, offline.");
        }
    }

    private static void start() {
        String condition = System.getProperty("condition");
        String tiersPath = System.getProperty("device.tiers.path", "device_tiers.csv");

        if (condition == null) {
            throw new IllegalArgumentException(
                "-Dcondition is required; there is no default.");
        }

        Class<? extends Orchestrator> orchestratorClass = resolveOrchestrator(condition);

        if (!EisimSimulationParameters.useSeed) {
            throw new IllegalArgumentException(
                "A seed is required for reproducible runs. Pass --seed <n>.");
        }

        System.out.println("RUN_BANNER"
            + " condition=" + condition
            + " orchestrator=" + orchestratorClass.getName()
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
        sim.setCustomEdgeOrchestrator(orchestratorClass);
        sim.launchSimulation();
    }
}

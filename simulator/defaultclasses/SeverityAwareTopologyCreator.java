package com.github.hennas.eisim.defaultclasses;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.datacentersmanager.ComputingNodesGenerator;
import com.github.hennas.eisim.core.network.NetworkLink.NetworkLinkTypes;
import com.github.hennas.eisim.core.network.NetworkLinkWanDown;
import com.github.hennas.eisim.core.network.NetworkLinkWanUp;
import com.github.hennas.eisim.core.scenariomanager.SimulationParameters;
import com.github.hennas.eisim.core.simulationmanager.SimulationManager;

/**
 * Extends {@link EisimTopologyCreator} by connecting the cloud to the network.
 * <p>
 * {@link EisimTopologyCreator} leaves the cloud out, because its scenarios use only the
 * edge. Here mist devices reach the cloud over the wide area network and "dc1" links
 * the edge to it, as in
 * {@link com.github.hennas.eisim.core.datacentersmanager.DefaultTopologyCreator}.
 */
public class SeverityAwareTopologyCreator extends EisimTopologyCreator {

    public SeverityAwareTopologyCreator(SimulationManager simulationManager,
            ComputingNodesGenerator computingNodesGenerator) {
        super(simulationManager, computingNodesGenerator);
    }

    @Override
    public void generateTopologyGraph() {
        // Connect all Mist devices to the Cloud via WAN, following the same
        // approach as DefaultTopologyCreator.createWanLink().
        ComputingNode wanNode = createWanLink();
        for (int i = 0; i < computingNodesGenerator.getMistOnlyList().size(); i++) {
            connect(computingNodesGenerator.getMistOnlyList().get(i), wanNode, NetworkLinkTypes.WAN);
        }

        // Link edge data centers together (as defined in edge_datacenters.xml).
        generateTopologyFromXmlFile();

        // Connect "dc1" (the first edge datacenter) to the Cloud via WAN, so
        // the Cloud tier is reachable from the rest of the topology.
        infrastructureTopology.addLink(
                new NetworkLinkWanUp(getDataCenterByName("dc1"), wanNode, simulationManager, NetworkLinkTypes.WAN));
        infrastructureTopology.addLink(
                new NetworkLinkWanDown(wanNode, getDataCenterByName("dc1"), simulationManager, NetworkLinkTypes.WAN));

        // Link each edge device with the closest peripheral edge data center.
        for (ComputingNode device : computingNodesGenerator.getMistOnlyList()) {
            double range = SimulationParameters.edgeDataCentersRange;
            ComputingNode closestDC = ComputingNode.NULL;
            for (ComputingNode edgeDC : computingNodesGenerator.getEdgeOnlyList()) {
                if (device.getMobilityModel().distanceTo(edgeDC) <= range && edgeDC.isPeripheral()) {
                    range = device.getMobilityModel().distanceTo(edgeDC);
                    closestDC = edgeDC;
                }
            }
            connect(device, closestDC, NetworkLinkTypes.LAN);

            // Required for Mist-tier (device-to-device) offloading: sets up the
            // peer-to-peer WiFi link used when a task is routed to another edge
            // device rather than an edge datacenter or the cloud.
            device.setCurrentWiFiLink(
                    new com.github.hennas.eisim.core.network.NetworkLinkWifiDeviceToDevice(
                            device, closestDC, simulationManager, NetworkLinkTypes.LAN));
        }

        infrastructureTopology.savePathsToMap(
                simulationManager.getDataCentersManager().getComputingNodesGenerator().getEdgeAndCloudList());
    }
}

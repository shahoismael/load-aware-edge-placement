package com.github.hennas.eisim.defaultclasses;

import java.util.List;

import org.jgrapht.graph.GraphWalk;

import com.github.hennas.eisim.core.datacentersmanager.ComputingNode;
import com.github.hennas.eisim.core.datacentersmanager.ComputingNodesGenerator;
import com.github.hennas.eisim.core.network.NetworkLink;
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
        // Link edge data centers together (as defined in edge_datacenters.xml).
        generateTopologyFromXmlFile();

        // Paths between edge nodes never pass through a device, so they are computed
        // before the devices are added. The result is the same and much faster.
        boolean fullGraph = Boolean.getBoolean("checkpaths");
        if (!fullGraph) {
            infrastructureTopology.savePathsToMap(computingNodesGenerator.getEdgeOnlyList());
        }

        // Connect all Mist devices to the Cloud via WAN, following the same
        // approach as DefaultTopologyCreator.createWanLink().
        ComputingNode wanNode = createWanLink();
        for (int i = 0; i < computingNodesGenerator.getMistOnlyList().size(); i++) {
            connect(computingNodesGenerator.getMistOnlyList().get(i), wanNode, NetworkLinkTypes.WAN);
        }

        // The shortest path between a device and the cloud is device, router, cloud. It is
        // stored here, so that it is not searched for in the full graph during the run.
        if (!fullGraph) {
            ComputingNode cloud = computingNodesGenerator.getCloudOnlyList().get(0);
            for (ComputingNode device : computingNodesGenerator.getMistOnlyList()) {
                storePath(device, wanNode, cloud);
                storePath(cloud, wanNode, device);
            }
        }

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

        if (fullGraph) {
            infrastructureTopology.savePathsToMap(
                    simulationManager.getDataCentersManager().getComputingNodesGenerator().getEdgeAndCloudList());
        }
    }

    private void storePath(ComputingNode from, ComputingNode via, ComputingNode to) {
        var graph = infrastructureTopology.getGraph();
        NetworkLink first = graph.getEdge(from, via);
        NetworkLink second = graph.getEdge(via, to);
        infrastructureTopology.getPathsMap().put(infrastructureTopology.getUniqueId(from.getId(), to.getId()),
                new GraphWalk<>(graph, from, to, List.of(first, second), first.getLatency() + second.getLatency()));
    }
}

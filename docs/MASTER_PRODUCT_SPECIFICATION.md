# **ImpactTwin: Complete Product Specification**

**Project title:** ImpactTwin — Network Change Impact Prediction Using a Digital Twin and Graph Neural Networks

This will be our master product specification. Rather than repeatedly changing the direction of development, we will use this as the reference for training, backend implementation, frontend design, experimentation, research evaluation and final project acceptance.

I am consolidating everything we have discussed, including network imports, GNNet demonstration networks, the four original GNN algorithms, comparative evaluation, interactive topology visualization, beginner-friendly explanations, advanced engineering capabilities and actual network experimentation.

This document describes **what the finished platform must provide**, not what has already been implemented.

# **1. Product vision**

ImpactTwin should be a comprehensive network intelligence platform that allows users to understand, design, monitor and modify computer networks, predict the consequences of configuration changes before applying them, and experimentally validate those predictions through a network digital twin.

The platform should combine the useful capabilities of:

- **Cisco Packet Tracer:** Visual network creation and understanding.
- **GNS3:** Realistic network emulation and configuration.
- **Grafana:** Performance monitoring and visual analytics.
- **Forward Networks:** Network-wide analysis and connectivity intelligence.
- **Graph Neural Networks:** Predictive network performance modeling.

However, our distinguishing feature is not simply combining existing capabilities.

**ImpactTwin must answer what will happen to an entire network before a proposed change is actually made.**

| Question                                  | ImpactTwin's responsibility              |
| ----------------------------------------- | ---------------------------------------- |
| What does my network look like?           | Interactive topology                     |
| How is my network configured?             | Configuration and interface analysis     |
| How does traffic travel?                  | Route and traffic visualization          |
| Is my network functioning properly?       | Network health and performance analysis  |
| Where are the existing problems?          | Bottleneck and congestion identification |
| What happens if I change something?       | What-if analysis                         |
| How will network performance change?      | GNN-based prediction                     |
| Which devices and users will be affected? | Impact propagation analysis              |
| Is there a better configuration?          | Alternative evaluation                   |
| Can I trust the prediction?               | Uncertainty and model evaluation         |
| What actually happened?                   | Digital twin experimentation             |
| Which prediction algorithm works best?    | Comparative GNN research                 |

# **2. Target users and operating modes**

ImpactTwin must be useful to someone who has never configured a router and someone who understands advanced network engineering.

We should not build two separate applications. We should provide different levels of detail over the same underlying network state.

## **2.1 Guided mode**

Designed for students, first-time users, project examiners and users unfamiliar with networking.

Features:

- Guided network selection.
- Ready-to-use demonstration networks.
- Recommended learning scenarios.
- Automatically configured example traffic.
- Plain-language network summaries.
- Visual route explanations.
- Interactive terminology explanations.
- Step-by-step change planning.
- Clearly highlighted affected network components.
- Automatic selection of qualified prediction models.
- Understandable risk and performance comparisons.
- Guided digital twin validation.
- Explanation of what to do next.

The user should never be required to understand GNN architecture, Linux commands, FRRouting syntax or Containerlab configuration to complete a guided demonstration.

## **2.2 Advanced mode**

Designed for network administrators and technically experienced users.

Features:

- Full topology and interface configuration.
- Direction-specific link properties.
- Custom IP addressing and routing costs.
- Traffic matrix editing.
- Workload and packet size configuration.
- Queue and bandwidth settings.
- ECMP and path inspection.
- Custom SLA thresholds.
- Multiple simultaneous proposed changes.
- Detailed performance overlays.
- Individual prediction-model selection.
- Experiment parameter configuration.
- Raw telemetry and routing tables.
- Import/export of supported configurations.

## **2.3 Research mode**

Designed for researchers, project evaluators and developers.

Features:

- Dataset exploration.
- Training coverage analysis.
- Four-algorithm comparative evaluation.
- Learning curves.
- Checkpoint histories.
- Baseline comparisons.
- Generalization analysis.
- Error distribution and worst-case analysis.
- Uncertainty calibration.
- Computational resource measurements.
- Simulator-to-laboratory validation.
- Reproducible experiment evidence.
- Scientific limitations and research methodology.

| Capability                       | Guided     | Advanced | Research |
| -------------------------------- | ---------- | -------- | -------- |
| Select example networks          | ✓          | ✓        | ✓        |
| Import custom networks           | ✓          | ✓        | ✓        |
| Understand network health        | ✓          | ✓        | ✓        |
| Guided change experiments        | ✓          | ✓        | ✓        |
| Detailed configuration editing   | Simplified | Full     | Full     |
| Automatic model selection        | ✓          | ✓        | ✓        |
| Individual model comparison      | Summary    | Full     | Full     |
| Custom SLA policies              | Simplified | Full     | Full     |
| Raw routing information          | Optional   | ✓        | ✓        |
| Training and validation evidence | Summary    | Optional | Full     |
| Statistical evaluation           | Simplified | Optional | Full     |

# **3. Complete application structure**

The application should be organized around the user's network, not around independent technical modules.

## **ImpactTwin product architecture**

The main user-facing areas will be:

| Area                     | Responsibility                                  |
| ------------------------ | ----------------------------------------------- |
| Home and network library | Select, import or create networks               |
| Network workspace        | Visualize, understand and configure the network |
| Understand network       | Analyze current network behavior and problems   |
| Plan a change            | Construct proposed configurations               |
| Impact prediction        | Predict and explain consequences                |
| Compare alternatives     | Evaluate possible solutions                     |
| Digital twin lab         | Execute and measure approved experiments        |
| Model intelligence       | Compare the four GNN algorithms                 |
| History and reports      | Save, reproduce and export results              |
| Learn and glossary       | Explain networking and AI concepts              |

These are functional areas. They do not necessarily need to become ten separate navigation tabs. The main network workflow should stay connected inside a consistent workspace.

# **4. Home screen and network selection**

The application must not open directly into a hardcoded five-router network.

The first screen should clearly explain ImpactTwin's purpose and allow the user to choose how to begin.

### **Import network**

Analyze your existing network configuration.

### **Explore examples**

Choose a ready-to-use network and experiment.

### **Build network**

Create a custom topology from scratch.

Additional homepage content:

- Recently opened projects.
- Saved network scenarios.
- Previous experiments.
- Recommended beginner tutorials.
- Available GNNet example networks.
- Lab connection status.
- Prediction engine readiness.
- Quick explanation of what ImpactTwin does.

Avoid oversized promotional banners and meaningless dashboard counters.

## **4.1 Project management**

Every network should be an independent project with:

- Unique project identifier.
- Project name and description.
- Network source.
- Creation and modification timestamps.
- Device and connection inventory.
- Saved topology layout.
- Baseline configuration.
- Configuration revision history.
- Traffic profiles.
- Proposed changes.
- Saved alternative configurations.
- Prediction results.
- Experiment records.
- Linked model versions.
- Exportable reports.

Supported actions:

- Create.
- Open.
- Rename.
- Duplicate.
- Save.
- Archive.
- Restore.
- Import.
- Export.
- Compare versions.
- Return to an earlier saved configuration.

Deleting or modifying a project must not accidentally destroy unrelated laboratory containers or research data.

# **5. Network import system**

This is one of the most important architectural requirements.

Users must be able to bring their own networks into ImpactTwin without manually converting everything into an obscure format.

## **5.1 Internal canonical network format**

We will maintain a **versioned ImpactTwin JSON network representation**.

All external input formats will be converted into this representation, which becomes the shared contract between:

- Frontend graph.
- Configuration validator.
- Deterministic routing engine.
- GNN feature pipeline.
- Lab topology generator.
- Experiment runner.
- Prediction and reporting system.

The representation should contain the following entities.

| Entity        | Required information                                                 |
| ------------- | -------------------------------------------------------------------- |
| Network       | ID, name, source, schema version, routing semantics                  |
| Devices       | ID, name, type, router ID, loopback address, configuration           |
| Interfaces    | Interface ID, device, IP address, prefix, admin state                |
| Connections   | Endpoint interfaces, direction, capacity, cost, state                |
| Queues        | Discipline, buffer size, service parameters                          |
| Traffic flows | Source, destination, rate, packet size, protocol, distribution       |
| Routing       | Protocol, explicit paths or supported routing policy, ECMP semantics |
| Measurements  | Metric, value, unit, scope, timestamp, observation source            |
| SLA policies  | Thresholds and service requirements                                  |
| Layout        | Coordinates, groups and display preferences                          |
| Provenance    | Imported, generated, configured, measured or predicted origin        |
| Revisions     | Baseline, proposed configuration and version identity                |

Every numerical field must have a defined unit.

Unknown data must remain unknown. Missing information must not silently become zero.

## **5.2 Supported input formats**

| Format                         | Information extracted                                                 | Intended support                            |
| ------------------------------ | --------------------------------------------------------------------- | ------------------------------------------- |
| ImpactTwin JSON                | Complete portable network document                                    | Native                                      |
| Containerlab YAML              | Nodes, links, device kinds and deployment configuration               | Import/export                               |
| GraphML                        | Nodes, edges and supplied attributes                                  | Topology import                             |
| GML                            | Graph topology and link attributes, including GNNet-compatible inputs | Topology import                             |
| CSV                            | Device lists, connection lists and traffic matrices                   | Tabular import                              |
| Excel                          | Structured sheets for devices, interfaces, connections and flows      | Tabular import                              |
| FRRouting configuration bundle | IP addresses, interface configuration and supported routing settings  | Supported configuration import              |
| GNNet archive                  | Topology, routing, workload and permitted simulator measurements      | Dataset import                              |
| Cisco configuration text       | Supported configuration syntax                                        | Extensible future support                   |
| Packet Tracer `.pkt`           | Proprietary network representation                                    | No direct support without a reliable parser |

We should provide downloadable sample files and templates for the supported formats.

## **5.3 Import workflow**

1. Upload or select network files.
2. Detect file type and parse supported structures.
3. Preview detected devices, connections and configuration.
4. Identify missing, conflicting and unsupported information.
5. Offer addressing and configuration assistance.
6. Validate the converted network.
7. Show analysis, prediction and deployment eligibility separately.
8. Save the canonical network as a new project.
9. Open the interactive topology.

## **5.4 Import validation and safety**

Check for:

- Duplicate device identities.
- Invalid IP addresses.
- Overlapping subnets.
- Duplicate interface connections.
- Missing link endpoints.
- Invalid link capacities.
- Unsupported routing costs.
- Negative traffic demands.
- Inconsistent units.
- Missing traffic definitions.
- Disconnected components.
- Unsupported shared-medium semantics.
- Parallel-link ambiguity.
- Unsupported protocols.
- Invalid queue configurations.
- Unsafe deployment names or paths.
- Excessive topology sizes or archive expansion.
- Unsupported configuration directives.

Imported Containerlab YAML and configuration bundles must be treated as untrusted input. Do not execute arbitrary commands, mount arbitrary host paths or automatically run imported container images.

# **6. Built-in network and dataset library**

This is where we correct our previous five-router demonstration limitation.

**Our primary performance-prediction examples should come from actual GNNet configurations within the supported model domain.**

We already possess substantial network data. We should turn that data into a useful example library rather than creating unrelated toy networks for every demonstration.

## **6.1 Available GNNet data**

| Dataset          | Archives  | Usage                                                                  |
| ---------------- | --------- | ---------------------------------------------------------------------- |
| Training         | 4,800     | Model fitting and training-domain demonstrations                       |
| Validation       | 312       | Model selection, calibration and designated development demonstrations |
| Test             | 156       | Held-out inference under a controlled evaluation protocol              |
| Test-with-labels | 156       | Independent final model evaluation                                     |
| **Total**        | **5,424** |                                                                        |

The audited training population contains:

- 120,000 eligible scenarios.
- Approximately 173 million active non-self paths.
- 408 topology–routing combinations.
- Network sizes from 25 to 50 nodes.
- Different routing matrices.
- Different traffic demands.
- Different load and congestion conditions.
- Per-path delay and drop information.
- Per-port and queue measurements.

We should access these archives on demand rather than duplicate the entire dataset into enormous JSON files.

## **6.2 Example network categories**

**Beginner redundant network**

5 devices · 6 links

Learn routing, redundancy, failures and recovery.

**Ring network**

6 devices · 6 links

Understand alternative routes and link failure.

**Hierarchical network**

7 devices · 6 links

Explore dependencies and single points of failure.

**Hub-and-spoke network**

7 devices · 6 links

Explore shared bottlenecks and concentrated demand.

These small networks are appropriate for teaching and controlled laboratory demonstrations. They are not automatically within our GNN training domain.

The principal dataset-backed library should include:

| Category                      | Purpose                                            |
| ----------------------------- | -------------------------------------------------- |
| Actual 25-node GNNet networks | First GNN demonstrations                           |
| Actual 30-node GNNet networks | Moderate network complexity                        |
| Actual 35–50-node networks    | Realistic training-domain analysis                 |
| Low-load scenarios            | Understand normal operation                        |
| High-load scenarios           | Explore congestion and packet loss                 |
| Diverse routing scenarios     | Understand route-dependent performance             |
| Larger validation networks    | Demonstrate generalization, subject to eligibility |
| Designated research examples  | Compare algorithms and known simulator outcomes    |

## **6.3 Dataset browser**

Allow users to filter example networks by:

- Node count.
- Connection count.
- Routing complexity.
- Traffic volume.
- Congestion conditions.
- Workload type.
- Available metrics.
- Dataset source.
- Model eligibility.
- Laboratory compatibility.
- Difficulty level.

Each network card should show its actual topology preview, rather than a generic network icon.

## **6.4 GNNet scenario conversion**

For each selected scenario, preserve:

- Actual directed graph.
- Original node identities.
- Link capacities.
- Port identities.
- Queue properties.
- Explicit routing sequences.
- Traffic matrix.
- Packet size and traffic distribution parameters.
- Simulation setting.
- Scenario and archive identity.
- Label availability.
- Measurement units.
- Dataset partition.
- Import provenance.

This is important: **GNNet routes are not automatically equivalent to routes produced by FRRouting OSPF.**

If a selected dataset scenario contains explicitly defined routes that cannot be reproduced using our supported routing policy, the application must retain the original routes for simulator analysis and mark the FRR deployment compatibility accordingly.

## **6.5 Dataset isolation**

The final labelled test set must not become our interactive playground.

Training-domain examples and explicitly designated development examples can be used for demonstrations. Independent final evaluation must remain isolated from training, tuning and product-development decisions.

# **7. Visual network builder**

Users should be able to build networks without providing an existing configuration file.

## **7.1 Topology templates**

Support:

- Blank canvas.
- Point-to-point network.
- Linear network.
- Star topology.
- Ring topology.
- Full mesh.
- Partial mesh.
- Tree topology.
- Hierarchical topology.
- Redundant enterprise network.
- Grid topology.
- Custom hybrid topology.

Shared-medium bus topology may be offered when its actual shared-segment semantics are implemented, rather than incorrectly modeling it as ordinary independent routed links.

Template configuration should include device count, connectivity, initial routing costs, capacity profiles, addressing preferences and example traffic profiles.

## **7.2 Device palette**

Router

Host

Server

Switch

External network

Firewall

Access point

Traffic generator

The architecture should accommodate these device types, but the application must distinguish actual supported behavior from visual representation.

Our initial verified deployment technology is FRRouting with Containerlab. Routers and traffic endpoints are therefore the first real execution targets. Switches, firewalls, wireless devices and other device types must not be presented as fully emulated until their corresponding behavior is implemented and verified.

## **7.3 Network editing functionality**

The builder must provide:

- Drag-and-drop device placement.
- Device creation and deletion.
- Device renaming.
- Duplicate device.
- Interface creation.
- Connect devices using interfaces.
- Disconnect interfaces.
- Bidirectional and directional connections.
- Change connection properties.
- Add traffic sources and destinations.
- Multi-select components.
- Copy and paste supported selections.
- Undo and redo.
- Automatic layout.
- Manual positioning.
- Group devices.
- Save layout.
- Reset layout.
- Keyboard shortcuts.
- Topology validation.
- Configuration diff.

## **7.4 Automatic configuration assistance**

For users unfamiliar with IP addressing and routing, provide:

| Assistant               | Functionality                                 |
| ----------------------- | --------------------------------------------- |
| Automatic device naming | Generate consistent device names              |
| IP addressing           | Allocate non-conflicting supported subnets    |
| Interface naming        | Assign unique interface identities            |
| Router IDs              | Generate or validate unique identifiers       |
| Routing configuration   | Prepare supported single-area OSPF settings   |
| Link configuration      | Apply selected capacity and cost profiles     |
| Traffic setup           | Generate clearly identified example workloads |
| Validation              | Detect missing or incompatible configuration  |
| Deployment preparation  | Generate a compatible FRR/Containerlab bundle |

Automatically generated settings must be clearly marked as generated.

Users should be able to inspect and modify them.

# **8. The central interactive network workspace**

This is the most important frontend component.

The graph must occupy the primary working area rather than being squeezed between forms and panels.

Proposed workspace layout. The diagram is a design wireframe, not the currently implemented application.

## **8.1 Workspace layout**

| Area         | Content                                                                           |
| ------------ | --------------------------------------------------------------------------------- |
| Top toolbar  | Network selector, current/proposed state, mode, prediction and validation actions |
| Left panel   | Network explorer, device palette, traffic flows, saved scenarios                  |
| Center       | Large interactive graph                                                           |
| Right panel  | Contextual device, interface, link and flow inspector                             |
| Bottom panel | Charts, routing tables, measurements, events and experiment execution             |
| Status area  | Backend connection, lab state, active model and data provenance                   |

Panels should be collapsible and resizable where appropriate.

On smaller screens, inspectors and charts should become expandable panels without making the graph unusable.

## **8.2 Graph navigation and interaction**

Required capabilities:

- Zoom in and out.
- Pan.
- Fit network to screen.
- Fullscreen canvas.
- Minimap.
- Search by device name or IP address.
- Click nodes.
- Click connections.
- Drag nodes.
- Select multiple components.
- Context menus.
- Expand and collapse groups.
- Highlight connected neighbors.
- Trace routes.
- Center on selected device.
- Navigate affected components.
- Preserve layout while switching analysis views.
- Synchronize selections across charts, tables and graph.

We already use React Flow in the current implementation. There is no reason to replace it solely to chase another redesign unless measured rendering limitations justify a change.

## **8.3 Visual device representation**

Devices should look like networking devices, not plain rectangles containing only `R1` or `R2`.

Illustrative device and link styling using the existing laboratory's verified addressing and adjacency information.

Depending on the selected overlay and available data, node labels should expose:

- Device name.
- Device type.
- Router ID or selected IP address.
- Operational state.
- Interface count.
- Neighbor count.
- Routing status.
- Traffic role.
- Affected-state indicator.
- Congestion or performance warning.
- Connection to laboratory runtime.

Not all information needs to appear simultaneously. Use level-of-detail rendering, optional labels, hover details and contextual inspection.

## **8.4 Link visualization**

Connections should communicate:

- Source and destination interfaces.
- Direction of traffic.
- Link state.
- Routing cost.
- Configured capacity.
- Traffic demand.
- Offered-load ratio.
- Measured utilization where available.
- Receiver goodput where the measurement is actually link-scoped.
- Queue congestion.
- Packet drops.
- Proposed changes.
- Affected routes.
- Uncertainty or unavailable data.

Different visual properties should encode different meanings.

| Graph property     | Meaning                                                        |
| ------------------ | -------------------------------------------------------------- |
| Edge color         | Status or selected metric severity                             |
| Edge thickness     | Traffic volume or selected load metric                         |
| Directional arrows | Actual or configured direction                                 |
| Dashed edges       | Failed, removed or otherwise unavailable connections           |
| Animated markers   | Explicitly identified simulated or observed flow visualization |
| Node outline       | Selected or affected device                                    |
| Warning icon       | Supported risk or configuration problem                        |
| Label              | Value, unit and metric                                         |
| Highlighted route  | Selected path or equal-cost path set                           |

Color alone should never be the only way of distinguishing network states.

## **8.5 Graph overlays**

### **Selectable network overlays**

Illustrative replay

RoutingInterfacesTrafficBandwidthDrops

OSPF cost represents routing preference, not physical latency.

The finished platform should provide the following overlays:

| Overlay      | Information displayed                           |
| ------------ | ----------------------------------------------- |
| Topology     | Devices and physical/logical connectivity       |
| Interfaces   | Endpoint names and IP addresses                 |
| Routing      | Costs, next hops and selected paths             |
| Capacity     | Configured bandwidth and rate caps              |
| Traffic      | Declared demand and measured traffic separately |
| Utilization  | Qualified measured or predicted utilization     |
| Congestion   | Supported bottleneck and queue indicators       |
| Latency      | Scoped measured or predicted delay              |
| Packet loss  | Scoped measured or predicted loss               |
| Throughput   | Qualified delivered throughput                  |
| Queue        | Occupancy, limits, drops and discipline         |
| Reachability | Reachable and unreachable destinations          |
| Resilience   | Alternative paths and vulnerable connections    |
| Impact       | Changed and indirectly affected components      |
| Risk         | SLA-related warnings and supported risk signals |
| Uncertainty  | Prediction support and uncertainty information  |

Users must be able to switch between them without losing their selected network component.

# **9. Device, interface, connection and flow inspectors**

Selecting a component should immediately reveal its relevant information.

## **9.1 Router inspector**

| Category      | Information                                               |
| ------------- | --------------------------------------------------------- |
| Identity      | Name, device type, router ID, project ID                  |
| Addressing    | Loopback address and interface IP addresses               |
| Status        | Running, stopped, configured-only, unreachable or unknown |
| Routing       | Protocol, area and router configuration                   |
| Interfaces    | Names, addresses, admin and operational states            |
| Neighbors     | Adjacent routers and adjacency states                     |
| Routing table | Destination prefixes, next hops, cost and interfaces      |
| Traffic       | Associated source, destination and transit flows          |
| Performance   | Available device and interface observations               |
| Configuration | Current and proposed settings                             |
| Dependencies  | Connected devices, routes and declared services           |
| Impact        | Changes affecting this router                             |
| Evidence      | Timestamp, source and measurement scope                   |

Advanced actions should include:

- Use as route source.
- Use as route destination.
- Inspect connected interfaces.
- Inspect neighboring routers.
- Edit configuration.
- Propose device failure.
- View raw configuration.
- View associated experiments.
- Compare baseline and proposed state.

## **9.2 Interface inspector**

Each interface must be individually identifiable.

Display:

- Device and interface name.
- IP address and prefix.
- Peer device and peer interface.
- Administrative state.
- Operational state.
- OSPF area and cost.
- Configured rate cap.
- Input/output packet counters.
- Input/output byte counters.
- Drop counters.
- Error counters where available.
- Queue configuration.
- Available queue occupancy.
- Timestamp and counter interval.
- Counter reset or rollover warnings.

## **9.3 Connection inspector**

A connection represents one physical or logical connection with explicitly modeled directional properties.

| Property           | Forward direction   | Reverse direction     |
| ------------------ | ------------------- | --------------------- |
| Endpoint interface | Source interface    | Destination interface |
| OSPF cost          | Configurable        | Configurable          |
| Capacity           | Configurable        | Configurable          |
| Rate cap           | Configurable        | Configurable          |
| Traffic demand     | Calculated          | Calculated            |
| Utilization        | Measured/predicted  | Measured/predicted    |
| Queue state        | Measured/predicted  | Measured/predicted    |
| Packet drops       | Scoped measurement  | Scoped measurement    |
| Operational state  | Observed/configured | Observed/configured   |

Directional measurements must not be copied to the reverse direction without evidence.

Additional actions:

- Change routing cost.
- Adjust bandwidth.
- Propose link failure.
- Propose interface shutdown.
- Inspect traffic using this connection.
- Highlight dependent paths.
- Inspect congestion.
- View recorded experiments.
- Compare alternative configurations.

## **9.4 Traffic flow inspector**

For every traffic flow:

- Flow identity.
- Source and destination.
- Source and destination addresses.
- Protocol.
- Offered traffic rate.
- Packet size.
- Arrival distribution.
- Workload duration.
- Current route.
- Equal-cost route alternatives.
- Traversed links.
- Bottleneck capacity.
- End-to-end delay.
- Delay variance or defined jitter metric.
- Packet loss.
- Delivered goodput.
- SLA thresholds.
- Prediction uncertainty.
- Changes affecting the flow.

# **10. Understand the network: Current-state analysis**

This should be a dedicated analysis experience, not merely a description of the topology.

The user should click **Understand network** and receive a comprehensive, visually organized explanation of the selected network.

## **10.1 Network summary**

Display:

- Number of devices.
- Number of connections.
- Number of directed links.
- Number of traffic flows.
- Routing protocol or explicit route semantics.
- Number of connected components.
- Reachability coverage.
- Network configuration completeness.
- Deployment status.
- Available performance data.
- Model eligibility.

Example using our verified five-router baseline:

Routers

# **5**

Connections

# **6**

Reachable pairs

# **20/20**

Full OSPF neighbors

# **12/12**

Routing area

# **0**

Performance forecasts

### **Not qualified**

Previously verified laboratory baseline. This is not a current live health reading.

The actual GNNet demonstration should populate its own values from the selected scenario.

## **10.2 Structural analysis**

Provide:

- Device connectivity.
- Connected components.
- Strongly connected components for directed networks.
- Device degree.
- Network diameter where defined.
- Average shortest path length where appropriate.
- Bridges.
- Articulation points.
- Redundant paths.
- Vulnerable connections.
- Single points of failure.
- Network partitions.
- Relative structural importance.

For example, R4–R5 in our five-router laboratory is a structural bridge.

**Single point of connection for R5**

Removing R4–R5 disconnects R5 from the other four routers. Eight directed source-destination pairs become unreachable.

Instead of simply presenting the term "bridge," explain what it means for the network.

## **10.3 Routing analysis**

Provide:

- All supported routes.
- Source-destination selection.
- Shortest-path cost.
- Hop count or hop-count range.
- Next hops.
- Alternate paths.
- Equal-cost paths.
- Route dependencies.
- Unreachable destinations.
- Routing loops or inconsistent explicit routes where applicable.
- Configured route versus installed route comparison.

The user should be able to select a source and destination directly on the graph.

The application should then highlight the relevant route and explain why it was selected.

## **10.4 Reachability matrix**

A reachability matrix should be interactive.

### **Reachability analysis**

Remove R4–R5

Reachable pairs

# **20/20**

Network components

# **1**

Interactive theoretical example using the existing five-router topology.

In the finished application, selecting a matrix cell should highlight the corresponding route or explain its unreachability.

For larger networks, support grouping, filters, search and matrix zoom.

## **10.5 Traffic analysis**

Provide:

- Total configured traffic demand.
- Traffic demand per source.
- Traffic demand per destination.
- Flow distribution.
- Traffic matrix.
- High-volume flows.
- Shared-link demand.
- Bottleneck links.
- Directional offered-load ratios.
- Unrouted traffic.
- Flows affected by ECMP ambiguity.

Users should be able to distinguish traffic demand from traffic actually delivered.

## **10.6 Performance analysis**

For every available metric, report:

- Network-level aggregate.
- Per-flow performance.
- Per-link or queue performance where applicable.
- Distribution.
- Median and tail values.
- Highest-impact components.
- Relevant observation interval.
- Measurement or prediction provenance.
- Missing or unsupported metrics.

Do not average unrelated units, combine differently scoped measurements, or report a network-wide metric without specifying its aggregation rule.

## **10.7 Network issue detection**

Display an actionable issue inventory.

| Issue                    | Meaning                                          | Detection source                    |
| ------------------------ | ------------------------------------------------ | ----------------------------------- |
| Unreachable destination  | Traffic has no valid supported route             | Graph analysis                      |
| Single point of failure  | One component can disconnect part of the network | Structural analysis                 |
| Offered overload         | Configured demand exceeds known capacity         | Configuration analysis              |
| Actual congestion        | Queues or packet drops indicate congestion       | Measurement or qualified prediction |
| High latency             | Delay exceeds a defined threshold                | Measurement or prediction           |
| Excessive packet loss    | Loss exceeds a defined threshold                 | Measurement or prediction           |
| Reduced redundancy       | Fewer alternate forwarding choices               | Routing analysis                    |
| Routing mismatch         | Calculated route differs from installed route    | Lab comparison                      |
| Incomplete configuration | Required information is missing                  | Validation                          |
| Unsupported prediction   | Model is not qualified for the selected inputs   | Model eligibility                   |

Every issue should include:

- Affected component.
- Severity where justified.
- Explanation.
- Evidence.
- Relevant metrics.
- Suggested next action.
- A link to inspect the component.

# **11. Traffic configuration and visual packet journey**

Traffic cannot be an afterthought. Network performance depends heavily on how traffic shares links and queues.

## **11.1 Traffic profiles**

Support configurable:

- Constant-rate traffic.
- Poisson-like traffic where supported.
- Bursty traffic where supported.
- Dataset-defined traffic distributions.
- Single source-destination workload.
- Multiple competing flows.
- Many-to-one traffic.
- One-to-many traffic.
- Custom traffic matrix.
- Background workload.

Each profile must specify its actual assumptions.

A constant-rate UDP experiment should not be represented as identical to a GNNet Poisson workload.

## **11.2 Traffic flow creation**

The user should be able to:

- Select a source device.
- Select a destination device.
- Choose supported protocol.
- Enter traffic rate.
- Enter packet size.
- Choose arrival pattern.
- Enter experiment duration.
- Define relevant QoS or SLA requirements.
- Enable or disable a flow.
- Add multiple flows.
- Duplicate and modify traffic profiles.

## **11.3 Traffic matrix**

The matrix represents how much traffic each source intends to send to each destination.

| Source / Destination | R1 | R2 | R3 | R4 | R5 |
| -------------------- | -- | -- | -- | -- | -- |
| R1                   | –  | 8  | 2  | 0  | 4  |
| R2                   | 1  | –  | 3  | 2  | 0  |
| R3                   | 2  | 1  | –  | 0  | 5  |
| R4                   | 0  | 2  | 1  | –  | 3  |
| R5                   | 1  | 0  | 2  | 1  | –  |

Illustrative traffic matrix in Mb/s. These values are not measured laboratory traffic.

Required features:

- Editable cells.
- Row and column totals.
- Heatmap representation.
- Filter nonzero traffic.
- Search flows.
- Import traffic matrices.
- Export traffic matrices.
- Identify heavy flows.
- Highlight corresponding routes on the graph.

## **11.4 Packet journey visualization**

When a user selects a flow, show:

- Source device.
- Destination device.
- Intermediate devices.
- Traversed interfaces.
- Link capacities.
- Queue locations.
- Routing costs.
- Alternative paths.
- Available per-path performance.
- Potential bottlenecks.
- Predicted or measured delivery status.

Conceptual packet-journey visualization. Bottlenecks must be identified from actual configuration or qualified performance evidence.

Animation should be meaningful, pauseable and clearly identified as one of:

- A simulated packet journey.
- A replay of recorded observations.
- A visualization based on live counters.
- Actual captured packet events, if capture is implemented.

Animated dots must not be used to pretend that we are observing real packets when we are not.

# **12. Plan a network change**

This is the primary predictive workflow.

A user should be able to select a device or connection directly and propose one or more changes.

## **12.1 Supported change types**

| Change                     | What it modifies                                      |
| -------------------------- | ----------------------------------------------------- |
| Link failure               | Removes a connection from the supported routing state |
| Link restoration           | Reintroduces a previously unavailable connection      |
| Device failure             | Makes a device and relevant interfaces unavailable    |
| Device recovery            | Restores a device                                     |
| Interface shutdown         | Changes administrative availability                   |
| Interface recovery         | Re-enables a supported interface                      |
| Routing cost modification  | Changes routing preference                            |
| Bandwidth reduction        | Reduces configured capacity or applies a rate cap     |
| Bandwidth increase         | Increases configured capacity                         |
| Traffic increase           | Increases configured offered demand                   |
| Traffic decrease           | Decreases configured offered demand                   |
| New traffic flow           | Adds workload                                         |
| Remove traffic flow        | Removes workload                                      |
| Add connection             | Creates new connectivity                              |
| Remove connection          | Removes connectivity                                  |
| Add device                 | Changes topology structure                            |
| Remove device              | Changes topology structure                            |
| Queue configuration change | Changes supported queue parameters                    |
| Delay configuration change | Changes supported impairment parameters               |
| Routing-policy change      | Changes supported route-selection behavior            |
| Combined changes           | Multiple coordinated modifications                    |

Not every change has the same implementation requirements.

Adding a device to a proposed graph is straightforward. Deploying that device in a running network and safely restoring the original state is a separate operation requiring explicit support.

## **12.2 Independent network states**

ImpactTwin must maintain:

| State              | Purpose                               |
| ------------------ | ------------------------------------- |
| Saved baseline     | Reference configuration               |
| Observed runtime   | Actual laboratory state               |
| Draft proposal     | Unsaved proposed changes              |
| Saved scenario     | Persisted alternative configuration   |
| Predicted outcome  | Forecast tied to exact input revision |
| Intervention state | Actual experiment configuration       |
| Restored state     | Verified recovery configuration       |

The distinction is essential.

Editing a proposed bandwidth value must not change the live lab.

## **12.3 Change editor**

The interface should support:

- Direct component selection.
- Appropriate configuration controls.
- Numerical input.
- Unit selection.
- Sliders for useful bounded values.
- Before-and-after values.
- Direction selection.
- Multiple staged changes.
- Proposed changes list.
- Undo.
- Redo.
- Remove individual change.
- Reset entire proposal.
- Save scenario.
- Name scenario.
- Duplicate scenario.
- Validate proposed configuration.

Example:

### **Propose a bandwidth and traffic change**

Illustrative configuration-analysis example

Connection

**R1 → R2**

Proposed capacity

## **2 Mb/s**

Proposed traffic demand

## **8 Mb/s**

**Configured offered-load ratio**

# **400%**

Demand minus capacity

**6 Mb/s excess demand**

Configured traffic exceeds the selected capacity. Queue buildup and packet loss are possible. Their magnitude requires a compatible performance model.

This calculation is exact under the stated configuration assumptions. It is not a learned packet-loss or throughput prediction.

## **12.4 Proposal validation**

Before inference:

- Ensure all referenced components exist.
- Validate values and units.
- Check routing consistency.
- Recompute affected routes.
- Determine whether capacities and demands are known.
- Detect incompatible combinations.
- Determine model-domain support.
- Identify missing model features.
- Determine laboratory compatibility.
- Estimate operational and experimental limitations.

The user should receive actionable validation feedback, not merely a generic error.

# **13. Impact prediction: Complete output requirements**

This is the core research and engineering functionality of ImpactTwin.

For a given baseline network and proposed configuration, the platform must estimate how the change affects both network structure and performance.

We must separate **deterministic analysis** from **learned prediction**.

## **13.1 Deterministic outputs**

These should be calculated using exact supported network algorithms, not approximated unnecessarily using a neural network.

| Output                     | Calculation                                          |
| -------------------------- | ---------------------------------------------------- |
| Reachability               | Whether a valid supported route exists               |
| Routing paths              | Shortest paths or supplied explicit paths            |
| Next hops                  | Valid forwarding alternatives                        |
| Routing cost               | Total path cost                                      |
| Hop count                  | Number of traversed connections                      |
| Connected components       | Connectivity analysis                                |
| Network partitions         | Components created by changes                        |
| ECMP availability          | Equal-cost path alternatives                         |
| Structural redundancy      | Supported alternate connectivity                     |
| Configured path bottleneck | Minimum known capacity along a specified path        |
| Configured offered load    | Traffic demand divided by known capacity             |
| Affected components        | Baseline/proposed topology and dependency comparison |

These outputs are only exact within their declared routing and configuration contract.

## **13.2 Learned performance outputs**

These require validated models or qualified analytical estimators.

| Output                          | Required prediction                                               |
| ------------------------------- | ----------------------------------------------------------------- |
| Mean packet delay               | Expected end-to-end delay                                         |
| Delay variance                  | Variability in packet delay                                       |
| Jitter                          | Only under an explicitly defined and validated jitter metric      |
| Packet-loss fraction            | Fraction of generated packets expected to be dropped              |
| Link utilization                | Expected use of supported link capacity                           |
| Queue utilization               | Expected queue resource usage                                     |
| Average queue occupancy         | Average queue size                                                |
| Maximum or tail queue occupancy | Supported peak/tail queue behavior                                |
| Delivered throughput            | Actual expected delivered rate under a defined measurement window |
| Congestion                      | Supported congestion indicators derived from model outputs        |

We must not present raw GNNet generated traffic rate as delivered throughput.

## **13.3 Derived decision outputs**

Using the deterministic and learned results, compute:

- Affected devices.
- Affected interfaces.
- Changed connections.
- Changed routes.
- Changed next-hop choices.
- Affected traffic flows.
- Indirectly affected flows sharing changed resources.
- Congestion propagation.
- SLA violations.
- Threshold crossings.
- Severity.
- Prediction uncertainty.
- Alternative configurations.
- Recommended action where justified.

Affected application services can be included if the user supplies a service-to-network dependency map. Without that map, the platform cannot know which business services are affected merely from router connectivity.

## **13.4 Baseline and proposed forecasts**

For each qualified performance target, calculate:

\\[ \Delta m = m\_{\text{proposed}}-m\_{\text{baseline}} \\]

\\[ \\%\Delta m = \frac{m\_{\text{proposed}}-m\_{\text{baseline}}} {m\_{\text{baseline}}}\times100 \\]

If the baseline is zero, percentage change is undefined and should be displayed as such. Absolute change remains meaningful.

For packet loss and utilization, percentage-point differences should also be supported.

## **13.5 Prediction scope**

Each result must identify:

- Network project.
- Configuration revision.
- Proposed scenario.
- Source and destination where applicable.
- Directed interface or link where applicable.
- Traffic workload.
- Target definition.
- Unit.
- Model architecture.
- Checkpoint identity.
- Prediction timestamp.
- Feature provenance.
- Supported domain.
- Uncertainty interval.
- Eligibility status.

The platform must not show stale predictions after the user changes the underlying network configuration without identifying them as stale.

# **14. Visual impact analysis and explanation**

The output should not be a long generated paragraph saying that network performance might be affected.

It should visually answer:

- What changed?
- Where did it change?
- Which components are affected?
- How large is the effect?
- Why is the effect expected?
- How reliable is the prediction?
- What can be done about it?

## **14.1 Impact summary**

The first result view should contain a concise decision-oriented summary.

| Category       | Example result                                     |
| -------------- | -------------------------------------------------- |
| Connectivity   | All devices remain reachable                       |
| Routing        | Two forwarding choices reduced to one              |
| Affected flows | List and count from actual analysis                |
| Performance    | Baseline versus proposed predictions               |
| Congestion     | Highlighted constrained resources                  |
| SLA            | Violated, satisfied or unknown                     |
| Uncertainty    | Supported interval or reason for abstention        |
| Recommendation | Proceed, revise, validate or insufficient evidence |

Avoid a fabricated overall "network health score" or "AI confidence 98%" unless there is a defensible, documented method behind it.

## **14.2 Before-and-after topology comparison**

### **Current network**

Two equal-cost shortest routes

### **Proposed network**

One selected shortest route

R1 → R5 forwarding choices

**2 → 1**

Shortest path metric

**30 → 30**

Reachability

Preserved

Based on our previously verified OSPF cost-change experiment. Highlights represent selected shortest paths, not measured traffic allocation.

The production implementation should support:

- Side-by-side comparison.
- Overlay comparison on one canvas.
- Toggle between configurations.
- Synchronized zoom and pan.
- Synchronized component selection.
- Highlight added components.
- Highlight removed components.
- Highlight modified connections.
- Highlight indirectly affected flows.
- Display numerical differences directly on graph labels.
- Filter unchanged components.
- Inspect changes one at a time.

## **14.3 Performance comparison**

The impact page should include a table such as:

| Metric          | Baseline forecast | Proposed forecast | Change              | Interpretation           |
| --------------- | ----------------- | ----------------- | ------------------- | ------------------------ |
| Delay           | Model result      | Model result      | Absolute / relative | Faster or slower         |
| Packet loss     | Model result      | Model result      | Percentage points   | Better or worse delivery |
| Delay variance  | Model result      | Model result      | Absolute / relative | More or less variable    |
| Goodput         | Qualified result  | Qualified result  | Absolute / relative | Delivery capacity effect |
| Utilization     | Qualified result  | Qualified result  | Percentage points   | Resource pressure        |
| Queue occupancy | Qualified result  | Qualified result  | Absolute / relative | Potential queue buildup  |
| Reachability    | Exact result      | Exact result      | Changed pairs       | Connectivity impact      |

Rows must show actual computed values at runtime. Unsupported results should include the specific reason and what additional configuration, evidence or modeling is required.

## **14.4 Impact propagation**

A proposed change can affect more than the modified connection.

For example:

**Bandwidth reduction**

Capacity of a connection decreases.

**Higher offered-load ratio**

Existing traffic competes for less capacity.

**Queue pressure**

Packets may accumulate or be dropped.

**Flow performance degradation**

Supported predictions may show increased delay or loss.

**Potential SLA violation**

User-defined performance thresholds may be exceeded.

This is the kind of visual explanation a beginner should receive.

For advanced users, provide the underlying flow dependencies, link loads, queue parameters, model outputs and relevant input assumptions.

## **14.5 Affected-component inventory**

Organize impact into:

| Impact type             | Information                                        |
| ----------------------- | -------------------------------------------------- |
| Direct changes          | Components explicitly edited                       |
| Routing effects         | Paths and next hops that change                    |
| Shared-resource effects | Flows sharing altered link or queue resources      |
| Connectivity effects    | Newly unreachable devices and flows                |
| Performance effects     | Qualified changes in delay, loss and other metrics |
| Service effects         | Declared services relying on affected flows        |
| Uncertain effects       | Potential impacts lacking sufficient evidence      |

Users should be able to click any affected component to locate it on the graph.

## **14.6 Explainability**

Explanations should be generated from actual supported evidence.

Examples:

- A route changed because its previous outgoing interface cost increased.
- A flow became unreachable because every supported path to its destination was removed.
- A configured bottleneck exists because the selected path contains a link with lower capacity than the others.
- A predicted increase in queue occupancy is associated with a change in offered load and capacity under a supported queue model.
- A prediction is uncertain because the network topology or workload differs from the validated model domain.

For advanced model explainability, investigate:

- Input sensitivity.
- Controlled feature perturbations.
- Route and link contribution analysis.
- Ablation comparisons.
- Validated attribution methods.

Attention weights should not automatically be treated as causal explanations.

# **15. SLA and risk intelligence**

The user should be able to specify what acceptable network performance means for their own application.

## **15.1 SLA configuration**

Allow users to define:

- Maximum acceptable latency.
- Maximum acceptable packet loss.
- Maximum acceptable delay variation.
- Minimum required delivered throughput.
- Maximum acceptable utilization.
- Required reachability.
- Minimum redundancy.
- Flow priority.
- Service criticality.

Example thresholds may be available for educational workloads such as:

- Web traffic.
- Video streaming.
- Voice communication.
- File transfer.
- Interactive applications.
- Critical service communication.

These should be labeled example policies, not universal SLA standards.

## **15.2 Interactive risk interpretation**

### **Evaluate a proposed change against an SLA**

Illustrative forecasts for explaining the interface only

Maximum latency

**20 ms**

Maximum packet loss

**5%**

| Metric  | Example forecast | Result       |
| ------- | ---------------- | ------------ |
| Latency | 18 ms            | Within limit |
| Loss    | 8%               | Violation    |

These are fictional example forecasts. Actual SLA decisions must use qualified predictions and their uncertainty.

## **15.3 Risk classification**

Risk classification should be evidence-based.

| Result               | Interpretation                                                           |
| -------------------- | ------------------------------------------------------------------------ |
| Within limits        | Supported results satisfy the selected requirements                      |
| Potential risk       | Uncertainty overlaps an SLA threshold or structural vulnerability exists |
| Predicted violation  | Qualified forecast exceeds a selected threshold                          |
| Measured violation   | Actual observations exceed a threshold                                   |
| Connectivity failure | Deterministic analysis finds an unreachable required endpoint            |
| Unknown              | Required prediction or evidence is unavailable                           |

A risk assessment must not classify an unknown result as safe.

## **15.4 Recommendations**

Recommendations should be generated by evaluating supported alternatives.

Possible recommendations include:

- Increase link capacity.
- Retain existing capacity.
- Reduce workload.
- Change routing costs.
- Restore a failed connection.
- Introduce a redundant connection.
- Redistribute traffic using supported routing settings.
- Separate competing traffic flows.
- Change supported queue configuration.
- Avoid applying a proposed change.
- Validate experimentally before making a decision.

The system must explain which metric or constraint motivates the recommendation.

# **16. Alternative configuration comparison**

Users should be able to compare multiple possible solutions, not just the current state and one change.

## **16.1 Scenario management**

Support:

- Create alternative.
- Name alternative.
- Duplicate proposal.
- Modify alternative.
- Save alternative.
- Compare alternatives.
- Delete or archive alternative.
- Mark preferred option.
- Restore original baseline.
- Reproduce a previous comparison.

## **16.2 Comparison functionality**

Each scenario must be evaluated using the same:

- Baseline network.
- Traffic definitions unless intentionally changed.
- Prediction target definitions.
- Selected model versions.
- Relevant SLA constraints.
- Measurement assumptions.

Example comparison layout:

| Alternative           | Connectivity    | Delay            | Loss             | Congestion      | Decision  |
| --------------------- | --------------- | ---------------- | ---------------- | --------------- | --------- |
| Current configuration | Actual analysis | Qualified result | Qualified result | Actual analysis | Reference |
| Proposed change A     | Actual analysis | Qualified result | Qualified result | Actual analysis | Evaluate  |
| Alternative B         | Actual analysis | Qualified result | Qualified result | Actual analysis | Evaluate  |
| Alternative C         | Actual analysis | Qualified result | Qualified result | Actual analysis | Evaluate  |

The user should be able to rank alternatives by their own priorities:

- Lowest latency.
- Lowest packet loss.
- Highest delivered throughput.
- Highest resilience.
- Fewest configuration changes.
- Minimum capacity upgrade.
- Satisfaction of required SLAs.

Avoid a single arbitrary weighted score. If multi-objective ranking is implemented, expose the weights, constraints and trade-offs.

# **17. Digital twin: Real FRRouting and Containerlab execution**

The digital twin must represent more than a visual network design.

Our actual implementation uses virtual network devices running FRRouting inside containers connected through Containerlab.

## **17.1 Separation of network representations**

| Layer             | Responsibility                                           |
| ----------------- | -------------------------------------------------------- |
| Canonical network | Persistent configuration and topology model              |
| Visual twin       | Interactive representation of network state              |
| Analytical twin   | Exact routing and configuration-derived analysis         |
| Predictive twin   | Learned and qualified analytical performance forecasts   |
| Executable twin   | Compatible network deployed through FRR and Containerlab |
| Measurement layer | Actual observations and experiment evidence              |

These layers must remain linked through stable device, interface, flow and configuration identities.

## **17.2 Laboratory deployment**

For a selected compatible network:

1. Validate configuration.
2. Determine routing compatibility.
3. Determine workload compatibility.
4. Check local resources.
5. Generate a Containerlab topology file.
6. Generate per-router FRR configurations.
7. Allocate isolated management networking.
8. Prepare a checksummed deployment bundle.
9. Present a deployment review.
10. Obtain explicit authorization.
11. Start the isolated network.
12. Verify container startup.
13. Verify interface configuration.
14. Verify routing convergence.
15. Verify reachability.
16. Bind observed state to the saved configuration revision.

## **17.3 Resource-aware deployment**

Our laptop cannot be assumed to support every dataset topology at arbitrary scale.

The application should distinguish:

| Network                  | Analysis support                    | Live deployment                                  |
| ------------------------ | ----------------------------------- | ------------------------------------------------ |
| Small beginner network   | Supported within solver contract    | Already verified on selected topologies          |
| 25–50-node GNNet network | Intended primary GNN domain         | Requires compatibility and resource verification |
| Larger GNNet network     | Subject to solver and model support | Resource-dependent                               |
| Custom network           | Supported when valid                | Requires deployment eligibility                  |

We have observed low idle memory use in a three-router generated lab, but that is not sufficient evidence for arbitrary 50-router deployment with active traffic.

Measure:

- Startup time.
- Routing convergence.
- Idle RAM.
- Peak RAM.
- CPU usage.
- Container storage.
- Workload resource requirements.
- Monitoring overhead.
- Training interference.

Analysis-only operation should remain available when live deployment is infeasible.

## **17.4 GNNet-to-FRR translation**

For compatible GNNet scenarios, generate corresponding:

- Devices.
- Point-to-point interfaces.
- Address assignments.
- Supported routing configuration.
- Link capacity controls.
- Queue configuration where reproducible.
- Traffic generators.
- Probe endpoints.

Then verify whether the realized FRR routes match the original dataset routes.

If they do not match:

- Identify the mismatch.
- Retain the original GNNet scenario.
- Do not silently overwrite the routing.
- Create a separately identified FRR-derived scenario if appropriate.
- Use supported routing semantics for predictions and comparisons.
- Explain which behavior could not be recreated.

**This translation is not equivalent to reproducing GNNet's entire simulation environment.** Metric definitions, workload generation, service discipline and timing differences still matter.

# **18. Live network monitoring**

The actual application should feel alive because it receives meaningful observations, not because we animate everything.

## **18.1 Monitoring inventory**

Display live or recently collected:

- Running devices.
- Administrative interface status.
- Operational interface status.
- IP configuration.
- OSPF neighbors.
- Adjacency state.
- Installed routing table.
- Route changes.
- Interface packet counts.
- Interface byte counts.
- Drop counters.
- Available queue backlog.
- Traffic generator status.
- Receiver payload measurements.
- Active experiments.
- Restoration or recovery status.

## **18.2 Live status management**

Each observation should have:

- Observation timestamp.
- Collection interval.
- Network revision.
- Runtime identity.
- Source command or collector.
- Measurement scope.
- Unit.
- Freshness indicator.
- Error state.

Show different statuses for:

- Live.
- Recently updated.
- Stale.
- Offline.
- Historical.
- Not collected.
- Unsupported.

A green connection indicator should not appear merely because a container exists if routing or interface state is unknown.

## **18.3 Performance charts**

The following charts should be available where supported:

| Chart                   | Information                            |
| ----------------------- | -------------------------------------- |
| Latency time series     | Changes in delay or RTT over time      |
| Packet-loss timeline    | Delivery degradation                   |
| Throughput timeline     | Receiver delivery rate                 |
| Interface traffic chart | Directional byte or packet rates       |
| Queue occupancy chart   | Queue buildup and drainage             |
| Queue-drop chart        | Observed drop counter deltas           |
| Utilization chart       | Capacity usage                         |
| Route-change timeline   | Forwarding changes                     |
| Neighbor-state timeline | Routing adjacency events               |
| Experiment timeline     | Baseline, intervention and restoration |

Charts should support tooltips, relevant zoom, time-range selection, legend toggles, event markers and selection synchronization with the graph.

## **18.4 Monitoring efficiency**

Use bounded collection intervals, caching, batching and backoff where appropriate.

Do not launch expensive Docker commands every time an animation frame renders.

Monitoring must not interfere excessively with laboratory measurements or GNN training.

# **19. Experiment execution and validation**

Users should be able to validate a proposed change through the interface.

At present, our verified laboratory experiments are mainly executed by a local CLI runner. The completed product should safely integrate that capability with the application.

## **19.1 Experiment configuration**

The user should be able to choose:

- Network project.
- Saved baseline revision.
- Proposed configuration.
- Experiment type.
- Traffic profiles.
- Measurement targets.
- Probe count.
- Workload duration.
- Number of repetitions.
- Supported convergence conditions.
- Sham control inclusion.
- Restoration requirements.

Guided mode should provide sensible, tested defaults. Advanced mode should permit compatible adjustments.

## **19.2 Prediction must precede intervention**

Before applying the change:

- Validate the proposal.
- Produce qualified deterministic results.
- Produce qualified performance forecasts.
- Save input configuration hashes or revision identities.
- Save model version and checkpoint identity.
- Save predicted values and uncertainty.
- Record the prediction timestamp.

Otherwise, we cannot convincingly demonstrate that a prediction was made before the experimental outcome became known.

## **19.3 Experiment lifecycle**

1

**Preflight**Check runtime, identity, resources and recovery state.

2

**Baseline measurement**Record original routes, interfaces and performance.

3

**Apply intervention**Execute only the explicitly authorized change.

4

**Verify convergence**Check actual routing and operational state.

5

**Measure intervention**Collect comparable traffic and performance evidence.

6

**Restore**Recover the original configuration.

7

**Verify restoration**Compare routes, configuration, reachability and supported counters.

8

**Compare results**Evaluate prediction against measurement.

## **19.4 Experiment progress**

Show:

- Current stage.
- Completed stages.
- Selected intervention.
- Affected devices.
- Live or recent observed routing state.
- Measurement progress.
- Errors.
- Cancellation status.
- Restoration status.
- Recovery instructions if restoration cannot be verified.

Do not display a fabricated completion percentage when the total duration is not known.

## **19.5 Safe execution architecture**

The interface should submit a validated structured experiment plan to a controlled local execution service.

Requirements:

- Allow-listed operations.
- Explicit deployment ownership.
- Immutable baseline revision.
- Per-lab locking.
- No overlapping unsafe mutations.
- Journaled original configuration.
- Crash recovery.
- Cancellation handling.
- Scoped restoration.
- Verification after restoration.
- Explicit `restoration_pending` state.
- No unauthenticated privileged Docker TCP socket.
- No arbitrary command execution from browser inputs.
- No mutation of unrelated containers.

The current WSL-based native Docker setup should be retained. There is no need to introduce Docker Desktop as a second execution dependency.

## **19.6 Supported experiment types**

Our completed or partially verified laboratory framework already covers:

| Intervention                           | Existing evidence                                    |
| -------------------------------------- | ---------------------------------------------------- |
| OSPF cost changes                      | Verified                                             |
| Redundant link failure                 | Verified                                             |
| Restoration                            | Verified for tested interventions                    |
| Bandwidth shaping                      | Verified                                             |
| Traffic-rate variation                 | Verified                                             |
| Combined bandwidth and traffic changes | Verified                                             |
| Sham controls                          | Verified                                             |
| Generated custom topology startup      | Verified on a three-router topology                  |
| Repeated UDP calibration               | Launched; latest local outcome not yet verified here |

The remaining experiments should be generalized and tied to the selected network project and revision.

Additional experiments include:

- Device failure and recovery.
- Partition-producing link failure.
- Multiple simultaneous link failures where supported.
- Competing traffic flows.
- Multiple bottlenecks.
- Supported queue modifications.
- Supported artificial delay.
- Different network sizes.
- Different route lengths.
- Different traffic distributions.
- Different workload intensities.

These are required investigation categories, not permission to execute arbitrary uncontrolled laboratory actions.

# **20. Experimental measurement definitions**

This is critical because incorrect measurement definitions will invalidate both training and our final comparative research.

| Metric           | Correct meaning                                                                    |
| ---------------- | ---------------------------------------------------------------------------------- |
| Packet delay     | Time taken by a packet to travel from source to destination                        |
| RTT              | Time for a request and its response to complete a round trip                       |
| Delay variance   | Statistical variance of the defined delay observations                             |
| Jitter           | A specified measure of delay variation                                             |
| Packet loss      | Missing or dropped packets divided by the appropriate sent/generated count         |
| Offered traffic  | Traffic the sender intends or attempts to inject                                   |
| Goodput          | Delivered useful payload bits divided by the defined receiver observation interval |
| Throughput       | Delivered data rate at a defined observation point and interval                    |
| Capacity         | Configured or physical upper-rate property                                         |
| Utilization      | Used service rate relative to a defined capacity                                   |
| Queue occupancy  | Number of packets or bytes waiting in the specified queue                          |
| Queue drops      | Packets discarded by the specified queue during an interval                        |
| Overlimits       | Rate-control events, not necessarily packet drops                                  |
| Convergence time | Time from intervention until a defined routing convergence criterion is satisfied  |

## **20.1 The GNNet-to-lab measurement problem**

Our dataset's mean packet delay is a simulator one-way target.

Our initial laboratory ping measurements are round-trip times.

They cannot be compared directly as though they were the same metric.

We must choose and validate compatible measurements, potentially using:

- Properly instrumented one-way probes.
- Verified shared timing assumptions in the isolated environment.
- Separate RTT prediction targets.
- Calibration models that account for measurement differences.
- Paired workload and route evidence.

We also need to ensure that queue parameters, generated rates, packet sizes and receiver windows are compatible with the selected prediction task.

## **20.2 Scientific comparison**

A meaningful experiment should include:

- Matched baseline and intervention traffic.
- Defined measurement windows.
- Repeated trials.
- Sham controls.
- Consistent probe definitions.
- Explicit routing state.
- Verified configuration change.
- Verified restoration.
- Raw measurement retention.
- Separation from concurrent heavy workloads.
- Independent calibration and evaluation groups.

One successful experiment proves functionality. It does not establish general model accuracy.

# **21. The complete AI prediction architecture**

We must retain our original four-algorithm research objective.

The platform should not simply use whichever model happened to produce the lowest error during one small experiment.

## **21.1 Original four GNN algorithms**

**GraphSAGE**

Aggregates neighborhood information to learn node representations.

**ChebNet**

Uses spectral graph filters to capture multi-hop dependencies.

**ResGatedGCN**

Uses gated edge relationships and residual learning.

**GraphTransformer**

Uses attention mechanisms to model complex graph interactions.

The diagrams explain the general architectural concepts. They are not exact implementation diagrams of our current model code.

## **21.2 Model responsibilities**

Each original algorithm should be evaluated on common supported prediction tasks, particularly:

- Mean packet delay.
- Delay variance.
- Packet-loss fraction.

Additional compatible output heads should be investigated for:

- Link utilization.
- Queue utilization.
- Queue occupancy.

We must compare equivalent targets and units across architectures.

It is acceptable for different architectures to perform best on different targets. A single universal model is not a requirement.

## **21.3 Additional reference models**

Include suitable non-GNN baselines:

- Mean or median predictor.
- Random Forest.
- Configuration-aware load baseline.
- Capacity-based throughput reference.
- Queueing-inspired analytical reference under its valid assumptions.
- Isotonic or other validated monotonic loss reference.

Our existing research also considered an ordered-route GRU.

A RouteNet-style flow–link–queue architecture is a promising additional comparison because it represents shared network resources more directly.

Neither the ordered-route GRU nor RouteNet-style modeling should silently replace the four original GNNs.

## **21.4 Model input information**

The prediction engine must consume configuration-only features that would actually be available before applying a proposed change.

### **Node features**

- Connectivity.
- Incoming and outgoing degree.
- Configured capacity summaries.
- Configured traffic summaries.
- Structural properties.
- Supported routing-related features.

### **Link features**

- Source and destination.
- Direction.
- Capacity.
- Routing cost where available.
- Offered traffic.
- Configured load ratio.
- Port identity.
- Queue parameters.
- Administrative availability.

### **Path features**

- Ordered sequence of traversed links.
- Source and destination.
- Hop count.
- Bottleneck capacity.
- Relevant path load.
- Position within the route.
- Shared-resource exposure.
- Traffic demand.

### **Traffic features**

- Offered rate.
- Packet size.
- Traffic distribution.
- Supported protocol or workload metadata.
- Competing flows.
- Demand matrix.

### **Queue features**

- Queue discipline.
- Queue capacity.
- Service configuration.
- Scheduling parameters where available.

Measured packet delay, measured queue outcomes, generated/drop labels and other target outcomes must not leak into the features used to predict those same unknown outcomes.

## **21.5 Shared-resource representation**

Networking performance is influenced by interactions between flows, links and queues.

Conceptual representation for architectural investigation. Multiple traffic flows compete for shared links and queues.

We need to ensure the existing GNN architectures receive meaningful shared-resource information and ordered route information.

If node-level message passing proves insufficient, architecture-specific improvements should be compared fairly rather than added indiscriminately.

## **21.6 Prediction dispatcher**

A modular inference service should:

- Validate the network input.
- Construct compatible features.
- Determine supported targets.
- Check model eligibility.
- Select the appropriate checkpoint.
- Run inference for the baseline state.
- Run inference for the proposed state.
- Compute changes.
- Attach uncertainty.
- Return results with provenance.
- Explain unsupported outputs.

This architecture allows us to retrain or replace models without rebuilding the entire frontend.

# **22. Data training: Complete training requirements**

This is the part we will return to immediately after finalizing the product specification.

Our training strategy must be driven by the actual outputs the application needs.

## **22.1 Training population**

Based on the latest committed research evidence:

## **Current training exposure**

Latest committed status: 10 December 2026

Eligible training paths

# **173 million**

Eligible scenarios

# **120,000**

**GraphSAGE campaign**

1,248,900

0.722% of eligible paths visited

**ChebNet campaign**

921,300

0.533% of eligible paths visited

Scenarios visited in each campaign

**21,900 / 120,000**

18.25% scenario exposure. These are campaign-level exposure counts, not final selected-checkpoint coverage or a measure of accuracy.

Our earlier model comparisons and these two extended campaigns are useful, but the training phase remains incomplete.

## **22.2 Do we have sufficient data?**

There are two different questions.

| Question                                                            | Current answer                                           |
| ------------------------------------------------------------------- | -------------------------------------------------------- |
| Do we possess a substantial simulator dataset?                      | Yes                                                      |
| Have we trained sufficiently reliable models using it?              | Not yet established                                      |
| Does GNNet provide mean delay labels?                               | Yes                                                      |
| Does it provide delay-variation information?                        | Yes, including variance-related data                     |
| Can packet loss be derived?                                         | Yes, from compatible generated and dropped packet counts |
| Does it provide port and queue measurements?                        | Yes                                                      |
| Does its raw bandwidth field establish receiver goodput?            | No                                                       |
| Does it directly establish real FRR performance?                    | No                                                       |
| Does it provide every required counterfactual intervention outcome? | No                                                       |
| Do we have enough diverse lab calibration data?                     | Not yet established                                      |

**The primary problem is not a shortage of raw GNNet data. It is training sufficiency, target compatibility, architecture suitability and validation.**

## **22.3 Required training targets**

| Target                   | Dataset source                  | Training unit        |
| ------------------------ | ------------------------------- | -------------------- |
| Mean delay               | GNNet path outcome              | Directed active path |
| Delay variance           | GNNet variation label           | Directed active path |
| Packet loss              | Generated/drop counts           | Directed active path |
| Link utilization         | Compatible port statistics      | Directed port        |
| Queue occupancy          | Compatible queue statistics     | Queue                |
| Queue utilization        | Compatible queue statistics     | Queue                |
| Delivered goodput        | Receiver-compatible measurement | Flow/receiver window |
| Lab RTT or one-way delay | Controlled lab evidence         | Defined probe flow   |

Delivered goodput and lab-compatible latency may require additional datasets, qualified analytical modeling or targeted laboratory training.

We must not force every target into a path-level GNN if the correct target belongs to a port or queue.

## **22.4 Data preparation**

The preprocessing pipeline should:

- Preserve official splits.
- Preserve compressed raw archives.
- Identify eligible scenarios.
- Validate stability status.
- Extract directed graph structure.
- Align routing matrices.
- Extract traffic distributions.
- Align path outcomes.
- Validate port and queue identity.
- Apply scenario-specific capacity overrides.
- Identify inactive paths.
- Mask unavailable labels.
- Validate target ranges.
- Preserve units.
- Detect malformed records.
- Prevent leakage.
- Store compact reusable representations.
- Maintain dataset fingerprints.

We already implemented and verified significant portions of this process. Future changes must preserve that verified behavior.

## **22.5 Sampling and coverage**

Training must cover different:

- Node counts.
- Graph structures.
- Routing matrices.
- Path lengths.
- Traffic intensities.
- Packet sizes.
- Queue conditions.
- Congestion levels.
- Packet-loss conditions.
- Rare but important configurations.

A model trained predominantly on low-loss, lightly loaded paths may perform well on average while failing in exactly the situations ImpactTwin is designed to predict.

The audited training population contains approximately 91.35% zero-loss paths. That imbalance requires explicit evaluation of both zero-loss and nonzero-loss conditions.

## **22.6 Fair comparison protocol**

Train all four original GNN architectures under comparable experimental conditions.

Control:

- Training partition.
- Training cohort.
- Feature availability.
- Target definitions.
- Data normalization.
- Validation partition.
- Sampling seeds.
- Initialization seeds.
- Optimization budget.
- Hyperparameter-search budget.
- Resource constraints.
- Checkpoint selection rules.

Record:

- Unique paths visited.
- Unique scenarios visited.
- Topology–routing coverage.
- Number of optimizer updates.
- Number of sample presentations.
- Epoch counts.
- Architecture.
- Parameter count.
- Hyperparameters.
- Runtime.
- Peak memory.
- Validation results.
- Selected checkpoint.

Equal epoch counts alone do not guarantee a fair comparison if architectures encounter different numbers of examples or receive unequal tuning budgets.

## **22.7 Automated training campaign**

We should use a restartable training supervisor rather than manually asking Codex to run one experiment after another.

Required capabilities:

- Resume from durable checkpoints.
- Preserve optimizer state.
- Preserve scheduler state.
- Preserve random-number-generator state.
- Preserve data-loading cursor.
- Track unique exposure.
- Preserve earlier best checkpoints.
- Support architecture-specific campaigns.
- Support target-specific campaigns.
- Evaluate periodically.
- Detect validation deterioration.
- Adjust learning rate according to predeclared rules.
- Record resource consumption.
- Prevent uncontrolled memory or disk growth.
- Continue independently of Codex.
- Recover after ordinary interruption.

The existing archive-local restartable engine is the foundation.

## **22.8 Training progression and stopping**

Our goal is not to train an arbitrary number of epochs and announce completion.

We need progression criteria based on:

- Training coverage.
- Development accuracy.
- Tail error.
- Rare-condition performance.
- Congestion-specific performance.
- Learning-curve stability.
- Generalization.
- Reproducibility across cohorts.
- Baseline improvement.
- Calibration.
- Available computational resources.

Full eligible-population exposure remains an objective, but we cannot guarantee that processing every one of the 173 million paths is computationally practical or necessarily optimal.

We must document the actual exposure and justify the stopping decision.

## **22.9 Diagnose the observed wider-training problem**

The earlier selected checkpoints performed better than later wider checkpoints on disjoint GNNet development archives.

| Candidate             | Delay MAE   | Delay variance MAE |
| --------------------- | ----------- | ------------------ |
| Earlier selected      | **0.06135** | **0.02107**        |
| Later completed wider | 0.06495     | 0.02394            |

These are raw simulator target units, not milliseconds.

Potential issues to investigate:

- Learning-rate sensitivity.
- Changes in sampling distribution.
- Cohort composition.
- Different congestion prevalence.
- Catastrophic forgetting or interference.
- Target imbalance.
- Inadequate path representation.
- Insufficient shared-resource modeling.
- Architecture limitations.
- Optimization instability.
- Feature normalization compatibility.
- Objective function limitations.

These are hypotheses to test, not established causes.

We must preserve the earlier best checkpoints while diagnosing them.

## **22.10 Train for change-impact accuracy**

Our application does not merely need accurate absolute values.

It needs accurate differences between network configurations.

We therefore need evaluation of:

- Baseline performance prediction.
- Proposed-state performance prediction.
- Absolute change prediction.
- Percentage change prediction.
- Direction of performance change.
- Ranking of alternative configurations.
- Detection of threshold violations.

GNNet contains varying scenarios, but it does not automatically provide a verified paired intervention dataset for every possible configuration change.

We must construct valid matched comparisons where the scenario design supports them, and use controlled laboratory experiments for compatible change-specific validation.

# **23. Final four-algorithm comparative research**

This is mandatory for our project.

The four original algorithms remain:

1. GraphSAGE.
2. ChebNet.
3. ResGatedGCN.
4. GraphTransformer.

We should provide a final comparative answer explaining which model performs best, for which target, under which conditions, and at what computational cost.

## **23.1 Preliminary evidence**

Our previous matched two-cohort development comparison produced:

00.0350.070.1050.14GraphSAGEChebNetResGatedGCNGraphTransformer

00.0070.0140.0210.028GraphSAGEChebNetResGatedGCNGraphTransformer

| Algorithm        | Delay MAE ↓ | Variance MAE ↓ |
| ---------------- | ----------- | -------------- |
| GraphSAGE        | **0.06248** | 0.02552        |
| ChebNet          | 0.06519     | **0.02294**    |
| ResGatedGCN      | 0.09443     | 0.02344        |
| GraphTransformer | 0.12642     | 0.02488        |

These are preliminary development comparisons. They do not establish final rankings.

GraphSAGE and ChebNet subsequently received more training than the other two architectures. Therefore, a final fair comparison still requires appropriate matched training and tuning budgets.

## **23.2 Final evaluation metrics**

| Metric                      | What it evaluates                                        |
| --------------------------- | -------------------------------------------------------- |
| MAE                         | Average absolute prediction error                        |
| RMSE                        | Error magnitude with greater sensitivity to large errors |
| R²                          | Explained variation relative to a reference              |
| MAPE                        | Relative error for appropriate nonzero targets           |
| WAPE                        | Aggregate relative error where meaningful                |
| Bias                        | Systematic overprediction or underprediction             |
| Median absolute error       | Typical prediction error                                 |
| P95 absolute error          | Large-error behavior                                     |
| Worst-supported-group error | Reliability across difficult conditions                  |
| Delta MAE                   | Error in predicted network performance change            |
| Direction agreement         | Correct prediction of improvement or degradation         |
| SLA violation detection     | Identification of threshold breaches                     |
| Interval coverage           | Reliability of uncertainty intervals                     |
| Interval width              | Practical usefulness of uncertainty                      |
| Prediction coverage         | Proportion of eligible inputs receiving predictions      |
| Inference latency           | Prediction response time                                 |
| Training runtime            | Computational cost of fitting                            |
| Peak RAM                    | Memory efficiency                                        |
| Model size                  | Storage and deployment cost                              |

For packet loss, evaluate zero-loss and positive-loss cases separately, as well as congestion-specific errors.

For decision classification, precision, recall and false-negative rates can be useful where the relevant ground truth and classification thresholds are defined.

## **23.3 Generalization evaluation**

Compare performance across:

- Network sizes.
- Unseen topology structures.
- Routing configurations.
- Short and long routes.
- Low and high traffic loads.
- Rare congestion cases.
- Zero-loss and positive-loss cases.
- Different supported simulation settings.
- Different workload distributions.
- Compatible laboratory scenarios.

Report grouped uncertainty and confidence intervals at the scenario or archive level where observations are dependent.

Do not treat millions of paths from shared scenarios as millions of independent experiments.

## **23.4 Final algorithm selection**

The final selection should answer:

| Question                                    | Required conclusion                      |
| ------------------------------------------- | ---------------------------------------- |
| Best delay predictor                        | Based on independent evidence            |
| Best delay-variance predictor               | Based on independent evidence            |
| Best packet-loss predictor                  | Based on independent evidence            |
| Most computationally efficient architecture | Measured runtime and resource comparison |
| Most reliable under congestion              | Supported high-load evaluation           |
| Best generalization                         | Independent topology/scenario evaluation |
| Best change-impact prediction               | Paired delta evaluation                  |
| Recommended application model               | Qualified per-target selection           |

It may turn out that a simpler analytical baseline outperforms every GNN for one target. We must report that honestly.

Our objective is reliable prediction, not proving in advance that GNNs must win every comparison.

## **23.5 Model comparison inside the application**

The user should be able to choose:

- Automatic best qualified model.
- GraphSAGE.
- ChebNet.
- ResGatedGCN.
- GraphTransformer.
- Available baseline models.
- Additional research architectures if implemented.

The comparison screen should provide:

- Same network and input configuration.
- Same prediction target.
- Predictions from each selected model.
- Known reference outcome where permitted.
- Validation MAE and RMSE.
- Inference time.
- Uncertainty.
- Model eligibility.
- Reasons for model selection.
- Architecture explanation.

This lets us demonstrate the comparative research objective directly in the product.

# **24. Uncertainty and model reliability**

The platform must communicate not only what a model predicts but also how reliable that prediction is within the validated domain.

## **24.1 Prediction eligibility**

For each proposed network, check:

- Supported node-count range.
- Topology properties.
- Route length.
- Routing semantics.
- Traffic distribution.
- Packet size.
- Offered-load range.
- Queue discipline.
- Missing features.
- Model target compatibility.
- Validation support.
- Simulator versus laboratory domain.

A 25-node network is not automatically supported merely because the training data includes 25-node graphs. Other feature and routing assumptions also need to match.

## **24.2 Domain indicators**

| Status             | Meaning                                                       |
| ------------------ | ------------------------------------------------------------- |
| Qualified          | Prediction inputs fall within a validated support contract    |
| Limited support    | Some extrapolation exists and has bounded supporting evidence |
| Out of domain      | Relevant inputs differ from the validated domain              |
| Incomplete input   | Required configuration features are missing                   |
| Unsupported target | No qualified model exists for the requested target            |

## **24.3 Prediction intervals**

Where justified, display:

- Point prediction.
- Lower interval.
- Upper interval.
- Nominal coverage level.
- Empirical evaluation coverage.
- Calibration dataset scope.
- Relevant limitations.

### **How uncertainty should be displayed**

Illustrative prediction: 18 ms with a 10–24 ms interval. The 20 ms SLA threshold lies inside the interval, so the decision remains uncertain.

The current exploratory GNNet interval checks used only 18 disjoint evaluation archives per partition. The intervals were broad, and they do not establish calibrated laboratory prediction.

## **24.4 Uncertainty in predicted changes**

Before-and-after prediction intervals do not automatically provide a valid uncertainty interval for their difference.

We should calibrate predicted deltas using paired evidence where possible.

For SLA decisions, consider whether the uncertainty interval:

- Lies below the threshold.
- Lies above the threshold.
- Overlaps the threshold.
- Is unavailable.

The interface should explain this visually.

# **25. Model training and research workspace**

The research workspace should expose our substantial engineering effort in an understandable way.

It should not consist solely of collapsed text sections.

## **25.1 Dataset explorer**

Display:

- Dataset name.
- Source.
- Dataset size.
- Number of archives.
- Number of eligible scenarios.
- Number of active paths.
- Node-count distribution.
- Topology–routing coverage.
- Path-length distribution.
- Traffic-load distribution.
- Packet-loss distribution.
- Queue and port target availability.
- Official split definitions.
- Sampling strategy.
- Missing-label statistics.

## **25.2 Training dashboard**

For each architecture and target:

- Campaign status.
- Current stage.
- Current epoch.
- Archive cursor.
- Unique scenarios.
- Unique paths.
- Sample presentations.
- Optimizer updates.
- Training loss.
- Development MAE.
- Development RMSE.
- Learning rate.
- Checkpoint history.
- Best checkpoint.
- Last checkpoint.
- Runtime.
- Peak memory.
- Stop or pause reason.
- Restartability status.

Distinguish actual local process status from historical campaign reports.

## **25.3 Learning curves**

Display:

- Training loss over updates or epochs.
- Validation loss.
- Validation MAE.
- Target-specific learning curves.
- Training exposure versus performance.
- Learning-rate changes.
- Checkpoint promotions.
- Stagnation or deterioration.
- Resource consumption.

Do not present decreasing training loss as evidence of improving generalization.

## **25.4 Evaluation dashboard**

Provide:

- Comparative performance tables.
- Error distributions.
- Predicted-versus-actual scatter plots.
- Residual plots.
- Bias analysis.
- Tail errors.
- Performance by network size.
- Performance by hop count.
- Performance by traffic load.
- Positive-loss versus zero-loss analysis.
- Uncertainty coverage.
- Risk–coverage trade-offs.
- Computational cost.
- Independent final evaluation results after model freeze.

## **25.5 Research reproducibility**

Every report should identify:

- Dataset partition.
- Scenario selection.
- Training code version.
- Configuration.
- Random seed.
- Model architecture.
- Checkpoint.
- Feature schema.
- Target schema.
- Execution command.
- Evaluation results.
- Relevant limitations.

The interface should allow advanced users to download the associated research evidence.

# **26. Prediction-versus-measurement comparison**

After completing an experiment, the platform should display the predicted and actual outcomes together.

## **26.1 Comparison table**

| Metric           | Predicted baseline | Predicted intervention | Measured baseline | Measured intervention |
| ---------------- | ------------------ | ---------------------- | ----------------- | --------------------- |
| Compatible delay | Forecast           | Forecast               | Observation       | Observation           |
| Packet loss      | Forecast           | Forecast               | Observation       | Observation           |
| Goodput          | Forecast           | Forecast               | Observation       | Observation           |
| Queue occupancy  | Forecast           | Forecast               | Observation       | Observation           |
| Route            | Calculated         | Calculated             | Installed         | Installed             |
| Reachability     | Calculated         | Calculated             | Probed            | Probed                |

Only compare corresponding compatible metrics.

Do not calculate prediction error between GNNet one-way delay and laboratory RTT without a validated mapping.

## **26.2 Delta comparison**

Display:

- Predicted performance change.
- Measured performance change.
- Absolute delta error.
- Relative delta error where meaningful.
- Agreement in direction.
- Whether measurement falls inside the forecast interval.
- Relevant experimental variability.
- Prediction limitations.

## **26.3 Actual existing laboratory evidence**

We already have a useful example of what a concrete performance outcome looks like.

## **Bandwidth restriction experiment**

Recorded R1→R2 UDP experiment · Configured 8 Mb/s offer

Baseline

5.331 Mb/s

2 Mb/s rate cap

1.423 Mb/s

Restored

5.331 Mb/s

Sent datagrams

# **2,000**

Received under cap

# **534**

Queue drops

# **1,466**

Actual recorded measurements. Goodput uses the receiver observation window, which differs from the configured sender transmission window.

The application should make it immediately apparent that:

- The bandwidth cap restricted available transmission capacity.
- The offered workload remained unchanged.
- Queue drops increased.
- Receiver goodput decreased.
- Removing the cap restored the measured baseline level.

For this trial, we have the measured outcome. A validated forecast of that outcome still needs to be established.

## **26.4 Restoration analysis**

After experiments, show:

- Original configuration restored.
- Interface state restored.
- Routing state restored.
- Neighbor state restored.
- Reachability restored.
- Queue configuration restored where applicable.
- Temporary traffic generators stopped.
- Temporary resources cleaned up.
- Remaining errors or pending recovery.

Performance restoration should be evaluated with appropriate variability allowances rather than requiring naturally fluctuating measurements to be numerically identical.

# **27. Scenario history, network versions and reports**

Every analysis and experiment should be reproducible.

## **27.1 Network revision history**

Store:

- Configuration version.
- Modification timestamp.
- Changed components.
- Previous and new values.
- Change description.
- Associated scenarios.
- Predictions.
- Experiments.
- Relevant model versions.
- Restoration outcomes.

The user should be able to visually compare any two compatible saved revisions.

## **27.2 Experiment history**

Provide filters by:

- Network.
- Configuration revision.
- Experiment type.
- Source/destination.
- Traffic profile.
- Date.
- Execution outcome.
- Restoration outcome.
- Prediction eligibility.
- Model architecture.
- Measured impact.

## **27.3 Exportable reports**

Support:

| Export                    | Content                                             |
| ------------------------- | --------------------------------------------------- |
| Network JSON              | Portable canonical network representation           |
| CSV                       | Supported tables and measurements                   |
| Containerlab YAML         | Compatible deployment configuration                 |
| FRR bundle                | Supported per-device configuration                  |
| Topology image            | Visual network representation                       |
| Scenario comparison       | Baseline, proposed state and calculated differences |
| Prediction report         | Model outputs, uncertainty and provenance           |
| Experiment report         | Measured results and restoration evidence           |
| Research report           | Comparative algorithms and evaluation metrics       |
| Presentation-ready report | Visual summary of network changes and consequences  |

PDF reporting can be provided as an integrated export feature once implemented. It should contain actual results, not screenshots with fabricated values.

## **27.4 Reproducibility bundle**

Advanced exports should allow someone to reconstruct:

- Network input.
- Configuration version.
- Proposed change.
- Traffic profile.
- Model version.
- Prediction output.
- Experimental procedure.
- Measurement evidence.
- Evaluation limitations.

# **28. Learning center and terminology guide**

This is another requirement you explicitly emphasized.

A beginner should not have to leave ImpactTwin and search the internet for every technical term.

The application should provide a searchable learning center and contextual definitions throughout the interface.

## **28.1 Network fundamentals**

| Term         | Beginner-friendly meaning                               |
| ------------ | ------------------------------------------------------- |
| Network      | Connected devices that exchange information             |
| Topology     | How network devices are arranged and connected          |
| Router       | A device that forwards packets between networks         |
| Switch       | A device that connects devices within a network segment |
| Interface    | A device's connection point to another network          |
| Link         | A connection between network components                 |
| IP address   | An address used to identify a network interface         |
| Subnet       | A defined range of IP addresses                         |
| Packet       | A unit of network data                                  |
| Traffic flow | A stream of related packets between endpoints           |
| Source       | Where the traffic originates                            |
| Destination  | Where the traffic is intended to arrive                 |

## **28.2 Routing terminology**

| Term          | Meaning                                                                   |
| ------------- | ------------------------------------------------------------------------- |
| Routing       | Choosing how packets travel through networks                              |
| Routing table | Information used to decide where packets go next                          |
| Next hop      | The next forwarding device along a route                                  |
| Hop           | One forwarding step along a path                                          |
| OSPF          | A routing protocol that computes routes using link-state information      |
| OSPF cost     | A numerical routing preference                                            |
| Shortest path | A route with minimum total cost under the routing model                   |
| ECMP          | Multiple routes with equal routing cost                                   |
| Convergence   | Routing reaching a consistent state after a change                        |
| Adjacency     | A relationship used by routing neighbors to exchange relevant information |
| Reachability  | Whether a destination can be reached                                      |
| Partition     | A disconnected part of the network                                        |
| Redundancy    | Availability of alternative connections or paths                          |

## **28.3 Performance terminology**

| Term               | Meaning                                                               |
| ------------------ | --------------------------------------------------------------------- |
| Bandwidth          | A link's data-carrying capacity                                       |
| Offered traffic    | Data the sender attempts to inject                                    |
| Throughput         | Data successfully delivered per unit time under a defined measurement |
| Goodput            | Useful application payload delivered per unit time                    |
| Latency            | Time taken for data to travel                                         |
| RTT                | Round-trip request-and-response time                                  |
| Delay variance     | Statistical variation in packet delays                                |
| Jitter             | A defined measure of delay variation                                  |
| Packet loss        | Packets that do not successfully reach the relevant destination       |
| Utilization        | How much of a defined capacity is being used                          |
| Offered-load ratio | Configured traffic demand divided by capacity                         |
| Queue              | Packets waiting to be transmitted                                     |
| Queue occupancy    | How much data is waiting                                              |
| Congestion         | Resource pressure that can cause queue buildup, delay or loss         |
| Bottleneck         | A resource limiting a flow's performance                              |

## **28.4 AI and research terminology**

| Term                | Meaning                                                              |
| ------------------- | -------------------------------------------------------------------- |
| Digital twin        | A computational representation linked to a system and its behavior   |
| GNN                 | A neural network designed to learn from graph-structured information |
| Feature             | Input information provided to a model                                |
| Label               | The target value a model learns to predict                           |
| Training            | Learning model parameters from data                                  |
| Validation          | Evaluating and selecting models during development                   |
| Test set            | Independent data used for final evaluation                           |
| Inference           | Using a trained model to produce a prediction                        |
| Checkpoint          | Saved model and/or training state                                    |
| MAE                 | Average absolute prediction error                                    |
| RMSE                | Root mean squared prediction error                                   |
| Overfitting         | Learning patterns that do not generalize well                        |
| Generalization      | Performance on new inputs                                            |
| Domain shift        | Differences between training and application conditions              |
| Calibration         | Aligning predictions or uncertainty with observed evidence           |
| Prediction interval | A range intended to capture outcomes at a stated coverage level      |
| Abstention          | Declining to issue an unsupported prediction                         |

## **28.5 Experiment terminology**

| Term                 | Meaning                                              |
| -------------------- | ---------------------------------------------------- |
| Baseline             | The original state used for comparison               |
| Intervention         | The deliberate network change being tested           |
| Sham control         | A comparable experiment without the intended change  |
| Restoration          | Returning the network to its original configuration  |
| Repetition           | Another execution of the same experimental condition |
| Controlled variable  | A factor intentionally kept consistent               |
| Independent variable | The factor being changed                             |
| Dependent variable   | The outcome being measured                           |
| Provenance           | Information about where a result came from           |

## **28.6 Interactive learning examples**

Definitions should be paired with visual demonstrations wherever helpful.

### **Bandwidth and congestion**

### **Why does congestion occur?**

Incoming traffic

**8 Mb/s**

Link capacity

**4 Mb/s**

# **200% offered load**

Incoming demand exceeds the link capacity. Excess traffic may accumulate in the queue, and packets may eventually be dropped.Conceptual illustration. Packet icons are not an actual queue occupancy forecast.

Additional learning demonstrations should explain:

- Why routing cost changes alter routes.
- Why equal-cost paths provide multiple forwarding choices.
- How network partitions happen.
- Why latency and bandwidth are different.
- Why packet loss occurs.
- Why throughput and goodput differ.
- How GNN message passing works.
- Why training data matters.
- Why predictions have uncertainty.
- Why sham controls are necessary.
- Why restoring connectivity does not guarantee identical measured performance.

## **28.7 Contextual definitions**

Throughout the product:

- Hover over technical terms for short definitions.
- Click to open a detailed explanation.
- Include visual examples.
- Link to relevant network components.
- Show the term's actual value in the selected network when possible.
- Keep glossary terminology consistent across all screens.

The learning center should help users operate the product, not become an unrelated networking textbook.

# **29. Guided demonstrations**

We should prepare a series of meaningful, reproducible demonstrations for examiners and first-time users.

| Demo                            | Network                                   | Learning objective                                  |
| ------------------------------- | ----------------------------------------- | --------------------------------------------------- |
| 1. Understand a network         | Small verified network                    | Devices, interfaces, routes and reachability        |
| 2. Change routing cost          | Redundant network                         | Understand how forwarding choices change            |
| 3. Fail a redundant connection  | Ring or redundant network                 | Understand rerouting                                |
| 4. Remove a critical connection | Hierarchical or bridge-containing network | Understand partitioning                             |
| 5. Increase traffic             | Compatible workload network               | Understand resource demand                          |
| 6. Reduce bandwidth             | Compatible workload network               | Understand bottlenecks and loss                     |
| 7. Combine changes              | Compatible workload network               | Understand interaction between capacity and traffic |
| 8. Predict performance          | Actual supported GNNet scenario           | Demonstrate genuine GNN inference                   |
| 9. Compare all four models      | Same GNNet scenario                       | Demonstrate comparative research                    |
| 10. Validate prediction         | Compatible FRR laboratory                 | Compare forecast and measurement                    |
| 11. Import custom network       | User-provided structured file             | Demonstrate flexibility                             |
| 12. Create and deploy network   | Supported generated topology              | Demonstrate digital twin generalization             |

## **29.1 Primary final-year project demonstration**

The main presentation should use a meaningful actual GNNet scenario rather than relying exclusively on the five-router example.

The intended sequence:

1. Open the network library.
2. Select a real dataset-backed network.
3. Show actual network topology and configuration.
4. Explain the traffic matrix.
5. Inspect routes, capacities and existing performance.
6. Propose a meaningful network change.
7. Display actual baseline and proposed model forecasts.
8. Highlight affected devices, routes, links and flows.
9. Explain the performance consequences visually.
10. Compare alternative configurations.
11. Compare the four original algorithms.
12. Display relevant model validation evidence.
13. Validate a compatible change through the executable digital twin.
14. Compare measured and predicted outcomes.
15. Verify restoration.
16. Export the result.

If a larger dataset network cannot be faithfully deployed on the laptop, use a clearly identified compatible lab scenario for live validation rather than pretending the two networks are equivalent.

# **30. Visual design system and usability**

The frontend should be professional, distinctive and understandable.

## **30.1 Design philosophy**

- Graph-first, not dashboard-first.
- Data-first, not decoration-first.
- Task-oriented, not implementation-oriented.
- Visual explanations, not walls of text.
- Progressive disclosure.
- Consistent terminology.
- Interactive evidence.
- Accessible controls.
- Clear distinctions between actual, predicted and hypothetical states.

## **30.2 Design requirements**

| Component       | Design expectation                                            |
| --------------- | ------------------------------------------------------------- |
| Topology canvas | Large, readable and interactive                               |
| Router icons    | Distinct network device representations                       |
| Connections     | Directional, labeled and visually meaningful                  |
| Typography      | Clear hierarchy and readable values                           |
| Tables          | Sortable, filterable and aligned                              |
| Charts          | Correct units, tooltips and meaningful axes                   |
| Inspectors      | Context-sensitive details                                     |
| Changes         | Visible diff and highlighted components                       |
| Errors          | Specific and actionable                                       |
| Empty states    | Explain why information is missing                            |
| Loading         | Show meaningful operation status                              |
| Risk            | Clear interpretation and evidence                             |
| Uncertainty     | Visually distinguish from certainty                           |
| Navigation      | Retain network context                                        |
| Accessibility   | Keyboard controls, readable contrast and non-color indicators |

## **30.3 Information presentation**

For primary result views, use:

- Short explanations.
- Bullets.
- Comparison tables.
- Metric cards where appropriate.
- Topology overlays.
- Heatmaps.
- Interactive diagrams.
- Timelines.
- Charts.
- Expandable technical details.

Avoid long AI-generated paragraphs explaining information that could be shown more clearly in a graph or table.

## **30.4 Design tools**

Use the previously discussed skills wherever available and suitable:

- Taste Skill.
- Web Design Guidelines.
- Awesome Design.
- Image to Code.
- Playwright CLI.

Their availability in the local development environment must be verified.

Use professional design references and actual rendered screenshots to refine the experience. Do not merely add new gradients, cards or visual effects to the existing forms.

## **30.5 Beginner usability acceptance**

A first-time user must be able to:

- Understand what ImpactTwin does.
- Select an example network.
- Identify routers and connections.
- Inspect a traffic flow.
- Understand a routing path.
- Propose a change.
- Read its predicted consequences.
- Understand risks and uncertainty.
- Compare alternatives.
- Distinguish forecasts from measurements.
- Understand what restoration means.

This should be tested with actual users who have not worked on the implementation, not inferred solely from successful Playwright tests.

# **31. Backend architecture**

The backend should be modular so that network management, prediction, experimentation and research do not become tightly coupled.

Target application architecture. Some integration layers are still under development.

## **31.1 Backend services**

| Service                 | Responsibility                                         |
| ----------------------- | ------------------------------------------------------ |
| Project service         | Create, save and manage network projects               |
| Revision service        | Immutable configuration versions                       |
| Import service          | Convert external network formats                       |
| Dataset browser         | Retrieve permitted GNNet scenarios                     |
| Topology service        | Canonical graph and component mapping                  |
| Configuration validator | Validate addresses, properties and supported semantics |
| Route engine            | Exact supported routing and reachability               |
| Traffic engine          | Demand and route-resource analysis                     |
| Prediction dispatcher   | Qualified inference for supported targets              |
| Model registry          | Architecture, checkpoint and target metadata           |
| Uncertainty service     | Calibration and domain eligibility                     |
| Impact service          | Baseline/proposal comparisons                          |
| Risk engine             | SLA and supported operational risk assessment          |
| Recommendation service  | Evaluate compatible alternatives                       |
| Lab generator           | Produce safe deployment bundles                        |
| Lab adapter             | Communicate with the native Debian Docker runtime      |
| Experiment service      | Execute validated structured plans                     |
| Measurement collector   | Obtain actual network observations                     |
| Recovery service        | Restore and verify laboratory state                    |
| History service         | Record configurations and experiments                  |
| Research service        | Training and evaluation information                    |
| Reporting service       | Export results and provenance                          |
| Learning service        | Contextual definitions and guided examples             |

## **31.2 Persistent data model**

The database should retain relationships between these entities:

| Entity             | Relationship                                            |
| ------------------ | ------------------------------------------------------- |
| Project            | Contains multiple network revisions                     |
| Revision           | Defines a specific canonical network                    |
| Scenario           | References a baseline and proposed configuration        |
| Device             | Belongs to a specific network configuration             |
| Interface          | Belongs to a device                                     |
| Link               | Connects endpoint interfaces                            |
| Flow               | References source, destination and workload             |
| SLA policy         | References relevant network flows or services           |
| Model artifact     | Identifies a trained model and supported targets        |
| Prediction         | References model, scenario and exact input revision     |
| Deployment         | References an immutable network revision                |
| Experiment         | References a deployment, proposal and measurements      |
| Measurement        | References component, flow, phase and observation scope |
| Restoration record | References an experiment and verified recovery state    |
| Report             | References the evidence used in its generation          |

Large raw datasets and checkpoints should remain outside the database and Git repository, referenced using validated manifests and artifact identities.

## **31.3 API capability groups**

| API group     | Required operations                                |
| ------------- | -------------------------------------------------- |
| Projects      | Create, read, update, archive, duplicate           |
| Revisions     | Save, inspect, compare, restore                    |
| Import/export | Parse, validate, convert and download              |
| Examples      | List and load dataset-backed scenarios             |
| Topology      | Device, interface and connection inspection        |
| Analysis      | Routes, reachability, structural and load analysis |
| Prediction    | Baseline/proposal inference and model selection    |
| Alternatives  | Evaluate and compare configurations                |
| Models        | Model registry, evaluation and eligibility         |
| Lab           | Deployment plans, status and observed state        |
| Experiments   | Preflight, authorize, execute, cancel and recover  |
| Telemetry     | Scoped observations and time-series evidence       |
| Reports       | Generate and export reproducible results           |

These are logical API requirements, not a claim that all endpoint paths already exist.

# **32. Data provenance: The most important application-wide rule**

Every displayed result must identify what kind of information it represents.

**Configured**Values supplied by the user, dataset or network configuration.

**Calculated**Exact results derived from supported deterministic algorithms.

**Predicted**Outputs from a qualified model before observing the outcome.

**Measured**Actual observations from a defined laboratory or simulator measurement.

**Historical**Previously recorded observations, not current live readings.

**Illustrative**Educational examples that are not actual operational evidence.

**Unavailable**Information that is missing, unsupported or insufficiently validated.

This distinction must be consistent across topology labels, charts, tables, tooltips, reports and exported evidence.

## **Examples of things we must never do**

| Incorrect presentation                                  | Correct presentation                                   |
| ------------------------------------------------------- | ------------------------------------------------------ |
| Show historical queue drops as live congestion          | Label the original experiment and observation interval |
| Show configured traffic as measured throughput          | Display offered demand separately                      |
| Interpret routing cost as latency                       | Explain that cost is routing preference                |
| Display unknown utilization as 0%                       | Mark unavailable                                       |
| Treat GNNet delay as lab RTT                            | Retain separate measurement definitions                |
| Display a five-router GNN forecast without validation   | Abstain or use a qualified lab-specific model          |
| Show model confidence as an invented percentage         | Use calibrated uncertainty and eligibility             |
| Claim that lower observed RTT proves causal improvement | Compare repeated interventions with sham variability   |
| Treat a visually connected network as operational       | Verify actual runtime connectivity                     |

This is how we prevent the finished product from becoming another polished presentation of misleading numbers.

# **33. Security, performance and operational reliability**

## **33.1 Security requirements**

- Keep privileged laboratory operations local.
- Do not expose an unauthenticated Docker socket.
- Validate all uploaded files.
- Prevent arbitrary command execution.
- Prevent path traversal during imports and exports.
- Restrict laboratory actions to owned resources.
- Require explicit authorization for live mutations.
- Isolate experiment execution from unrelated workloads.
- Preserve recovery journals.
- Protect configuration files and credentials.
- Avoid storing uploaded secrets unnecessarily.
- Prevent accidental modification of unrelated projects.
- Avoid destructive operations on raw research data.

For a local academic demonstration, full enterprise authentication and role-based access management are not essential unless we decide to deploy the platform for multiple remote users. Such deployment would require a separate security design.

## **33.2 Performance requirements**

The platform should remain usable while analyzing realistically sized networks.

We need to measure and optimize:

- Graph rendering time.
- Pan and zoom responsiveness.
- Device selection responsiveness.
- Layout computation.
- Routing analysis time.
- GNN inference time.
- Multiple-model comparison time.
- Dataset scenario loading.
- Memory consumption.
- Monitoring overhead.
- Database query latency.

Use:

- Compact graph representations.
- Appropriate caching.
- Level-of-detail rendering.
- Lazy loading.
- Efficient graph operations.
- Batched inference.
- Bounded monitoring.
- Asynchronous backend jobs for genuinely long local operations.

## **33.3 Laptop resource management**

Our development environment includes an Intel i7-1355U processor, approximately 16 GB RAM, CPU-based PyTorch and native Docker inside Debian WSL2.

Therefore:

- Training should be restartable.
- Raw GNNet archives should remain compressed.
- Avoid full path-level JSONL conversion.
- Avoid unnecessarily duplicating datasets.
- Avoid concurrent heavy training and measurement workloads.
- Benchmark larger laboratory topologies before deployment.
- Preserve the ability to pause and resume.
- Use free resources where genuinely beneficial.
- Do not require paid compute.

The application's actual performance limits must be established by measurement rather than arbitrary claims.

# **34. Verification and testing**

The final application must be verified at several levels.

## **34.1 Backend testing**

Test:

- Network imports.
- Schema validation.
- Duplicate identities.
- Missing information.
- Invalid values.
- Address allocation.
- Topology revisions.
- Routing calculations.
- ECMP.
- Reachability.
- Partitions.
- Traffic allocation assumptions.
- Capacity calculations.
- Affected-component identification.
- Prediction input generation.
- Model inference.
- Prediction eligibility.
- Delta calculations.
- Uncertainty.
- SLA thresholds.
- Alternative comparisons.
- Deployment bundle generation.
- Experiment authorization.
- Restoration.
- Failure recovery.
- Evidence persistence.

## **34.2 Numerical model testing**

Verify:

- Correct feature dimensions.
- Target alignment.
- Training-only normalization.
- No target leakage.
- Correct masked losses.
- Finite model outputs.
- Valid probability ranges.
- Nonnegative quantities where required.
- Checkpoint compatibility.
- Interrupted/resumed training equivalence.
- Reproducible evaluation.
- Consistent baseline and proposed-state feature contracts.

## **34.3 Laboratory testing**

Verify:

- Container startup.
- Device configuration.
- Interface state.
- Neighbor identities.
- Routing convergence.
- Calculated-versus-installed route agreement.
- Traffic-generator execution.
- Receiver measurement integrity.
- Queue-counter consistency.
- Change application.
- Ordinary restoration.
- Cancellation.
- Forced failure recovery.
- Interrupted experiment recovery.
- Scoped cleanup.
- Isolation between networks.

## **34.4 Playwright testing**

Browser testing must cover complete workflows.

| Workflow               | Acceptance                                            |
| ---------------------- | ----------------------------------------------------- |
| First-time onboarding  | User can select a network without assistance          |
| Dataset example        | Actual topology and scenario configuration load       |
| Import network         | Valid file becomes a persistent project               |
| Invalid import         | Useful validation feedback appears                    |
| Network creation       | User creates and saves a valid topology               |
| Graph interaction      | Zoom, drag, inspect and route tracing work            |
| Traffic editing        | Changed demand updates the correct configuration      |
| Change proposal        | Baseline remains untouched                            |
| Prediction             | Actual qualified backend forecasts are displayed      |
| Model comparison       | All available qualified architectures can be compared |
| Risk analysis          | User understands affected flows and thresholds        |
| Alternative comparison | Configurations are evaluated consistently             |
| Lab deployment         | Authorized compatible topology deploys correctly      |
| Experiment             | Progress and measurements are displayed accurately    |
| Restoration            | Verified recovery is shown                            |
| Reporting              | Export contains actual configuration and evidence     |
| Accessibility          | Keyboard interaction and labels work                  |
| Responsive layout      | Graph and inspectors remain usable                    |
| Error handling         | Failures are clearly explained                        |

## **34.5 Human usability testing**

This is especially important given our previous frontend dissatisfaction.

We should give the application to someone unfamiliar with its implementation and ask them to complete tasks without developer assistance.

Evaluate whether they can:

- Explain what the network graph represents.
- Identify the selected traffic flow.
- Understand which connection changed.
- Interpret baseline and predicted values.
- Identify the reason for a risk warning.
- Understand whether a result is calculated, predicted or measured.
- Decide between alternative configurations.
- Explain what happened during an experiment.

If they cannot, successful automated tests do not excuse the usability failure.

# **35. Current implementation versus final target**

I checked the latest accessible committed project status, Network Studio roadmap and requirements traceability information. The branch was at `65e2148` at that inspection.

[Current project status](https://github.com/deepthikadaveru/ImpactTwin/blob/65e2148/PROJECT_STATUS.md?utm_source=chatgpt.com) · [Network Studio architecture and acceptance matrix](https://github.com/deepthikadaveru/ImpactTwin/blob/65e2148/docs/NETWORK_STUDIO_ROADMAP.md?utm_source=chatgpt.com) · [Requirements traceability](https://github.com/deepthikadaveru/ImpactTwin/blob/65e2148/docs/REQUIREMENTS_TRACEABILITY.md?utm_source=chatgpt.com)

The following is our actual position, rather than the optimistic interpretation of how many features we have listed.

| Capability                                   | Current status                     |
| -------------------------------------------- | ---------------------------------- |
| GNNet acquisition                            | Available                          |
| Dataset census and target audit              | Verified                           |
| Compact preprocessing                        | Implemented                        |
| Four original GNN implementations            | Implemented                        |
| Preliminary architecture comparison          | Completed                          |
| Extended GraphSAGE and ChebNet training      | Partial                            |
| Final matched four-model comparison          | Pending                            |
| Final independent evaluation                 | Pending                            |
| Qualified GNNet product inference            | Incomplete                         |
| Validated lab performance prediction         | Pending                            |
| Multiple topology projects                   | Implemented                        |
| JSON and GraphML import                      | Implemented                        |
| Additional import converters                 | Incomplete                         |
| Network templates                            | Implemented                        |
| Actual GNNet example library                 | Pending                            |
| Interactive graph                            | Basic functionality available      |
| Information-rich network analysis            | Incomplete                         |
| Exact routing analysis                       | Verified within supported scope    |
| Configuration-derived offered load           | Implemented                        |
| What-if configuration analysis               | Partially implemented              |
| Debian native Docker                         | Verified                           |
| Five-router FRR laboratory                   | Verified                           |
| Custom topology deployment                   | Verified on one generated topology |
| Automated cost and failure interventions     | Verified within tested scope       |
| Bandwidth and traffic interventions          | Verified within tested scope       |
| Automated restoration                        | Verified for tested actions        |
| Project-scoped generalized experiment runner | Incomplete                         |
| Matched UDP calibration campaign             | Launched; outcome unverified here  |
| Browser-authorized live experiments          | Pending                            |
| Live telemetry overlays                      | Incomplete                         |
| Prediction uncertainty                       | Exploratory simulator evidence     |
| SLA and alternative intelligence             | Incomplete                         |
| Model intelligence workspace                 | Partial research evidence display  |
| Learning center                              | Pending                            |
| Comprehensive reporting                      | Partial exports available          |
| First-time-user experience                   | Needs substantial improvement      |

I have not independently executed the latest local application, inspected current training processes or verified the completed calibration journal.

# **36. Final application acceptance checklist**

The project should not be declared complete merely because the frontend builds, the backend tests pass or the GNN produces a number.

## **Final acceptance tracker**

## **0/30**

### **Network onboarding**

User can import a supported network.

User can select an actual GNNet example.

User can build and save a custom network.

The importer identifies missing and unsupported configuration.

### **Network understanding**

The topology displays meaningful device and connection information.

Users can inspect routes, interfaces and traffic flows.

Users can identify existing bottlenecks and structural vulnerabilities.

Technical terminology is understandable through contextual explanations.

### **Change planning**

Users can stage one or multiple proposed changes.

Baseline and proposed configurations remain independent.

The system calculates changed paths and affected components.

Users can save and compare alternative scenarios.

### **Prediction intelligence**

Qualified models predict baseline and proposed performance.

Delay, variance and loss receive appropriate validated modeling.

Other required performance outputs have compatible evidence.

Uncertainty and unsupported conditions are handled correctly.

The four original GNN algorithms receive fair comparative evaluation.

Final model selection is supported by independent evidence.

### **Digital twin laboratory**

Compatible selected networks can be deployed safely.

Actual FRR state is linked to the correct network revision.

Users can authorize supported experiments through the application.

Actual measurements are collected with provenance.

Original network configuration is restored and verified.

Prediction and measurement comparisons use compatible definitions.

### **Product experience**

A first-time user can complete the main workflow independently.

An advanced user can inspect detailed configuration and model evidence.

Graph, tables, charts and explanations remain synchronized.

Reports reproduce the original analysis and experiment.

The application handles errors and recovery clearly.

Complete workflows are verified through automated and human testing.

&#x20;Copy acceptance checklistManual acceptance tracker, initially unchecked. An item should only be marked complete after reviewing actual verification evidence.

# **37. Development priority and execution order**

Now that our product structure is clear, we should not continue implementing frontend features in random order.

We also should not return to endlessly training models without knowing how those models will be used.

## **Phase 1: Prediction foundation**

**This is our immediate priority.**

| Work                                          | Required outcome                             |
| --------------------------------------------- | -------------------------------------------- |
| Review current data and checkpoints           | Establish actual training state              |
| Audit all four architectures                  | Identify representation limitations          |
| Define target contracts                       | Know exactly what every model predicts       |
| Diagnose wider-training deterioration         | Improve training strategy                    |
| Complete fair architecture training           | Comparable model evidence                    |
| Validate supported performance outputs        | Reliable numerical forecasts                 |
| Establish inference on actual GNNet scenarios | Concrete product predictions                 |
| Calibrate uncertainty                         | Defensible prediction reliability            |
| Investigate laboratory compatibility          | Prevent invalid simulator-to-lab comparisons |

## **Phase 2: Network inputs and demonstration library**

- Complete the canonical network representation.
- Implement actual GNNet scenario selection.
- Implement remaining priority import converters.
- Preserve routing and feature compatibility.
- Create meaningful guided examples.
- Bind prediction eligibility to selected networks.

## **Phase 3: Complete operational workflow**

- Understand network analysis.
- Information-rich graph overlays.
- Device and flow inspectors.
- Traffic configuration.
- What-if changes.
- Actual model forecasts.
- Affected-component explanations.
- SLA analysis.
- Alternative comparison.

## **Phase 4: Executable digital twin integration**

- Generalize the project-scoped lab runner.
- Bind deployed networks to immutable revisions.
- Implement supported browser-authorized execution.
- Collect live and historical measurements.
- Verify restoration.
- Compare predictions with compatible observations.

## **Phase 5: Product experience and education**

- Refine the unified workspace.
- Implement contextual learning.
- Improve beginner and advanced modes.
- Refine visual design.
- Integrate research and comparison views.
- Perform first-time-user testing.

## **Phase 6: Independent evaluation and final submission**

- Freeze model selection.
- Complete independent test evaluation.
- Document experimental limitations.
- Finalize four-algorithm comparative results.
- Verify complete workflows.
- Prepare project report.
- Prepare research paper.
- Prepare presentation.
- Prepare demonstration.
- Prepare viva explanations.

# **38. Mandatory requirements versus future extensions**

We have an ambitious platform specification. We should distinguish the central project objective from capabilities that could turn this into a multi-year commercial networking product.

| Mandatory final-year product scope             | Extensible or future scope                     |
| ---------------------------------------------- | ---------------------------------------------- |
| Actual GNNet demonstration networks            | Arbitrary proprietary network formats          |
| Supported custom network imports               | Complete vendor configuration compatibility    |
| Interactive topology and traffic visualization | Enterprise-scale production monitoring         |
| Exact supported routing analysis               | Every routing protocol                         |
| Qualified performance forecasts                | Universal prediction across arbitrary networks |
| Four-GNN comparative research                  | Unbounded architecture experimentation         |
| Before-and-after impact analysis               | Complex production service discovery           |
| Supported alternative evaluation               | Autonomous production optimization             |
| Compatible FRR lab validation                  | Arbitrary hardware emulation                   |
| Safe restoration                               | Multi-vendor production orchestration          |
| Beginner and advanced experience               | Full commercial multi-tenant administration    |
| Scientific evaluation and reproducibility      | Enterprise operational certification           |

We should build as much of the extended functionality as is genuinely feasible, but we must never sacrifice the central prediction objective to add unsupported device types or cosmetic features.

This distinction is my proposed implementation prioritization. It is not a decision to remove requirements from your original approved project proposal. We still need to reconcile that proposal if it contains additional mandatory commitments not present in the accessible repository documents.

# **39. The final product in one complete walkthrough**

This is what I ultimately want a user to experience.

**1. Choose**

The user opens an actual 30-node GNNet example or imports their own network.

**2. Explore**

The network appears with devices, interfaces, routing, traffic and meaningful performance overlays.

**3. Understand**

The system identifies current routes, shared resources, bottlenecks and vulnerable connections.

**4. Modify**

The user proposes a change directly through the graph.

**5. Predict**

Qualified models forecast before-and-after performance and deterministic analysis calculates routing consequences.

**6. Compare**

Affected components, metric changes, uncertainty and alternative configurations are displayed visually.

**7. Decide**

The user evaluates the change against their requirements and SLA thresholds.

**8. Validate**

A compatible isolated FRR laboratory executes the approved experiment.

**9. Observe**

The user sees actual routing changes, measurements and experimental progress.

**10. Restore**

The original configuration is recovered and independently verified.

**11. Evaluate**

Predictions are compared with compatible observations, and the four models can be compared.

**12. Report**

The user exports a reproducible visual report of the entire change-impact analysis.

A beginner understands what happened. An advanced user can inspect every meaningful technical detail. A researcher can reproduce the predictions and experiments.

That is the standard ImpactTwin should meet.

# **40. What this means for our training work right now**

Now we have a concrete product contract, and therefore we know what the prediction engine must provide.

| Question                                          | Finalized direction                                             |
| ------------------------------------------------- | --------------------------------------------------------------- |
| Which networks are we primarily predicting on?    | Actual GNNet configurations within validated model support      |
| Are we restricted to five routers?                | No                                                              |
| Which original algorithms must be compared?       | GraphSAGE, ChebNet, ResGatedGCN and GraphTransformer            |
| What are the primary learned targets?             | Mean delay, delay variance and packet loss                      |
| What additional targets are needed?               | Qualified utilization, queue behavior and delivered performance |
| Should GNNs calculate routing?                    | No, use exact supported routing algorithms                      |
| Do we need baseline and proposed predictions?     | Yes                                                             |
| Do we need prediction delta evaluation?           | Yes                                                             |
| Do we need comparative model results?             | Yes                                                             |
| Do we need uncertainty?                           | Yes                                                             |
| Do we need actual laboratory validation?          | Yes                                                             |
| Can simulator and lab metrics be mixed freely?    | No                                                              |
| Can a simpler baseline be selected for a target?  | Yes, if evidence supports it                                    |
| Can models be retrained later?                    | Yes, without rebuilding the application                         |
| Are the models sufficiently trained already?      | Not established                                                 |
| Should frontend development continue immediately? | Not our current priority                                        |

## **My next training objective**

Before changing anything else in the frontend, I want us to establish:

- A common, correct input contract for actual GNNet networks.
- A complete supported target inventory.
- A fair training protocol for the four original architectures.
- Reliable baseline and proposed-state inference.
- A justified model-selection strategy.
- Meaningful evaluation of prediction accuracy and predicted changes.
- A clear plan to resolve laboratory calibration separately.

We will preserve the existing training checkpoints, verified laboratory infrastructure and completed application functionality.

**This is the master specification we should retain from now on.** No more losing requirements between conversations, no more reducing the project to five routers, and no more treating frontend improvements as a substitute for prediction functionality.

I have not modified the repository or started any training in this response. This is our consolidated target specification, grounded in our discussions and the accessible project evidence. The additional proposed capabilities are explicitly distinguished from completed work.

Our next task is training. We now know what we are training for.
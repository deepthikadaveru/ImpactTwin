# ImpactTwin — Beginner-First Visual Storytelling, Advanced Analysis and Complete Product Implementation

## 1. Primary instruction

Read the following repository documents before implementation:

- `AGENTS.md`
- `PROJECT_CONTEXT.md`
- `PROJECT_STATUS.md`
- `ROADMAP.md`
- `DECISIONS.md`
- `docs/MASTER_PRODUCT_SPECIFICATION.md`
- `docs/PRODUCT_IMPLEMENTATION_TRACKER.md`

Inspect the existing frontend, backend, network library, GNNet workspace, prediction services, network analysis engine, laboratory evidence and research dashboard.

The master product specification remains the authoritative functional contract.

This instruction extends the user experience, visual design, educational intelligence and implementation requirements.

**Do not remove, reduce, replace or abandon any previously agreed feature to achieve the redesign.**

We are building a comprehensive network intelligence and change-impact prediction platform, not merely a network visualization dashboard, research demonstration or networking tutorial.

---

## 2. Why the current implementation is insufficient

The existing implementation has made functional progress:

- Actual GNNet network examples.
- Network selection.
- Interactive topology rendering.
- Explicit route tracing.
- Directional capacity analysis.
- Provisional four-model prediction integration.
- Recorded laboratory evidence.
- Training progress and research information.

However, the current user experience remains inadequate.

Problems:

- The application assumes the user already understands networking.
- Graphs display connected devices without adequately explaining what those devices do.
- Technical terminology appears without sufficient contextual explanation.
- Users must interpret numerical results themselves.
- The relationship between configuration changes and network-wide consequences is not sufficiently visualized.
- The interface is too dependent on ordinary cards, forms, dropdowns, expandable sections and tables.
- The main topology canvas is not consistently the central experience.
- Network Studio, Plan a Change, Lab Evidence and Research feel like disconnected technical pages.
- The five-router laboratory still dominates parts of the predictive workflow.
- The research dashboard resembles an audit document rather than an interactive analytical experience.
- There is insufficient distinction between beginner comprehension and advanced engineering analysis.

Do not solve these problems merely by changing colors, fonts, spacing or card styling.

Reconsider the information architecture, interaction model, visual storytelling and complete user journey.

---

## 3. Fundamental product philosophy

Design the application for three kinds of users.

### Guided mode

Assume the user:

- Has never studied computer networks.
- Does not know what a router is.
- Does not understand an IP address.
- Does not know how packets move.
- Cannot distinguish bandwidth, throughput, latency and packet loss.
- Does not understand routing algorithms.
- Has never heard of a Graph Neural Network.
- Does not know why network changes require prediction.

Such a user should be able to open ImpactTwin and independently understand the selected network, investigate its behavior, propose a change, understand the consequences and interpret the results.

Teach networking concepts through interaction, animation, comparison and experimentation.

Do not require the user to read a networking textbook before using ImpactTwin.

### Advanced mode

Provide complete technical analysis for:

- Network engineers.
- Computer science students.
- Project evaluators.
- System administrators.
- Technically experienced users.

Expose exact configuration, routing, traffic, performance, uncertainty, dependencies, alternative scenarios and laboratory controls.

Do not oversimplify technical information in this mode.

### Research mode

Provide rigorous access to:

- Dataset characteristics.
- Training methodology.
- Model architecture comparison.
- Learning curves.
- Model evaluation.
- Prediction eligibility.
- Uncertainty calibration.
- Experimental evidence.
- Computational efficiency.
- Scientific limitations.
- Reproducibility.

All three modes must operate over the same underlying network, project, revision, prediction and experiment state.

Switching modes must not reset the selected network, lose proposed changes or produce inconsistent results.

---

## 4. Mandatory presentation rules

The interface must communicate information visually.

Prefer:

- Interactive topology diagrams.
- Annotated network graphs.
- Animated packet journeys.
- Cause-and-effect diagrams.
- Before-and-after visualizations.
- Numerical comparison cards.
- Bar charts.
- Line charts.
- Scatter plots.
- Heatmaps.
- Traffic matrices.
- Reachability matrices.
- Distribution charts.
- Timelines.
- Progress indicators.
- Concise tables.
- Short bullet points.
- Contextual terminology explanations.

Avoid:

- Long explanatory paragraphs.
- Dense walls of text.
- Repetitive explanations.
- Excessively nested expandable sections.
- Empty decorative cards.
- Oversized headings consuming useful workspace.
- Generic dashboard layouts unrelated to networking.
- Tiny topology diagrams inside large empty containers.
- Unnecessary navigation between disconnected screens.
- Decorative animations without informational purpose.
- Hardcoded performance statistics.

Use short, accurate sentences only where necessary.

Every major numerical result should answer:

1. What does this measure?
2. What does its value mean?
3. Is the value configured, calculated, predicted or measured?
4. Why does it matter?
5. What other network components does it affect?
6. What can the user inspect next?

Do not display meaningless numerical metrics without interpretation.

Do not use childish visual styling. The explanation should be simple enough for a child to understand, while the application should look like a sophisticated engineering product.

---

## 5. Visual design and interaction quality

Use available design and frontend skills, including:

- Taste Skill.
- Web Design Guidelines.
- Awesome Design.
- Image to Code.
- React Best Practices.
- Full-Story Verification.
- Playwright CLI.

Inspect which skills are actually available. Do not falsely claim that unavailable skills were used.

Use suitable alternatives when required.

Study useful interaction patterns from professional network visualization, network simulation and observability tools.

Consider products such as:

- Cisco Packet Tracer.
- GNS3.
- Grafana.
- Forward Networks.
- Wireshark.
- Interactive scientific educational applications.

Do not simply copy their appearance.

Develop a consistent ImpactTwin visual language.

Requirements:

- Professional, clean and modern.
- Graph-first.
- Excellent typography.
- Meaningful icons.
- Consistent spacing.
- Readable information hierarchy.
- Clear active and selected states.
- Responsive layouts.
- Accessible contrast.
- Keyboard accessibility.
- Reduced-motion support.
- Meaningful transitions.
- Consistent legends and units.

Use semantic colors consistently for network state, traffic, warnings, changes and prediction evidence.

Do not use color as the sole means of communicating a condition.

The finished application must look deliberately designed, not like a collection of default HTML elements inside white containers.

---

## 6. Complete application journey

The main journey must be:

**Choose → Understand → Explore → Plan → Predict → Compare → Validate → Restore → Report**

A user should be able to follow this journey without knowing where different technical backend modules are implemented.

Main functional areas:

1. Home and network library.
2. Interactive network workspace.
3. Understand Network.
4. Plan Changes.
5. Predict and Explain Impact.
6. Compare Alternatives.
7. Digital Twin and Lab Validation.
8. Research and Model Intelligence.
9. History and Reports.
10. Learn and Glossary.

These need not become ten separate navigation tabs.

Maintain a coherent workspace with persistent network selection and contextual navigation.

Provide a clear indication of:

- Selected network.
- Active project.
- Baseline revision.
- Proposed revision.
- Current operating mode.
- Prediction readiness.
- Laboratory availability.
- Saved and unsaved changes.

---

## 7. Home and network selection redesign

The home screen should immediately communicate what ImpactTwin does.

Use a concise visual demonstration:

- Select a network.
- Change a connection.
- Observe affected routes.
- Predict the performance impact.
- Compare with actual experimental evidence where supported.

Provide four primary entry points:

### Guided exploration

For users learning networking for the first time.

Offer a sequence of interactive scenarios with increasing difficulty.

### Explore real network examples

Use actual GNNet configurations as the principal performance prediction demonstrations.

### Import your network

Provide file selection, templates, supported formats, preview and guided validation.

### Build your own network

Provide a visual topology editor and automatic configuration assistance.

Also retain:

- Recent projects.
- Saved networks.
- Previous experiments.
- Project management.
- Archived projects.
- Model readiness.
- Laboratory status.

### Network library

Expand the current GNNet example library.

Use actual network configurations across available training-domain sizes.

Include examples representing:

- Normal traffic.
- Concentrated traffic.
- High offered load.
- Shared bottlenecks.
- Different routing configurations.
- Different network sizes.
- Different workload characteristics.

Include larger designated development examples only under the correct model eligibility and dataset-isolation rules.

Every example card should contain:

- Actual topology preview.
- Human-readable scenario title.
- Node count.
- Connection count.
- Active flows.
- Configured-load summary.
- Learning objective.
- Difficulty level.
- Prediction eligibility.
- Source and provenance.

Provide filters for available network characteristics.

Allow a user to choose an example based on what they want to learn, not merely based on the number of routers.

The five-router FRR laboratory must remain available for learning, routing experiments and recorded measurements.

It must not become the default GNN performance prediction example.

---

## 8. The central interactive network workspace

Make the network graph the primary interaction surface.

Recommended structure:

- Top: project identity, mode selection, workflow navigation and actions.
- Left: devices, connections, flows, layers and learning steps.
- Center: large interactive topology canvas.
- Right: contextual component inspector and visual explanations.
- Bottom: collapsible charts, tables, traffic matrix, timelines and evidence.

Provide collapsible panels and fullscreen topology inspection.

Reuse React Flow where appropriate.

### Device visualization

Network devices must be visually recognizable.

Use meaningful representations for:

- Routers.
- Hosts.
- Servers.
- Switches.
- Firewalls.
- Access points.
- External networks.
- Traffic generators.

Clearly distinguish supported behavior from visual-only device types.

Selecting a router should reveal:

- Its role.
- Connected devices.
- Interfaces.
- Addresses where configured.
- Routing information.
- Traffic entering and leaving.
- Transit flows.
- Dependency relationships.
- Current status.
- Performance evidence.
- Impact from proposed changes.

### Connection visualization

Show:

- Direction.
- Capacity.
- Configured traffic.
- Routing cost where applicable.
- Interface endpoints.
- Operational state.
- Offered-load ratio.
- Relevant performance metrics.

Use edge thickness, arrows, line styles, labels and colors meaningfully.

Provide separate overlays instead of placing every metric on the graph simultaneously.

### Graph interaction

Support:

- Pan.
- Zoom.
- Fit view.
- Fullscreen.
- Minimap.
- Automatic layout.
- Manual positioning where supported.
- Device search.
- Connection search.
- Flow search.
- Route tracing.
- Context menus.
- Neighbor highlighting.
- Component selection.
- Multi-selection.
- Grouping.
- Filtering.
- Affected-component navigation.

Preserve selected components and relevant layout when switching analysis overlays.

Synchronize graph selections with tables, charts and inspectors.

Large GNNet networks must remain understandable instead of becoming unreadable tangles of labels and connections.

---

## 9. Understand Network: the interactive teaching experience

This is a central product requirement, not a supplementary documentation page.

When a beginner selects a network, guide them through understanding it.

### Chapter 1 — What is a network?

Visually introduce:

- Devices.
- Connections.
- Communication.
- Source and destination.
- Data packets.

Highlight actual devices and connections in the selected graph.

Explain how individual devices work together.

### Chapter 2 — Meet the routers

Highlight a router.

Show:

- Packets entering.
- The router making a forwarding decision.
- Packets leaving through an interface.
- Its connected neighbors.

Explain routers, interfaces, addresses and forwarding using concise annotations.

### Chapter 3 — Follow a packet

Allow source and destination selection directly on the topology.

Display the actual supported route.

Animate the journey through successive routers.

Show:

- Source.
- Destination.
- Ordered router sequence.
- Hop count.
- Traversed connections.
- Link capacities.
- Routing costs where applicable.
- Queues where configured.

Provide playback controls:

- Play.
- Pause.
- Next hop.
- Previous hop.
- Restart.
- Speed adjustment.

Highlight the current hop and explain its meaning.

Use actual configured routes.

Clearly label illustrative animations as simulated visualizations, not live captured packets.

### Chapter 4 — How are routes chosen?

Explain:

- Routing.
- Routing tables.
- Next hops.
- Shortest paths.
- Routing costs.
- Equal-cost routes.
- Explicit routes.
- Alternative routes.

Provide interactive examples using supported routing semantics.

Allow users to inspect two possible routes and understand why a route is selected.

Explain that OSPF cost is a routing preference metric, not physical distance or actual latency.

Do not imply that GNNet explicit routes were generated by OSPF.

### Chapter 5 — How much traffic can a connection carry?

Teach:

- Traffic demand.
- Bandwidth.
- Capacity.
- Offered-load ratio.
- Utilization.
- Throughput.
- Delivered goodput.

Use animated traffic moving through a visual connection.

Provide an interactive capacity and demand comparison.

Show the actual calculation:

Offered-load ratio = configured traffic demand / configured capacity.

For example, an explicitly educational scenario with:

- Capacity: 10 Mb/s.
- Offered demand: 6 Mb/s.
- Offered-load ratio: 60%.

Allow the user to increase demand or reduce capacity and observe the calculated ratio.

Do not represent the calculated demand-to-capacity ratio as measured utilization.

### Chapter 6 — Why do bottlenecks happen?

Visually identify:

- Shared connections.
- Competing flows.
- Limited capacity.
- Queue pressure.
- Potential overload.

Highlight multiple flows converging on the same constrained resource.

Use a visual queue illustration to explain how packets may accumulate.

Distinguish:

- Configured overload.
- Measured congestion.
- Predicted congestion.
- Illustrative queue behavior.

Do not invent a quantitative queue length or packet-loss rate from offered load alone.

### Chapter 7 — What happens when the network struggles?

Explain visually:

- Delay.
- Delay variance.
- Jitter under a defined metric.
- Packet loss.
- Queue occupancy.
- Delivered throughput.
- Reachability failures.

Use short interactive demonstrations.

For each metric, explain:

- What it represents.
- How it is measured or predicted.
- Why it matters.
- What a higher or lower value means.
- Which other metrics may be related.

Distinguish GNNet one-way delay from laboratory RTT.

Distinguish delay variance from jitter unless a validated relationship is defined.

### Chapter 8 — How resilient is this network?

Teach:

- Redundancy.
- Alternate paths.
- Bridges.
- Articulation points.
- Single points of failure.
- Network partitions.
- Reachability.

Allow users to select a connection and preview its removal.

Highlight the actual reachable and unreachable components.

Use different visual states to show retained, changed and lost connectivity.

Do not equate a single current next hop with absence of every possible backup path.

### Chapter 9 — Understand this particular network

After introducing the concepts, provide an actual network-specific summary.

Show:

- Inventory.
- Active flows.
- Routing characteristics.
- Reachability.
- Strongly connected components.
- Traffic distribution.
- Highest configured offered-load ratios.
- Shared bottlenecks.
- Structural vulnerabilities.
- Available performance information.
- Prediction eligibility.
- Laboratory compatibility.

Every significant observation should be clickable and traceable to its supporting graph components.

Users must be able to skip, revisit or freely explore learning chapters.

Do not force advanced users through educational steps.

---

## 10. Contextual terminology intelligence

A glossary page alone is insufficient.

Every important technical term throughout the application should have an accessible explanation.

Create a reusable terminology component.

For each term, provide:

- Simple definition.
- Technical definition.
- Small visual example where helpful.
- Why the term matters.
- Relevant unit.
- Related metrics.
- Where it appears in the current network.
- Common misconceptions.

Support contextual tooltips, expandable explanations and interactive demonstrations.

Example:

### Bandwidth

Simple meaning: How much data a connection can carry per unit time.

Technical view: Configured or effective transmission capacity under a defined contract.

Why it matters: Multiple traffic flows may compete for the same capacity.

Current network: Highlight the selected connection and show its configured capacity.

Related concepts: Offered load, utilization, goodput and congestion.

Build terminology coverage for networking, performance, digital twins, experimentation, machine learning and research evaluation.

Include at least the following:

Networking:

- Router.
- Host.
- Server.
- Switch.
- Interface.
- IP address.
- Subnet.
- Prefix.
- Connection.
- Directed link.
- Topology.
- Packet.
- Flow.
- Source.
- Destination.
- Hop.
- Route.
- Routing table.
- Next hop.
- OSPF.
- Routing cost.
- ECMP.
- Reachability.
- Redundancy.
- Bridge.
- Articulation point.
- Partition.

Performance:

- Bandwidth.
- Capacity.
- Traffic demand.
- Offered load.
- Utilization.
- Throughput.
- Goodput.
- Bottleneck.
- Queue.
- Buffer.
- Queue occupancy.
- Congestion.
- Latency.
- RTT.
- Delay variance.
- Jitter.
- Packet drop.
- Packet-loss fraction.
- SLA.

Research and AI:

- Digital twin.
- Simulation.
- Emulation.
- Prediction.
- Graph Neural Network.
- GraphSAGE.
- ChebNet.
- ResGatedGCN.
- GraphTransformer.
- Training.
- Epoch.
- Batch.
- Learning rate.
- Loss function.
- Training loss.
- Validation.
- Test set.
- Checkpoint.
- Overfitting.
- Generalization.
- MAE.
- RMSE.
- R².
- Uncertainty.
- Calibration.
- Prediction interval.
- Model eligibility.
- Abstention.

Experimentation:

- Baseline.
- Intervention.
- Sham control.
- Convergence.
- Measurement.
- Restoration.
- Experimental variability.
- Reproducibility.

These definitions must be technically accurate and consistent across the application.

---

## 11. Visual cause-and-effect engine

This is one of the most important additions.

The user must understand how changing one part of a network affects other parts.

Build a reusable visual explanation system driven by actual analysis results.

It should represent relationships between:

- Configuration changes.
- Route changes.
- Reachability.
- Shared traffic.
- Resource capacity.
- Offered load.
- Queue behavior.
- Predicted delay.
- Predicted packet loss.
- Delivered performance where supported.
- SLA requirements.
- Affected services where dependency mappings exist.

### Example A — Bandwidth reduction

Display an interactive sequence:

Capacity decreases → Offered-load ratio increases → Shared resource becomes more constrained → Queue pressure may increase → Supported performance forecasts change → Relevant SLA requirements may be affected.

Show actual before-and-after values at each supported step.

Clearly distinguish exact configuration calculations from conditional mechanisms and learned predictions.

### Example B — Routing-cost increase

Show:

Cost changes → Preferred route choices are recomputed → Some routes or next hops change → Traffic dependencies may change → Shared resource pressure is recalculated where traffic allocation is known → Supported performance impacts are evaluated.

Where ECMP traffic allocation is unknown, identify the uncertainty instead of inventing a uniform split.

### Example C — Link failure

Show:

Connection becomes unavailable → Supported routes are recalculated → Alternative routes may be used → Some destinations may become unreachable → Workload may concentrate elsewhere → Relevant performance effects are evaluated.

### Example D — Traffic increase

Show:

Offered traffic increases → Shared connections carry greater configured demand → Offered-load ratios change → Potential resource pressure changes → Compatible performance forecasts are recomputed.

### Interaction requirements

Each step in the visual explanation must be clickable.

Selecting a step should:

- Highlight affected graph components.
- Reveal supporting values.
- Explain the relationship.
- Identify the evidence source.
- Show the relevant advanced analysis when requested.

Do not build fixed story animations that are disconnected from the actual selected scenario.

The explanatory chain must be generated from the real proposal and supported results.

Do not claim that correlation or model attention establishes causality.

---

## 12. Plan a Change

Integrate planning directly into the selected network workspace.

Do not send users back to a hardcoded five-router network when they select Plan a Change.

Retain the selected GNNet or custom network context.

Users should be able to click a router, connection or flow and select supported changes.

Implement or preserve all change types from the master specification:

- Link failure and restoration.
- Router failure and recovery.
- Interface shutdown and recovery.
- Routing-cost modification.
- Capacity increase and reduction.
- Traffic increase and reduction.
- New traffic flow.
- Remove traffic flow.
- Add or remove connection.
- Add or remove device.
- Queue configuration changes.
- Supported delay or impairment changes.
- Supported routing-policy changes.
- Multiple combined changes.

Expose capability limitations explicitly.

For an explicit-route GNNet scenario, do not invent new routes when a proposed modification invalidates its original routes.

Provide a compatible routing policy or route-editing workflow when possible; otherwise abstain from unsupported results.

### Guided mode

Present changes as understandable actions:

- Make this connection slower.
- Increase the traffic.
- Disconnect this link.
- Add another route.
- Change the preferred path.

Map these actions to the actual technical configuration fields.

### Advanced mode

Expose precise values, direction, units, interfaces, routing semantics, workload parameters and validation.

### Change review

Always show:

- Selected component.
- Original value.
- Proposed value.
- Absolute difference.
- Relative difference where defined.
- Validity.
- Expected deterministic consequences.
- Model eligibility.
- Laboratory compatibility.

Support multiple staged changes, undo, redo, reset, save and named alternatives.

Never modify the saved baseline unintentionally.

---

## 13. Predict and explain network-wide impact

This must become the principal demonstration of ImpactTwin.

Do not restrict the final product to one selected-flow forecast.

Use complete-network inference where supported.

Calculate baseline and proposed outputs over all relevant supported flows, then allow users to inspect the network-wide aggregate and individual affected flows.

Retain the four mandatory architectures:

- GraphSAGE.
- ChebNet.
- ResGatedGCN.
- GraphTransformer.

Preserve analytical and statistical baselines.

### Prediction workflow

1. Validate baseline configuration.
2. Validate proposed configuration.
3. Establish deterministic routing results.
4. Determine affected resource dependencies.
5. Recalculate compatible model features.
6. Check model-domain eligibility.
7. Load immutable, identified model checkpoints.
8. Predict baseline performance.
9. Predict proposed performance.
10. Calculate supported differences.
11. Determine affected flows and components.
12. Evaluate compatible uncertainty.
13. Evaluate SLA conditions.
14. Generate evidence-based visual explanations.

### Output metrics

Preserve the full metric requirements of the master specification:

- Mean delay.
- Delay variance.
- Defined jitter where supported.
- Packet-loss fraction.
- Congestion indicators.
- Reachability.
- Route changes.
- Link utilization.
- Queue utilization.
- Queue occupancy.
- Delivered throughput or goodput under compatible definitions.
- Affected nodes, connections and traffic flows.
- Risk.
- Uncertainty.

Implement available metrics using genuine models or qualified analytical methods.

Keep unsupported metrics visible with concise reasons, but do not fabricate values or suggest they are already implemented.

### Impact overview

The user should immediately see:

- What changed.
- Where it changed.
- How many flows are affected.
- Which routes changed.
- Which destinations became unreachable.
- Which resources are more constrained.
- Which supported performance metrics improved or degraded.
- What remains uncertain.
- Whether the proposal should be revised or experimentally validated.

### Visual comparisons

Provide:

- Synchronized baseline and proposed graphs.
- Affected-component overlays.
- Before-and-after metric cards.
- Absolute and relative differences.
- Directional connection comparisons.
- Per-flow performance distributions.
- Top affected flows.
- Link load heatmaps.
- Impact dependency diagrams.
- Changes in reachability.
- SLA comparison.

Users should be able to move from a network-wide summary to an individual flow or component in one interaction.

Do not present provisional model results as qualified operational forecasts.

---

## 14. Advanced analysis workspace

Do not hide advanced information behind dozens of unrelated dropdowns.

Provide a coherent analytical workspace with well-organized tabs or panels.

### Topology analysis

Include:

- Device inventory.
- Connection inventory.
- Directed graph metrics.
- Connected components.
- Strongly connected components.
- Device degree.
- Degree distribution.
- Network diameter where defined.
- Average path length where appropriate.
- Structural vulnerabilities.
- Bridges.
- Articulation points.
- Redundancy.
- Partitions.

### Routing analysis

Include:

- Source-destination routes.
- Ordered router sequences.
- Next hops.
- Hop counts.
- Routing costs.
- ECMP choices.
- Explicit routes.
- Route dependencies.
- Reachability matrix.
- Installed versus calculated routes when available.
- Changed route inventory.

### Traffic analysis

Include:

- Traffic matrix.
- Source and destination demand totals.
- Active flows.
- Shared-link dependencies.
- Highest-demand flows.
- Directional offered-load ratios.
- Configured bottlenecks.
- Competing traffic.
- Unrouted flows.
- Unknown traffic allocation.

### Performance analysis

Include:

- Network-wide aggregates with documented aggregation.
- Individual flow metrics.
- Available connection-level metrics.
- Queue metrics where supported.
- Delay distribution.
- Packet-loss distribution.
- Tail values.
- Highest-impact flows.
- Baseline/proposed differences.
- Uncertainty.
- Out-of-domain indicators.

### Engineering interactions

Provide:

- Search.
- Filters.
- Sorting.
- Pagination or virtualization.
- Graph-linked row selection.
- Chart-linked component selection.
- Unit labels.
- Evidence source.
- Timestamps.
- Configuration identity.
- Export.

Advanced mode should be technically substantial, not merely beginner mode with more text.

---

## 15. Alternatives, SLA and decision intelligence

Implement complete alternative scenario comparison.

Users must be able to:

- Create multiple proposals.
- Name proposals.
- Duplicate proposals.
- Modify proposals.
- Save alternatives.
- Compare alternatives against the same baseline.
- Compare supported performance forecasts.
- Define SLA thresholds.
- Prioritize performance requirements.
- Identify trade-offs.
- Export decisions.

Visualize alternative configurations using:

- Comparative tables.
- Grouped bar charts.
- Performance distributions.
- Connectivity comparisons.
- Cost or capacity changes where meaningful.
- SLA status.
- Highlighted differences.
- Relevant uncertainty.

Provide recommendations only when justified by the available evidence.

Do not invent a universal health score, confidence percentage or risk classification.

Unknown results must remain unknown.

A provisional research estimate must not automatically become an operational recommendation.

---

## 16. Network imports, builder and configuration assistance

Retain all import and network-building requirements in the master specification.

Do not narrow the final import contract to JSON and GraphML.

Implement incrementally:

- ImpactTwin JSON.
- GraphML.
- GML.
- CSV network bundles.
- Excel.
- Containerlab YAML.
- Supported FRRouting configuration bundles.
- GNNet archive scenarios.
- Other supported formats according to the master specification.

For unsupported proprietary formats, explain the limitation.

Provide a beginner-friendly import wizard:

1. Choose source format.
2. Upload file.
3. Detect network entities.
4. Preview topology.
5. Preview interfaces and configuration.
6. Map or confirm fields.
7. Identify missing information.
8. Offer safe configuration assistance.
9. Validate.
10. Convert into the versioned canonical network representation.
11. Save as project.
12. Open the interactive workspace.

Provide downloadable templates and example files.

Explain every important validation issue through short descriptions, affected components and corrective actions.

Retain the complete visual topology builder.

Preserve:

- Device creation and deletion.
- Connection editing.
- Interface configuration.
- Directional properties.
- Automatic addressing.
- Routing configuration assistance.
- Traffic creation.
- Layout editing.
- Undo and redo.
- Templates.
- Revision history.
- Import/export.
- Project management.

Never automatically execute imported commands, arbitrary images or host mounts.

---

## 17. Digital twin and laboratory storytelling

Preserve the real FRRouting and Containerlab implementation.

The digital twin must remain an executable network environment, not just an animation.

Present the laboratory experience as a visual experiment lifecycle:

Prediction saved → Preflight → Baseline → Apply change → Convergence → Measure → Restore → Verify → Compare.

For each experiment phase, show:

- Current network configuration.
- Relevant topology.
- Changed components.
- Routing state.
- Traffic workload.
- Measurements.
- Timestamp.
- Experiment status.
- Restoration status.

### Beginner view

Explain visually:

- What are we testing?
- Why are we testing it?
- What did we predict?
- What actually happened?
- Did the original network recover?
- Can we compare the prediction and measurement?
- What have we learned?

### Advanced view

Expose:

- Installed routes.
- Interface configuration.
- Neighbor states.
- Probe results.
- Traffic parameters.
- Counter measurements.
- Queue observations.
- Experiment repetitions.
- Sham controls.
- Convergence evidence.
- Restoration receipts.
- Measurement methodology.

### Prediction versus measurement

Compare only compatible metric definitions, workloads and scopes.

Do not compare GNNet one-way delay directly with FRR ICMP RTT as if they were equivalent.

Show simulator evidence and laboratory evidence separately where compatibility has not been established.

Preserve historical experiments.

Clearly label historical, live, stale, offline and unavailable evidence.

Never suggest that a recorded experiment is happening live.

---

## 18. Research and model intelligence redesign

The research page must become an actual interactive analytical dashboard.

Do not merely place model statistics inside expandable text sections.

### A. Research overview

Visually explain:

- What the research problem is.
- What data is used.
- What a graph represents.
- Why GNNs are suitable for investigation.
- What the models learn.
- What the prediction targets mean.
- Why multiple models are compared.
- How results are validated.

Provide concise explanations and supporting diagrams.

### B. Dataset dashboard

Display actual audited dataset characteristics:

- Dataset partitions.
- Archive counts.
- Network-size distributions.
- Scenario counts.
- Active-path population.
- Topology and routing diversity.
- Workload characteristics.
- Available prediction targets.
- High-load prevalence.
- Target distributions.
- Model-development coverage.

Use charts and appropriate tables.

Do not combine different dataset populations or confuse sample presentations with distinct paths.

Explain the historical parser smoke access to labelled test records accurately. Do not claim that labelled test data has never been opened if the audit records otherwise.

### C. Live training dashboard

Provide concise persistent training indicators.

Show immediately:

- Running, paused, stopped or completed status.
- Current seed.
- Active stage.
- Completed epochs.
- Stage progress bar.
- Both seeds' progress.
- Latest publication timestamp.
- Unique paths.
- Unique scenarios.
- Dataset coverage.
- Optimizer updates.
- Last stop or advancement reason.

Where supported, display:

- Training-loss curves.
- Validation MAE curves.
- Learning-rate changes.
- Stage histories.
- Quality-gate results.
- Resource usage.
- Elapsed computation.
- Estimated remaining work under clearly identified assumptions.

Do not show fabricated live batch progress.

The existing trainer publishes human-readable metrics at epoch boundaries and pause/finish events. Respect this reporting granularity.

Update values when new published information becomes available without resetting the dashboard or causing disruptive visual flicker.

Avoid repeatedly loading large PyTorch checkpoints.

Distinguish:

- Epoch completion.
- Stage completion.
- Scenario coverage.
- Path exposure.
- Training time.
- Model performance.
- Conditional campaign completion.

Do not invent a definitive overall completion percentage for a quality-gated campaign.

### D. Four-model explanation

Provide a visual introduction to:

- GraphSAGE.
- ChebNet.
- ResGatedGCN.
- GraphTransformer.

For each architecture, show:

- Simplified conceptual message-passing visualization.
- How the architecture processes network information.
- Actual implemented feature contract.
- Architectural characteristics.
- Parameter count where available.
- Training resource usage.
- Inference resource usage.
- Evaluation results.
- Limitations supported by evidence.

Do not invent architecture-specific strengths or weaknesses that the experiments have not established.

### E. Four-model comparison

Provide actual measured:

- MAE.
- RMSE.
- R².
- Bias.
- Tail error.
- Relevant subgroup errors.
- High-load performance.
- Packet-loss subgroup performance.
- Network-size generalization.
- Route-length generalization.
- Training time.
- Inference time.
- Peak RAM.
- Parameter count.
- Checkpoint identity.
- Prediction eligibility.
- Uncertainty coverage and interval width.

Show unavailable metrics explicitly.

Use grouped bar charts, learning curves, error distributions, scatter plots and compact comparison tables.

Distinguish matched-budget comparisons from separately optimized models.

Preserve all original research requirements.

### F. Model selection

Select models per target only when supported by the evaluation protocol.

Display:

- Selected architecture.
- Target.
- Checkpoint.
- Evidence.
- Qualified domain.
- Known limitations.
- Reasons for selection.
- Reasons for abstention.

Do not prematurely declare a final winner.

---

## 19. Learn and Glossary

Create a dedicated learning area in addition to contextual explanations throughout the application.

Organize topics into:

### Networking fundamentals

Devices, packets, interfaces, addressing and connectivity.

### Routing

Paths, routing tables, costs, next hops, ECMP and failure recovery.

### Network performance

Bandwidth, traffic, throughput, delay, loss, queues and congestion.

### Network resilience

Redundancy, partitions, critical devices and critical connections.

### Change impact

Direct changes, indirect dependencies, shared resources, SLA and alternative configurations.

### Digital twins

Simulation, emulation, measurement, intervention and restoration.

### AI and research

Graph Neural Networks, model training, evaluation, generalization and uncertainty.

Each learning module should contain:

- A simple visual explanation.
- A small interactive example.
- An actual calculation or supported simulation.
- A practical relationship to the current network.
- An option to inspect advanced details.

Where useful, provide small prediction-before-reveal interactions.

For example:

If we reduce a connection's capacity while keeping demand constant, what happens to its configured offered-load ratio?

Allow the user to choose an answer, manipulate the values and observe the calculation.

Do not turn the product into a compulsory examination or quiz.

The educational experience should support real engineering activity.

---

## 20. Preserve all scientific and engineering contracts

Visual simplification must not compromise correctness.

Maintain explicit distinctions between:

- Configuration.
- Deterministic calculation.
- Simulator labels.
- Model predictions.
- Provisional predictions.
- Qualified forecasts.
- Laboratory observations.
- Historical measurements.
- Educational illustrations.
- Unsupported values.

Never:

- Replace unknown values with zero.
- Invent measurements.
- Invent accuracy.
- Invent model confidence.
- Invent queue behavior.
- Invent routing information.
- Assume uniform ECMP allocation.
- Present generated traffic as delivered throughput.
- Equate routing cost with latency.
- Equate delay variance with jitter without a defined relationship.
- Mix incompatible measurement scopes.
- Reuse stale predictions for changed configurations.
- Treat small educational networks as automatically within the trained model domain.
- Treat conceptual animations as observed network events.

All visual explanations must preserve these distinctions.

---

## 21. Performance and active training safety

Check the actual status of the existing training supervisor and workers.

Do not assume training is active or completed based on old screenshots.

If training is active:

- Do not stop or restart it.
- Do not modify active training scripts.
- Do not alter its features, targets, manifests or sampling rules.
- Do not overwrite checkpoints.
- Do not launch competing training workers.
- Do not start heavy Docker or WSL workloads.
- Do not run memory-intensive evaluation or browser workloads without resource headroom.

If training has paused because of insufficient host memory:

- Preserve the durable checkpoint.
- Identify the actual resource blocker.
- Do not silently restart training.
- Avoid simultaneous high-memory development and training workloads.

Use lightweight, sequential development verification.

Load only necessary GNNet examples.

Access compressed archives on demand.

Avoid full dataset extraction.

Do not open reserved calibration, independent evaluation or official labelled test groups for product development.

Maintain strict split isolation.

Use immutable provisional checkpoints for compatible inference.

Do not relax scientific acceptance gates merely to make the interface appear complete.

---

## 22. Feature preservation and traceability

Maintain `docs/MASTER_PRODUCT_SPECIFICATION.md` as the complete product contract.

Create or update a separate persistent UX acceptance specification containing these instructions.

Update `docs/PRODUCT_IMPLEMENTATION_TRACKER.md`.

For every requirement, track:

- Requirement identity.
- Source specification section.
- Existing functionality.
- Implementation status.
- UX integration.
- Verification evidence.
- Remaining limitations.
- Dependencies.

Use meaningful statuses:

- Implemented and verified.
- Implemented but not verified.
- Partial.
- Provisional.
- Deferred.
- Blocked.
- Not implemented.

Do not use the existence of a frontend component as proof that a feature works.

Do not mark features complete merely because their labels, buttons or placeholders exist.

Existing functionality must survive the redesign.

Where an existing feature is relocated, preserve its API behavior, configuration contracts, tests and data.

Do not silently narrow scope to make the implementation tracker look complete.

---

## 23. Implementation sequence

Implement coherent, independently usable milestones.

### Milestone 1 — Experience foundation

- Unified application structure.
- Persistent network context.
- Guided, Advanced and Research modes.
- Consistent design system.
- Graph-first workspace.
- Redesigned network selection.
- Contextual terminology infrastructure.

### Milestone 2 — Visual network understanding

- Guided understanding chapters.
- Actual packet journey visualization.
- Route inspection.
- Capacity and demand demonstrations.
- Bottleneck explanation.
- Traffic and reachability matrices.
- Resilience visualization.
- Network-specific summaries.

### Milestone 3 — Visual planning and impact

- Graph-based change selection.
- Baseline/proposed state handling.
- Supported change editors.
- Network-wide prediction integration.
- Visual cause-and-effect explanations.
- Affected-component navigation.
- Performance comparisons.
- Alternative configurations.
- SLA intelligence.

### Milestone 4 — Complete advanced analysis

- Full topology analysis.
- Routing analysis.
- Traffic analysis.
- Performance analysis.
- Detailed configuration inspectors.
- Advanced filters.
- Graph-linked tables and charts.
- Exports.

### Milestone 5 — Research and training intelligence

- Live progress visualization.
- Dataset charts.
- Four-model explanations.
- Learning curves.
- Comparative model analytics.
- Evaluation evidence.
- Eligibility and uncertainty.
- Research exports.

### Milestone 6 — Complete import and network builder

- Remaining supported import formats.
- Guided conversion wizard.
- Validation and repair assistance.
- Complete topology editing.
- Configuration generation.
- Revision management.
- Project history.

### Milestone 7 — Digital twin and experiment integration

Prepare execution-independent interfaces during training.

Perform actual laboratory deployment, recovery and experiments only when resource and recovery conditions permit.

Implement and verify the remaining laboratory requirements from the master specification.

### Milestone 8 — Final integration and acceptance

- Qualified final models.
- Independent evaluation evidence.
- Full application workflows.
- Scientific acceptance.
- Complete documentation.
- Reports.
- Accessibility.
- Usability.
- Performance.
- Regression verification.
- Final requirements traceability.

Do not unnecessarily rewrite working backend functionality.

Continue autonomously through compatible milestones rather than stopping after every small change for confirmation.

Stop only for genuine scientific, resource, safety, authorization or implementation blockers.

---

## 24. Mandatory verification

Use backend tests, frontend tests and real browser verification.

Use Playwright to exercise the application rather than merely checking whether pages render.

Inspect actual screenshots after meaningful implementation milestones.

Test the following workflows:

### Workflow A — Absolute beginner

A person unfamiliar with networking can:

1. Open ImpactTwin.
2. Select a guided network.
3. Identify a router and connection.
4. Explain how a packet travels.
5. Understand capacity and traffic demand.
6. Understand what a bottleneck means.
7. Propose a supported change.
8. Interpret the resulting impact.
9. Distinguish calculated, predicted and measured results.

### Workflow B — Actual GNNet prediction

A user can:

1. Select an actual GNNet example.
2. Inspect real configuration.
3. Trace an actual route.
4. Identify shared resources.
5. Propose a supported capacity or traffic change.
6. Execute genuine compatible model inference.
7. View network-wide results.
8. Inspect individual affected flows.
9. Compare architecture outputs.
10. Understand the limitations.
11. Save and reproduce the result.

### Workflow C — Advanced engineering

A user can inspect:

- Exact routes.
- Directed link properties.
- Traffic dependencies.
- Connectivity.
- Structural vulnerabilities.
- Performance forecasts.
- SLA.
- Alternative configurations.
- Configuration revisions.

### Workflow D — Research

A user can:

- Understand dataset partitions.
- Inspect real training progress.
- View learning curves.
- Compare all four architectures.
- Understand evaluation metrics.
- Inspect model eligibility and uncertainty.
- Export research evidence.

### Workflow E — Network import

A user can:

- Import a supported network.
- Understand validation problems.
- Correct supported issues.
- Save the canonical configuration.
- Analyze and modify the imported network.

### Workflow F — Laboratory validation

When execution is permitted:

- Prepare compatible configuration.
- Save predictions before intervention.
- Deploy the isolated twin.
- Verify runtime state.
- Execute the authorized change.
- Collect compatible observations.
- Restore the baseline.
- Verify restoration.
- Compare prediction and measurement appropriately.

Also test:

- Missing dataset files.
- Missing model checkpoints.
- Paused training.
- Invalid configurations.
- Unsupported predictions.
- Stale results.
- Offline laboratory.
- Unknown metrics.
- Large topology rendering.
- Mobile layouts.
- Keyboard interactions.
- Reduced-motion behavior.

Do not count mocked API responses as proof of real prediction functionality.

Independent beginner usability verification should be recorded separately from developer-driven browser tests.

---

## 25. Definition of done

The project is not complete merely because it contains:

- A network graph.
- A topology library.
- A prediction button.
- Four architecture names.
- A training table.
- Recorded laboratory results.
- A glossary.

It is complete when those components form an understandable, functional, scientifically defensible network intelligence platform satisfying the master specification.

The primary acceptance question is:

Can someone with absolutely no networking knowledge open ImpactTwin, understand the selected network through visual interaction, learn the relevant terms, propose a change, understand the direct and indirect consequences, interpret the available forecasts and understand the experimental evidence, without requiring the developer to explain everything?

The second acceptance question is:

Can an advanced technical user inspect the same network and obtain complete configuration, deterministic analysis, performance forecasts, dependencies, model evidence, uncertainty and experimental results without losing analytical depth?

Both must be satisfied.

---

## 26. Execution instructions

Do not respond only with another proposed roadmap, audit or design document.

Implement working functionality.

Use the current repository and existing feature branch.

Do not merge into main or force push.

Do not commit raw datasets, large checkpoints or sensitive runtime files.

Preserve existing verified evidence.

After each coherent milestone:

- Run relevant tests.
- Inspect the actual application.
- Record acceptance evidence.
- Update project status.
- Update requirements traceability.
- Commit verified changes.

Push coherent milestones to the existing feature branch where authorized.

Use reasonable resource and token efficiency.

Do not repeatedly ask for confirmation on decisions already established by the master specification and this UX specification.

At the end of the implementation session, report:

- Features implemented.
- Previously existing features preserved.
- Screenshots of actual rendered workflows.
- Real backend integration evidence.
- Tests performed.
- Tests passed or failed.
- Commit hashes.
- Scientific limitations.
- Remaining functionality.
- Genuine blockers.
- Next implementation milestone.

Start with the existing website and transform the selected-network experience into a graph-first, interactive, beginner-friendly visual story with complete advanced analysis.

Preserve every requirement of the master product specification.

**Build a product that teaches through interaction, predicts through genuine models, explains through evidence and validates through a real digital twin.**

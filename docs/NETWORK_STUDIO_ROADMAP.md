# Network Studio implementation and acceptance

Audit of the synchronized feature branch at `9c25788`, 10 December 2026. The [traceability matrix](REQUIREMENTS_TRACEABILITY.md) still governs prediction and research requirements.

## Architecture audit

| Layer | Existing verified path | Main gap |
| --- | --- | --- |
| Configuration | Repository-owned five-router Containerlab file and pinned FRR image. Each router has its own startup configuration. | Arbitrary topology files, project revisions, deployment preflight and project-scoped runtime ownership. |
| Deterministic analysis | Directed positive-cost shortest-path analysis in `services/exact_network.py`, including ECMP alternatives, known capacity and strong components. | The administrator planner in `services/planner.py` builds its input from the fixed lab and supports a narrow proposal contract. The original frontend's lab layout and route display also use that topology. |
| Persistence and evidence | SQLAlchemy stores campaigns and experiments. Verified lab outcomes come from the runner journal and committed compact receipts. The administrator UI can match verified interventions to a fixed-lab proposal. | Campaign tables and measured receipts have separate identities. Neither supplied a versioned, arbitrary topology or a project/revision join for dynamic runs. The original aggregate overview had uneven evidence coverage, so operations now starts with a real topology and project list. |
| Lab control | Local WSL/Docker bridge, existing recovery journal, bounded intervention runner and readback. Five routers and six links were verified after clean deployment. | Baseline assumptions are fixed. A handler for custom lab deployment needs its own isolation, capacity limits and convergence parity checks before browser-launched mutations. |
| Prediction | Restartable GNNet training, development comparisons and exploratory intervals. Bias-corrected per-target checkpoint selection is provisional. | Lab transfer is unvalidated. Delay, variance, loss, utilization, queue behavior and delivered throughput need target-level eligibility and evidence. Official labelled test stays isolated. |
| Product | Administrator planner, matching recorded outcomes, restoration checks and secondary research disclosure. | Users could only work with the lab topology. Analysis, design and observed state need durable project context throughout the product. |

## Graph library decision

| Library | Fit for this release |
| --- | --- |
| React Flow | Handles, keyboard-accessible nodes, viewport controls, React-rendered inspectors and controlled editing fit the 120-device design limit. Labels are reduced on dense graphs. [React Flow documentation](https://reactflow.dev/learn) · [Keyboard and accessibility](https://reactflow.dev/learn/advanced-use/accessibility) |
| Cytoscape.js | Graph-centric layouts, selectors and analysis would suit larger read-heavy views. This application already uses NetworkX as its routing authority, and adding custom React device controls would require more integration. [Cytoscape.js documentation](https://js.cytoscape.org/) |
| Sigma.js | WebGL rendering is a candidate for large observability graphs with many more edges. Device editors, link handles and form synchronization are the immediate needs. [Sigma.js documentation](https://www.sigmajs.org/) |

React Flow owns the viewport and interaction. SQLAlchemy revisions own saved inputs. The API validates portable documents and translates them to the existing route engine. Each request names the saved revision and submits the draft separately. An imported or duplicated topology receives a new project identity. Schema and UI support analysis independently of lab deployment.

## Requirements and acceptance

| Brief | Delivered in this slice | Remaining acceptance |
| --- | --- | --- |
| 1. Architecture | Audited and mapped here. Existing launch commands and evidence routes retained. | Review the complete first-use flow with an independent administrator. |
| 2. Projects | Independent identities, name and description, portable import/export, historical topology revisions, duplicate, typed archival and restore. Five-router example is read-only and opens the verified planner. | Persist the project metadata history, link scenario and experiment history to version identities, and expose durable alternatives. |
| 3. Construction | Blank, line, star, ring, tree, hierarchical and mesh templates. Edit routers, single-homed endpoints, interfaces, asymmetric costs/capacities, point-to-point IPv4 and coordinates. JSON and flat GraphML, undo/redo, grid layout and addressing assistance. | Containerlab YAML, drag-from-palette and tested group editing. Introduce device and protocol capabilities with runtime evidence. Shared media and parallel links need explicit modelling before they can be accepted. |
| 4. Graph | Canvas navigation, search, drag, connected edges, minimap, expandable view, route highlight, directional cost/capacity/offered-load labels and simplified dense-edge labels. Inspector selects graph elements through keyboard-operable controls. | Grouping, filtering, keyboard shortcut and multi-select workflow coverage, large-canvas performance measurements, accessible live and prediction overlays. |
| 5. Inspection | Device name, role, location, interfaces and paired addresses. Directional link costs and capacity. Route drill-down reports interfaces. | Router IDs, installed routes, OSPF adjacency, health and telemetry must come from a linked deployment. |
| 6. Traffic and routes | Directed demand, packet size and protocol metadata. Endpoint choice by control or device inspector. Cost, next hops, ECMP, traversed interfaces, configured bottleneck and offered-load risks. | Workload patterns, traffic matrix filters and measured or explicitly simulated flow playback. |
| 7. What-if | Draft and saved states, additions/removals, connection direction, cost, capacity, traffic and combined edits. Compare, undo, redo, reset and save as another revision. | Explicit administrative state, queue/delay changes, scenario naming, comparison between independently saved alternatives and recovery recipes. |
| 8. Prediction | Exact route, reachability, strong components and configured load. Unsupported performance has explicit abstention. | Per-target dispatcher and numerical gates, held-out lab calibration and uncertainty. Linked topology comparison overlays, prediction deltas and validated explanations. |
| 9. Monitoring | Existing lab journal and archived receipts remain available. The Studio labels derive from the design and review response. | Deployment-scoped observations, synchronized charts, counters, event timelines, bounded refresh and direction-aware mapping. |
| 10. Dynamic lab | Studio generates a revision-bound, checksummed FRR bundle for a bounded all-router design. A generated three-router ring agreed with the deterministic solver and cleaned up on the local runtime. Existing five-router evidence remains available. [Runtime receipt](experiments/lab/studio-generated-smoke.md) | Generalize the owned runtime and experiment journal, verify custom workload and restoration, and gate explicit UI execution, locking and recovery. |
| 11. Risks | Routes that lose reachability and links at or above configured capacity. Review an alternate configuration with the same solver. | Persist SLA objectives, include severity grounded in validated signals, compare saved alternatives and quantify trade-offs. |
| 12. Research | Existing reports, development intervals and local campaign progress remain in Research & audit. | Broader checkpoint, learning-curve and validation-group views, model eligibility and independent final evaluation. |
| 13. Design | Projects, central graph, contextual inspector, disclosed traffic/details, verified example and responsive layout. | Independent first-user session, expanded accessibility and large-canvas usability verification. |
| 14. Reports | Portable topology JSON and versioned route-review JSON including baseline/proposal inputs, inspected route, project/revision ID, source method and abstention. | Link experiment and model artifacts by immutable inputs, include measurement lineage and export presentation-ready topology diagrams and reports. |
| 15. Browser acceptance | Chrome workflows exercise a real database and API with an isolated test database. Lab preflight checks an unaddressed version, then downloads the addressed revision. Previous planner and recorded-evidence tests are retained. | Supported performance prediction, browser-authorized deployment and recovery from a user-created project, and an independent first-user acceptance session. |
| 16. Constraints | Existing FRR evidence and training checkpoints stay separate. Local tools and dependencies only. | Establish runnable budgets before new lab sizes or training stages. |

## Evidence and boundaries

- Analysis accepts up to 120 devices and 400 point-to-point connections and demands. A backend regression exercises routing on 120 devices. These bounds control input size. The deployment capacity and interactive rendering at that maximum remain unmeasured.
- Router and traffic endpoint roles describe a design. IPv4 pairs share a non-overlapping subnet per connection, and the automatic assistant uses private /30s in `10.64.0.0/16`. Addressing, protocol and packet size are design metadata in route review. The route contract is one area with positive costs. Imported GraphML preserves flat connectivity and directional integer cost when supplied, assigns interfaces and layout, and leaves capacity and addressing unknown.
- Route results cover the chosen pair and declared demands from either state. The solver returns unknown load on arcs where a positive-demand ECMP split is unspecified. Configured offered load divided by configured capacity is a risk indicator. Receiver goodput, port counters, queue occupancy and delay require compatible measurement or a qualified model.
- Topology revisions are append-only. Project name and description are current metadata and archive is recoverable. Exported route reviews are portable receipts. The application does not persist draft edits until save, and browser reload reopens the verified example, with saved projects available in the explorer.
- User-created projects have no linked measured performance or validated prediction model. The verified lab example points to the original planner. Duplication only copies the design.

## Ordered implementation gates

1. **Versioned analysis**. Reopen an edited topology after reload and reproduce its route review. Validate addressing, loss of connectivity and unknown ECMP load.
2. **Deployment plan and bound observations**. Deterministic bundles and a three-router startup smoke test are verified. Before adding an executable project-scoped trial, verify identity binding, capacity budgets and safe recovery using the existing local runner.
3. **Project-scoped trials**. Persist immutable project/revision, topology hash, model and measurement provenance. Ship browser execution once explicit authorization, serialized mutations, cancellation, recovery and restoration are verified.
4. **Performance reliability in parallel**. Resume existing bounded campaigns under the established gates when resources and authorization permit. Collect repeated sham and intervention observations with correct scopes and units. Resolve each mandatory target through the [prediction traceability requirements](REQUIREMENTS_TRACEABILITY.md), freeze the protocol before independent final testing, and report abstention outside measured support.
5. **Complete administrator acceptance**. Have a first-time user build and understand a topology, propose and compare a change, interpret risks and qualified predictions, test an alternative, validate in the isolated lab and export an auditable result.

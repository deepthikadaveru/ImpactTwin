# Importable synthetic network samples

Download a JSON file and import it using ImpactTwin's network import workflow. These are practice configurations, not protected GNNet data or validated GNN evaluation examples. Rates are Mbps and packet sizes are bytes. JSON structure and endpoint references were checked; application import regression has not yet been run for all files.

| File | Nodes | Links | Demands | Description |
|---|---:|---:|---:|---|
| [01_diamond_routing.json](01_diamond_routing.json) | 4 | 4 | 1 | Synthetic ImpactTwin network. Suggested experiment: Raise R1–R2 routing cost from 10 to 30; observe route redistribution. No archived GNNet provenance. |
| [02_linear_bottleneck.json](02_linear_bottleneck.json) | 6 | 5 | 3 | Synthetic ImpactTwin network. Suggested experiment: Increase R3–R4 capacity from 5 to 20 Mb/s, then simulate packet loss. No archived GNNet provenance. |
| [03_ring_resilience.json](03_ring_resilience.json) | 8 | 8 | 3 | Synthetic ImpactTwin network. Suggested experiment: Disconnect R1–R2, then restore it and disable R4. No archived GNNet provenance. |
| [04_branch_tree.json](04_branch_tree.json) | 12 | 11 | 3 | Synthetic ImpactTwin network. Suggested experiment: Disable R2 to isolate its branch; inspect unreachable flows. No archived GNNet provenance. |
| [05_campus_grid.json](05_campus_grid.json) | 20 | 31 | 4 | Synthetic ImpactTwin network. Suggested experiment: Alter traffic and capacity together, then compare equal-cost routes. No archived GNNet provenance. |
| [06_hub_spoke_25.json](06_hub_spoke_25.json) | 25 | 24 | 5 | Synthetic ImpactTwin network. Suggested experiment: Reduce R1 → R11 capacity to 10 Mb/s, then increase one flow. No archived GNNet provenance. |
| [07_dual_ring_30.json](07_dual_ring_30.json) | 30 | 45 | 5 | Synthetic ImpactTwin network. Suggested experiment: Disconnect a ring segment and inspect alternate paths. No archived GNNet provenance. |
| [08_metro_mesh_35.json](08_metro_mesh_35.json) | 35 | 58 | 6 | Synthetic ImpactTwin network. Suggested experiment: Raise the cost of a selected connection and compare rerouting. No archived GNNet provenance. |
| [09_regional_clusters_40.json](09_regional_clusters_40.json) | 40 | 61 | 5 | Synthetic ImpactTwin network. Suggested experiment: Disable a regional gateway connection and compare cross-region traffic. No archived GNNet provenance. |
| [10_hybrid_backbone_50.json](10_hybrid_backbone_50.json) | 50 | 95 | 6 | Synthetic ImpactTwin network. Suggested experiment: Combine a capacity reduction, traffic increase and router failure. No archived GNNet provenance. |
| [synthetic-25-router.json](synthetic-25-router.json) | 25 | 40 | 6 | Original synthetic grid for packet simulation and explicitly exploratory GNN inference. Rates Mbps, packets bytes; no recorded GNNet provenance. |

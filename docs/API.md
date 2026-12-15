# API

## Network Studio

Routes below are relative to `/api/studio/projects`.

| Request | Contract |
| --- | --- |
| GET collection | Lists project metadata and the read-only `verified-frr` example. |
| POST collection | Creates a project from a validated v1 portable document or a named template with a device count. |
| POST /import-graphml | Accepts a name and one flat GraphML string. Preserves directed connectivity and integer costs. |
| GET /{id}?revision=1 | Loads the specified topology, or the latest revision when omitted. |
| GET /{id}/versions | Lists saved revision numbers and timestamps. |
| PUT /{id} | Accepts the expected latest revision, name, description and document. Appends a revision atomically, with HTTP 409 on conflicting saves. |
| POST /{id}/duplicate | Copies a saved configuration into an independent identity. Optional `revision` selects the source. |
| POST /{id}/archive or /{id}/restore | Archive requires the current name and revision. Both preserve topology history. |
| POST /tools/address | Returns the validated document with addresses added to unaddressed links. No write. |
| POST /{id}/review | Compares `baseline_revision` with `proposed` for the inspected `source` and `target` plus the declared demands. No write. |
| GET /{id}/lab-plan?revision=2 | Checks an active custom project's saved topology against bounded all-router laboratory constraints. A passing request with `download=true` returns the checksummed Containerlab ZIP. No Docker call or database write. |
| POST /tools/packet-twin | Accepts canonical `baseline` and `proposed` documents, `duration_seconds`, `buffer_packets` and `propagation_ms`. Returns per-flow synthetic packet accounting, delay in ms, variance in ms² and loss fraction for bounded UDP. |
| POST /tools/custom-forecast | Accepts the two documents and `accept_exploratory_mapping: true`. Returns provisional forecasts and coverage on supported 25–50-router explicit-route inputs under an exploratory Mb/s conversion. |
| POST /tools/paired-frr-bundle | Accepts the two documents and an integer `duration_seconds` from 1–10. Returns a checksummed ZIP for the local isolated operator runner. |
| POST /tools/paired-frr-receipt | Accepts the two documents and the operator's JSON `receipt`. Validates both configuration hashes and receiver counters. Returns matched identities, receiver goodput and loss, evidence provenance and the one-way-delay limitation. Invalid or mismatched evidence returns 422. |

The portable format is `impacttwin.network.v1`. Draft capacities and demands are in Mb/s. The calculation response uses bits/s for capacities and demands, with dimensionless offered-load ratios. Revisions describe topology and workload. A project stored here has no deployment privileges.

The explicit-route variant uses `impacttwin.gnnet.v1` in the same revision store. Capacities, equivalent offered rates and packet sizes retain their archived units. The schema carries original directed ports, workload fields and ordered routes. The OSPF review and lab-plan endpoints reject this variant.

| Request | Contract |
| --- | --- |
| GET /examples | Returns curated GNNet preview topology, workload summary, provenance and availability. |
| GET /{id}/gnnet-analysis?revision=1 | Returns configuration-derived directed loads and graph structure for an explicit-route revision. |
| POST /{id}/gnnet-capacity-review | Accepts revision, directed source/target and bandwidth. Returns before/after configured load and affected flow bottlenecks. No state change. |
| POST /{id}/gnnet-forecast | Adds the selected flow endpoints to the capacity request. Returns provisional estimates, checkpoint hashes and input provenance. An unchanged catalogue configuration, compatible local weights and sufficient memory are required. |

The research dashboard reads `GET /api/research/gnnet-comparison`. It reports published per-seed training summaries and the latest supervisor event without loading checkpoint tensors.

## Existing analysis and laboratory routes

GET `/api/health`, `/api/overview`, `/api/lab/status`, `/api/topology`; GET/POST `/api/campaigns`; POST `/api/campaigns/{id}/start` (safety-blocked until lab runner validated); GET `/api/experiments`; GET `/api/dataset/quality`; GET `/api/dataset/export.csv`; GET `/api/models/status`; POST `/api/models/train-baseline`; GET `/api/reports/summary`. Swagger UI is `/docs`.

`POST /api/network/compare` accepts `baseline` and `proposed` configurations, each with node IDs, directed links (source, destination, positive integer cost, positive capacity), and directed flows (source, destination, nonnegative demand). Capacity and demand must share units. Returns strong components, flow reachability, shortest cost and all directed edges on shortest paths, unique-route bottleneck capacity, and changed links/flow pairs. Positive-demand ECMP returns null offered-load ratios on affected links because splitting is unspecified. Parallel directed links and unknown endpoints return 422. This endpoint performs no lab operations. The supported computation covers a single area with positive directed costs; inter-area, redistribution, policy and FRR ECMP limits remain outside this contract.

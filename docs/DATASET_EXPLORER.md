# GNNet Dataset Explorer backend

The Dataset Explorer serves a bounded collection from the official GNNet 2021 training partition. It supports network inspection, project import and a blind demonstration where the server commits predictions before reading simulator measurements. The collection can include cases previously seen during fitting. Its comparison errors describe each demonstration and carry no independent validation weight. [GNNet dataset format](https://bnn.upc.edu/challenge/gnnet2021/dataset/) · [Locked evaluation protocol](experiments/gnnet-campaign/final-protocol.md)

The optional warehouse source serves approved training examples with the same API. It adds a `split` filter and identifies the backing storage on scenario details and previews. Protected and unindexed partitions return empty search results. [Warehouse layout, setup and feasibility](GNNET_WAREHOUSE.md)

## Existing components and storage decision

SQLAlchemy already manages the application database, including Studio projects, append-only revisions and saved directed capacity alternatives. The catalog adds tables without rewriting those records. Saving a scenario uses Studio's existing project and revision functions. An original GNNet configuration keeps its explicit routes, physical link geometry, directed ports, workload and revision-independent source identity. Those archived routes are separate from FRR-installed routes.

SQLite remains the application store. The catalog uses SQLAlchemy's portable JSON, numeric, text and foreign-key types. All 15 catalog tables compiled against the PostgreSQL dialect. Live PostgreSQL verification remains pending. DuckDB is an optional benchmark tool, and Parquet is a candidate read cache for a larger collection. The API runs with SQLite and the existing Python dependencies.

## Entity relationships

```mermaid
erDiagram
    DATASET_SOURCE ||--o{ DATASET_SPLIT : contains
    DATASET_SPLIT ||--o{ DATASET_ARCHIVE : partitions
    DATASET_ARCHIVE ||--o{ DATASET_SCENARIO : identifies
    DATASET_TOPOLOGY ||--o{ DATASET_ROUTING : constrains
    DATASET_TOPOLOGY ||--o{ DATASET_SCENARIO : underlies
    DATASET_ROUTING ||--o{ DATASET_SCENARIO : routes
    DATASET_COLLECTION ||--o{ DATASET_COLLECTION_SCENARIO : contains
    DATASET_SCENARIO ||--o{ DATASET_COLLECTION_SCENARIO : joins
    DATASET_SCENARIO ||--o{ DATASET_FLOW : configures
    DATASET_SCENARIO ||--o{ DATASET_OUTCOME : measures
    DATASET_SCENARIO ||--o{ DATASET_PORT_OUTCOME : measures
    DATASET_SCENARIO ||--o{ DATASET_RUN : uses
    DATASET_RUN ||--o{ DATASET_RUN_MODEL : records
    DATASET_CHECKPOINT ||--o{ DATASET_RUN_MODEL : identifies
    DATASET_RUN ||--o| DATASET_REVEAL : unlocks
```

| Record | Identity and fields |
| --- | --- |
| Source and split | Source ID, official documentation URL, official partition name and current access policy. |
| Archive | Official archive key within the approved training partition, compressed byte count and SHA-256. |
| Topology | SHA-256 of ordered device IDs and attributes and directed connections with separate arc and port properties. Geometry is stored once per topology. Scenario capacity and plot coordinates are excluded from the topology identity. |
| Routing | SHA-256 of the topology ID and ordered explicit source–destination routes. Routes retain hop and direction order. |
| Scenario | SHA-256 of source, split, archive key, zero-based archive row and simulator scenario ID. Stores the upstream configuration SHA-256, original filenames/intensity, per-direction capacity, node count, configured load peak, maximum active route length and active flow count. |
| Configured flow | The scenario and route-list position, with endpoints resolved from the routing record. Stores offered rate, configured mean packet size and original traffic distribution parameters. |
| Path outcome | Scenario and ordered endpoints. Stores generated and dropped packet rates, mean delay and the variance field, derived drop fraction, raw simulator bandwidth, log delay and delay percentiles. |
| Directed port outcome | Scenario and ordered directed link endpoints. Stores port and single-queue utilization, loss and mean packet size, plus average and maximum queue occupancy. |
| Collection | A versioned cohort ID and scenario membership. The first collection uses the lowest, middle and highest configured intensities of successful rows in one eligible archive per size plus the existing curated examples. |
| Checkpoint and run | Checkpoint SHA-256, architecture, initialization seed, tier, epoch and research-protocol SHA-256. A run binds those identities and configuration fingerprint to persisted per-flow estimates and abstentions. |
| Reveal | One idempotent comparison per persisted run. Includes the simulator observations, measured-field validity, and each model's scored count, MAE, RMSE and signed error per primary target. |

The six source archive keys and policy are declared in code. The loader checks the train root and all three locked archive reservations before opening an archive. Missing source data leaves the collection empty or partial according to the files available. Browser requests cannot trigger ingestion or select an arbitrary archive. Configuration, prediction and project APIs have no outcomes in their input documents. The reveal endpoint checks the run's immutable configuration identity and current access before querying the separate outcome tables. All official validation/test archives and every reserved selection, calibration and independent evaluation archive are outside this demo collection. A future official test collection needs the approved checksum-bound evaluation and a separately reviewed release policy.

The comparison uses native GNNet units. Delay and its recorded variance use simulator time and squared time units. Loss and utilization are fractions. Packet outcomes are rates per simulator time unit. The catalog masks invalid values and uses JSON `null` for unknowns. Undefined error metrics also use `null`. Raw simulator bandwidth is presented with its original kbits-per-simulator-time-unit semantics. Delivered throughput and receiver goodput need receiver-side evidence. Port and queue observations can be displayed after reveal. The four current checkpoints estimate delay, delay variance and drop fraction.

## API contract

Paths below are relative to `/api/dataset-explorer`. FastAPI also exposes them through `/docs` on the running backend.

| Method and path | Contract |
| --- | --- |
| `GET /inventory` | Original unit names, counts of permitted records, partition access, collection ID and supported architecture names. Counts describe the loaded catalog. |
| `GET /scenarios` | Returns `{total, items, limit, offset}`. Filters are `q` for archive/graph/route name or ID prefix, `node_count`, `topology` for a SHA-256 ID, `min_intensity` / `max_intensity`, `min_load` / `max_load`, and `min_hops` / `max_hops` for the longest active route in the scenario. `congestion` accepts `below_high`, `high` (0.8 inclusive to 1 exclusive), and `overloaded` (1 inclusive), based on peak configured directed offered load. Optional `seed` sets a deterministic shuffled order after filtering. Set `limit=1` for deterministic random selection. |
| `GET /scenarios/{id}` | Provenance, archive SHA-256, units and the canonical Studio `document` with configuration only. |
| `GET /scenarios/{id}/preview` | Actual configured graph nodes, coordinates and directed link properties including capacity, plus summary and provenance. |
| `POST /scenarios/{id}/projects` | Accepts `{"name":"…","description":"…"}`. Saves the catalog configuration as an independent Studio project at revision 1. The returned project ID opens through `/api/studio/projects/{id}`. |
| `POST /scenarios/{id}/predictions` | No input body needed. Generates and saves config-only predictions from the four verified CPU registry entries. Returns HTTP 201 with a run ID, checkpoint provenance, per-flow predictions and abstentions. Estimates are provisional. An unsupported network or no supported route returns 422 and missing, unverifiable or resource-constrained serving returns 503. |
| `POST /runs/{id}/reveal` | Reads permitted observations once the prediction run is committed, calculates matching errors and saves the result. Repeating it returns the same saved reveal. |
| `GET /runs` and `GET /runs/{id}` | Paginated history with an optional `scenario_id` filter, and the complete saved run with any existing reveal. |

The same six-hop and fitted offered-load safeguards used in Studio apply to the blind baseline. A flow beyond six hops receives an explicit abstention. Supported estimates have no calibrated model confidence in this workflow. Capacity counterfactual forecasts remain on the existing curated Studio route. The new catalog provides baseline comparisons with archived outcomes.

## Bounded benchmark

Windows with about 3.47 GiB available RAM at the initial audit and 69.6 GiB free on D:. The same 21 successful training scenarios used six archives across all sizes 25, 30, 35, 40, 45 and 50. The source archives take 8,897,013 compressed bytes. Each benchmark ran in a separate CPU process, using one DuckDB thread and a 256 MB DuckDB limit. Timings are local warm-filesystem observations after one warm-up, with nine filtered searches and 63 configuration reconstructions per mode. Process peak reports the Windows peak working set, including Python and imported libraries. All three benchmark modes use configuration only. The archive search computes size and load from the approved scenarios directly from the archive.

| Mode | New cache bytes | Ingest wall s | Query median / P95 ms | Reconstruction median / P95 ms | Peak process MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compressed archives | 0 | 0 | 4223.921 / 4405.933 | 223.865 / 510.754 | 260.8 |
| DuckDB metadata and archives | 1,060,864 | 10.084 | 2.268 / 3.242 | 174.769 / 536.605 | 305.7 |
| DuckDB metadata and Zstandard Parquet | 1,312,001 | 7.734 | 2.505 / 4.594 | 59.169 / 249.723 | 311.3 |

The three filters returned 21, 3 and 5 matches. The search digest matched across all three modes (`ace8a472fc1de3b60ea612bcfefd247b5b8abff90c6a693e718660bb1ea7db66`). All 21 complete configuration documents matched across the three modes (`8a49fb954ae53b41a1cff9e912c0fe1e27b0c207b7b86ebfa88ad243aac43dcb`). The same DuckDB metadata schema is used in the last two modes. Its single-run ingestion times reflect filesystem warming and normal run variation. Parquet adds 251,137 bytes for the compact configurations, including deduplicated topology and routing. The schema and benchmark exclude full-population extrapolation.

The isolated SQLite application catalog took 22.472 seconds to ingest 21 scenarios, seven topology identities, 21 routing identities, 29,600 active paths and 3,912 directed port observations. It occupied 20,439,040 bytes before history. Reingestion took 4.871 seconds and inserted zero scenarios and port observations. All 21 SQLite configurations matched the source archives and the benchmark configuration digest. Every catalogued active flow had valid values for each of the three primary targets. The null-handling regression separately verified an unknown variance.

## Real blind demonstration

A 25-node training example with archive row 11 produced predictions over 600 active paths from each of the four imported CPU checkpoints. There were zero six-hop abstentions in this example. The initial response contained only predictions. The separate reveal returned 600 path outcomes and 112 directed port observations, each matched to its configured identity. Repeating the reveal returned the stored result. Observed end-to-end API times for this run were 39 ms for the filtered search, 98 ms for the full configuration, 1.32 s for the first prediction including model load and persistence, and 417 ms for reveal. This example had zero observed loss. Its loss error provides no evidence on how the models handle congestion-induced loss.

| Architecture | Delay MAE | Delay variance MAE | Drop fraction MAE |
| --- | ---: | ---: | ---: |
| GraphSAGE | 0.015251 | 0.002016 | 6.49e-8 |
| ChebNet | 0.012747 | 0.001608 | 1.39e-11 |
| ResGatedGCN | 0.009174 | 0.001286 | 3.51e-8 |
| GraphTransformer | 0.006729 | 0.000921 | 2.41e-8 |

The local `data/processed/gnnet-dataset-20261214/blind-smoke.json` receipt contains scenario and run IDs, exact checkpoint hashes, RMSE, signed errors and scored-path counts. The comparison verifies data flow and serving with known simulator outcomes. The locked evaluation remains the basis for architecture and deployment decisions.

## Reproduce locally

Run from the repository root in PowerShell. Use a new working folder to retain prior evidence. The DuckDB benchmark can unpack the pinned wheel into its work folder. This requires network access for the one-time download and leaves the project virtual environment's installed packages intact. [DuckDB Python API](https://duckdb.org/docs/stable/clients/python/overview) · [DuckDB Parquet](https://duckdb.org/docs/stable/data/parquet/overview)

```powershell
$work = 'data/processed/gnnet-demo-reproduction'
New-Item -ItemType Directory $work
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
./.venv/Scripts/python.exe scripts/ingest_gnnet_demo.py --database-url "sqlite:///./$work/catalog.db"
./.venv/Scripts/python.exe scripts/ingest_gnnet_demo.py --database-url "sqlite:///./$work/catalog.db"
./.venv/Scripts/python.exe -m pip download --only-binary=:all: --no-deps --dest $work duckdb==1.4.3
$wheel = Get-ChildItem "$work/duckdb*.whl" | Select-Object -First 1
./.venv/Scripts/python.exe -m zipfile -e $wheel.FullName "$work/duckdb-portable"
$env:PYTHONPATH = (Resolve-Path "$work/duckdb-portable").Path
foreach ($mode in 'archive','hybrid','parquet') {
  ./.venv/Scripts/python.exe scripts/benchmark_gnnet_catalog.py $mode --output "$work/$mode"
}
$env:DATABASE_URL = "sqlite:///./$work/catalog.db"
$env:GNNET_RESEARCH_MODEL_DIR = 'data/processed/gnnet-validation-20261213/registry-seed-20261212'
./.venv/Scripts/python.exe -m uvicorn impacttwin.main:app --host 127.0.0.1 --port 8016
```

With the API running against the isolated catalog, run `./.venv/Scripts/python.exe scripts/verify_gnnet_demo.py --api http://127.0.0.1:8016`. It creates a new demo run and verifies the sealed prediction and revealed outcome identities.

For the browser regression, start the existing Vite application with its API base URL set to `http://127.0.0.1:8016` and allow its origin with `CORS_ORIGINS` in the API environment. Use a freshly ingested disposable database for each suite. The existing Studio tests save named alternatives and can encounter duplicates in a reused database. Run the existing Playwright tests from `frontend` using `IMPACTTWIN_TEST_API`, `IMPACTTWIN_TEST_URL` and `IMPACTTWIN_VERIFY_DATASET=1`. The opt-in live forecast test uses `IMPACTTWIN_VERIFY_LOCAL_MODELS=1` and requires the existing 1.5 GiB available-memory safeguard. The Dataset Explorer browser test uses the real API to save a scenario and checks the resulting network in the existing Studio. A dedicated searchable Explorer page and a blind comparison screen belong to the frontend milestone.

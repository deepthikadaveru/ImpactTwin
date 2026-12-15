# ImpactTwin review recovery and acceptance evidence

15 December 2026, IST. The recovered pull request used `design/studio-review` at `f79c3b3` against `fix/research-validity-and-data-quality` at `cb7963a`. GitHub showed PR #2 open, draft and mergeable, with 110 source commits and 37 changed files. Both local branches matched their remote refs after fetch. The working tree contained existing untracked `frontend/test-results/` files, which were preserved. [PR #2](https://github.com/deepthikadaveru/ImpactTwin/pull/2)

## Architecture and data boundary

React and Vite provide the network collection, guided builder, editable Studio and before/after workspace. FastAPI validates topology, directed links, workload and hypothesis inputs. NetworkX computes configured routing. The packet twin runs deterministic bounded constant-rate UDP events. An operator runs FRR locally via the isolated Debian Docker engine. SQLite persists projects, revisions and permitted blind GNNet runs. The optional DuckDB and Parquet sample serves 300 approved training scenarios. Raw GNNet archives remain the research source.

The four PyTorch GNN checkpoints use 18 configuration features and graph structure. GNNet model delay and variance use raw simulator units. Packet-twin delay is synthetic milliseconds and FRR evidence here covers receiver goodput and UDP loss. These results have different provenance. The independent evaluation runner binds the exact protocol, summaries, visit ledgers, selected checkpoint files and validation stress manifest before reading the reserved cohorts.

## Findings and fixes

| Priority | Verified issue | Resolution or remaining work |
| --- | --- | --- |
| Critical | The independent authorization did not bind the selected official validation stress manifest. | Both freeze preparation and verification now bind its SHA-256. Metadata-only mode inspects exposure and checkpoint identities and cannot authorize evaluation. |
| High | The paired FRR runner required Linux Python and in-container iperf3, neither of which was present in the installed lab stack. Reachability was its convergence predicate. | Use the existing Windows project Python, the Debian WSL root transport and its sequenced UDP probe. Compare every installed OSPF route and Full neighbor to a separately calculated expectation twice before sending traffic. |
| High | Users could download a paired bundle, but no route or Studio control imported its receiver receipt. | Added a receipt review endpoint and file control. The backend binds both fingerprints, validates flow coverage and checks the goodput against packet and payload counters when raw receiver-window data is supplied. The UI displays matched counts and only scores packet-twin loss change when there is a compatible synthetic result. |
| High | The packet twin could generate a packet at an exact window boundary or drop a packet at an equal-time service boundary because of float rounding. | Count using configured decimal values and make event service ties tolerant to floating-point rounding. Independently calculated fixtures cover the boundary, two-hop propagation and transmission, alternative-route behavior and repeatability. |
| High | Guided analysis enumerated all equal-cost routes in the browser, including exponentially many routes on some valid graphs. | Compute load over the full shortest-path DAG with exact path counts and cap the displayed preview. The 18-layer fixture checks 262,144 equal-cost paths and the exact link shares. |
| Medium | One-way practice capacity or cost controls could add a reverse connection, and the combined GNNet coverage omitted newly active unscored flows. | Preserve direction when editing, expose directional capacity where both directions exist, and classify omissions over the union of active flows. |
| Medium | Browser tests still targeted the previous masthead and the review branch removed the local progress panel. | Use the current Designer and workflow controls in browser tests. About retains live checkpoint details behind a disclosure. |
| Medium | The Experiment History screen exposes raw GNNet run data. The custom packet-twin and imported FRR results are tied to the open configuration and local receipt. | Structured history and automatic persistence of custom evidence are product follow-ups. |
| Medium | The existing five-router containers were present after Debian started, but the legacy R1 reported an empty OSPF neighbor table. | Keep historical evidence separate from current readiness. The new isolated paired runner verified its own topologies. The pre-existing topology needs a separate recovery window before another live use. |
| Low | The production entry bundle exceeds Vite's default size warning. | The production build succeeds. Further chunk splitting needs its own loading-performance check. |

## Seven acceptance gates

| Gate | Status | Evidence and limit |
| --- | --- | --- |
| 1. Combined-change GNN | Executed with existing checkpoints | GraphSAGE, ChebNet, ResGatedGCN and GraphTransformer gave finite matched predictions at 25 and 50 routers. The 25-router combined capacity, traffic and link-failure pair reproduced exactly for all 600 flows. Router failure scored 552 and abstained for 48. The 50-router traffic change scored 2,450. A low-memory refusal was exercised. Intervention accuracy remains unqualified. |
| 2. Unseen networks | Exploratory execution only | The imported synthetic 25-router example scored six matched flows from each model with a `6 × 25 × 18` feature tensor. Unsupported size was rejected. This establishes adapter execution, with held-out topology accuracy and cross-domain unit calibration pending. |
| 3. Virtual packet twin | Verified for bounded UDP fixtures | Conservation, finite queues, exact serialization and propagation on simple paths, overloaded links, disconnection, combined changes, deterministic rerun and packet/event budgets. These are synthetic calculations. |
| 4. FRRouting | Executed for a bounded paired trial | Six then four Full directed adjacencies, six successful loopback probes per side, exact route and next-hop parity twice before traffic, and verified cleanup. The prior five-container lab retained the same container IDs. This is a pair of clean deployments, with in-place restoration evidence separate in the earlier intervention reports. |
| 5. Automated verification | Verified for supported evidence | GNNet observed baseline and forecasts share the scenario identity. Paired FRR receipt import checks both design fingerprints, matched datagrams and receive-window goodput. Only loss fraction is scored across the synthetic packet twin and the compatible FRR trial. GNN-to-FRR performance accuracy and absolute delay comparisons remain unsupported. |
| 6. Independent evaluation | Blocked pending owner approval | The metadata-only audit checked two seeds, four matched completed tiers, eight selected snapshots, the locked protocol and stress manifest. No reserved cohort appeared in either visit ledger. Historical parity-test access is recorded. Independent development requires an approved training decision and freeze. Official labelled test requires a second freeze. |
| 7. End to end | Verified for the supported workflows | 109 backend tests passed with one CUDA-only skip. The production build passed. The 28 browser regressions passed in 48.3 s and the added combined-change forecast with baseline reveal passed separately in 8.7 s. Browser tests covered the warehouse, blank-canvas creation, JSON import, eight edit modes, live checkpoint inference, packet simulation, actual FRR receipt import, persistence and errors. |

## Measured local FRR trial

The original triangle used a 1 Mb/s configured UDP offer and a direct R1→R3 link with OSPF cost 5. The proposal removed that link, reduced the forward R1→R2 cap from 10 to 2 Mb/s, and raised the offer to 4 Mb/s. R1→R3 used R2 via `10.64.0.2` at cost 20. Both used 1,000-byte UDP datagrams and a two-second injection window. The receiver accounting window was about three seconds on each side.

| Observation | Baseline | Proposed |
| --- | ---: | ---: |
| Sender datagrams | 250 | 1,000 |
| Receiver datagrams | 250 | 553 |
| Loss fraction | 0 | 0.447 |
| Receiver payload goodput (Mb/s) | 0.666366 | 1.474160 |

Goodput uses the complete receiver observation window, which includes the drain interval. The paired result measures the combined change on one topology. It provides no separate causal estimate for the cap, failure or increased offer. The run used Docker Engine 29.10.1 in Debian, Containerlab 0.83.0 and the existing `impacttwin/frr:1.0` image, SHA-256 `cee1ac55b74d3f328d7d6c66832fe74530a823a301cad4b902790dd400af898e`. Raw receipts, designs, bundle and preserved container ID listings are under `data/processed/recovery-20261215/`.

The foreground run took 159.0 seconds from the preflight container snapshot to the final receipt. The snapshot and receipt times were 22:41:08 and 22:43:47 IST. The Windows project environment supplied Python 3.11.6, CPU PyTorch 2.15.0, FastAPI 0.166.0, Node.js 23.11.0 and npm 10.9.2. Debian supplied the namespace UDP probe transport. No package installation was needed.

For the same pair, the packet twin estimated a 46.8 percentage-point increase in loss and FRR measured 44.7 points. The absolute change error was **2.1 percentage points over one matched flow**. The comparison measures the packet twin on this workload. The small FRR topology is outside the GNN training size.

The inference smoke ran in 17.57 s and peaked at 307,908,608 bytes. The original browser attempt found two stale navigation selectors, including a mobile label hidden by CSS. The final browser pass reached both workflows. The initial production-build attempt after the ECMP change exposed recursive type inference errors. An explicit route-review return type resolved them. Logs are retained locally.

The earlier matched development report recorded core MAE of 0.018057 for ResGatedGCN delay, 0.003905 for GraphTransformer variance and 0.000332 for the configured-load loss baseline. These are development results in native units. The fresh campaign's reserved in-domain cohorts are disjoint by archive, which does not establish topology disjointness. The separate official larger-network stress cohort and official held-out test are still needed for generalization claims. [Development report and split audit](experiments/gnnet-campaign/model-readiness-20261213.md) · [Frozen cohort design](experiments/gnnet-campaign/final-protocol.md)

## Reproduction

Run from `D:\ImpactTwin` using the existing environment. Use a fresh output directory for each write.

```powershell
$py = './.venv/Scripts/python.exe'
$work = 'data/processed/recovery-20261215'
$env:GNNET_RESEARCH_MODEL_DIR = 'data/processed/gnnet-validation-20261213/registry-seed-20261212'
& $py scripts/verify_studio_inference.py --out "$work/inference-repeat.json"
& $py scripts/run_paired_frr.py "$work/paired-frr.zip" --distro Debian --out "$work/frr-repeat" --execute
$plan = 'docs/experiments/gnnet-campaign/final-protocol.json.gz'
$run = 'data/processed/gnnet-validation-20261213/restored'
& $py scripts/freeze_independent_evaluation.py --plan $plan --run $run --audit-only
```

For regression testing, use fresh disposable SQLite files. Set `DATABASE_URL` to a test database and `PYTHONPATH` to the existing portable DuckDB folder to include the warehouse tests. Run `./.venv/Scripts/python.exe -m pytest -q` from the repo root and `npm.cmd --prefix frontend run build`. For Chrome, seed a fresh SQLite index with `scripts/ingest_gnnet_demo.py --warehouse data/processed/gnnet-warehouse-20261214/warehouse-packed --database-url <test-db-url>`. Serve the API at 8021 and Vite at 5191 with `GNNET_WAREHOUSE_DIR`, `GNNET_RESEARCH_MODEL_DIR` and `GNNET_COMPARISON_RUN_DIR` set to the local paths above and in [the warehouse runbook](GNNET_WAREHOUSE.md). Set `VITE_API_BASE_URL=http://127.0.0.1:8021` and allow `http://127.0.0.1:5191` through `CORS_ORIGINS`.

From `frontend`, run the suite with `IMPACTTWIN_TEST_URL=http://127.0.0.1:5191/`, `IMPACTTWIN_TEST_API=http://127.0.0.1:8021`, `IMPACTTWIN_VERIFY_DATASET=1`, `IMPACTTWIN_VERIFY_LOCAL_MODELS=1`, `IMPACTTWIN_PAIRED_BASELINE=<absolute lab-baseline.json>` and `IMPACTTWIN_PAIRED_RECEIPT=<absolute outcomes.json>`.

```powershell
npx.cmd --no-install playwright test --workers=1 --timeout=25000 --output=../data/processed/recovery-20261215/browser-repeat --reporter=line
```

After the owner approves the training hold and independent-development evaluation, create a new freeze with `scripts/freeze_independent_evaluation.py --plan $plan --run $run --out <fresh-approved-freeze.json> --training-decision "<approved decision>" --approve-independent-development`. Check it with `scripts/evaluate_gnnet_comparison.py --plan $plan --run $run --freeze <approved-freeze.json> --verify-only`. The same command without `--verify-only` runs the approved independent development evaluation. The official labelled test has its own later approval and receipt.

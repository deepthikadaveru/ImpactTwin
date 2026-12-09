# Fixed-benchmark, three-seed GNNet CPU pilot (2026-12-09)

- Reviewed the previous scaling milestone, committed it as `551b50b`, and pushed with `git push origin HEAD:refs/heads/fix/research-validity-and-data-quality`. This pilot is local work on that base.
- The sampler ranks archives independently within each stratum by SHA-256 of the sampling seed and split-relative archive path. Increasing quota takes a longer prefix of that ranking. The same sampling seed fixes each selected archive's stable scenario and path ordering. An independent rerun of the nine-archive-per-training-size cohort reproduced all 648 records exactly inside the expanded cohort.
- Fixed train benchmark: seed `20261209`, 28 archives per train size and 12 paths from one stable scenario per archive, for 2,016 paths and 168 scenarios across six sizes and eight distinct graph adjacencies. Fixed validation benchmark: seed `20261211`, four archives per setting/size band and seven paths per scenario, for 252 paths and 36 scenarios across three settings, 22 distinct graph adjacencies, and node counts from 50 to 300. All three manifests matched exactly, including path IDs, feature and label digest for train `5f05221bba857e9ba0ed29bbea9b7f8f1fca4d8d40ff7bd8b7c63cb20a40c966` and validation `a0d9deaec55f420d2d886b5531c5b9e314126778f4cae9f04d2b93616e9e459a`. This rank-based sampler changes the prior pilot's validation cohort; compare only within this benchmark.
- With `OMP_NUM_THREADS=1` and `MKL_NUM_THREADS=1`, ran `.\.venv\Scripts\python.exe scripts/train_gnn.py --gnnet-root data --max-records 2016 --paths-per-scenario 12 --validation-paths-per-scenario 7 --train-archives-per-stratum 28 --validation-archives-per-stratum 4 --sampling-seed 20261209 --validation-seed 20261211 --compact-cache-dir <fresh cache dir> --epochs 10 --hidden 8 --seed <41,42,43> --out <models dir>`. The temporary wrapper `$env:TEMP\impacttwin-nested-276b5e45933b4dbdbb84a036c1bf5ee3\pilot.py` ran each seed sequentially with an eight-minute timeout, captured resources and verified record counts. Each run verified exact direct/compact equality before training. All GNNs used CPU with identical training sample, validation sample, epoch order within seed, AdamW and LR 0.001. Training seeds change initialization, dropout and epoch order together; sample seeds and records stay fixed. Mean and Random Forest used the same train and validation inputs and train-only scaler.

| Training seed | Wall s | CPU s | Peak working set bytes | Cache bytes | Models, manifests and reports bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 41 | 216.32 | 207.69 | 836,182,016 | 440,688 | 24,261,459 |
| 42 | 207.64 | 205.70 | 837,447,680 | 440,688 | 24,261,595 |
| 43 | 205.88 | 204.08 | 838,230,016 | 440,688 | 24,274,123 |

Validation scores across the three training seeds, mean ± sample SD. MAE and RMSE use GNNet simulator time units. Each GNN is scored at its minimum-validation-MSE checkpoint.

| Model | MAE | RMSE | R² | Best epochs (41, 42, 43) | Frozen train MSE, initial → checkpoint (seed means) |
| --- | ---: | ---: | ---: | --- | ---: |
| GraphSAGE | .1582 ± .0526 | .2649 ± .0678 | .4226 ± .2752 | 6, 1, 7 | .1779 → .0100 |
| ChebNet | .1241 ± .0336 | .2201 ± .0355 | .6114 ± .1246 | 10, 7, 1 | .2213 → .0119 |
| ResGatedGCN | .1080 ± .0175 | .2087 ± .0051 | .6566 ± .0167 | 5, 4, 10 | .0952 → .0098 |
| GraphTransformer | .0975 ± .0092 | .2166 ± .0446 | .6196 ± .1446 | 6, 7, 9 | .2805 → .0101 |
| Mean | .2215 ± .0000 | .3612 ± .0000 | −.0285 ± .0000 | — | — |
| Random Forest | .1939 ± .0005 | .3466 ± .0004 | .0531 ± .0023 | — | — |

Mean validation MSE by epoch (0 is before fitting). Per-seed curves are in each model report. Aggregate online training and validation curves with sample SD are in the temporary `learning_curves.csv`.

| Epoch | GraphSAGE | ChebNet | ResGatedGCN | GraphTransformer |
| ---: | ---: | ---: | ---: | ---: |
| 0 | .4559 | 1.1948 | .2107 | .3378 |
| 1 | .1080 | .0607 | .0775 | .0918 |
| 2 | .1282 | .1117 | .0925 | .0942 |
| 3 | .1099 | .1100 | .0945 | .0782 |
| 4 | .1803 | .1277 | .0746 | .0771 |
| 5 | .1352 | .0788 | .0608 | .0664 |
| 6 | .0953 | .0957 | .0763 | .0670 |
| 7 | .0815 | .0772 | .0632 | .0712 |
| 8 | .1373 | .0862 | .0711 | .0677 |
| 9 | .0970 | .0949 | .0650 | .0597 |
| 10 | .0929 | .0632 | .0653 | .0690 |

Mean validation RMSE ± sample SD by setting and topology size band, with 84 records per group. Exact node-count rows and MAE are in the temporary `validation_breakdown.csv`.

| Model | Setting 1 | Setting 2 | Setting 3 | <100 nodes | 100–199 nodes | 200+ nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GraphSAGE | .388 ± .064 | .079 ± .029 | .221 ± .128 | .081 ± .015 | .231 ± .043 | .388 ± .111 |
| ChebNet | .323 ± .028 | .072 ± .021 | .166 ± .123 | .059 ± .015 | .195 ± .024 | .322 ± .062 |
| ResGatedGCN | .351 ± .003 | .058 ± .012 | .062 ± .028 | .079 ± .015 | .188 ± .004 | .298 ± .010 |
| GraphTransformer | .370 ± .080 | .050 ± .003 | .030 ± .007 | .059 ± .005 | .188 ± .034 | .319 ± .072 |
| Mean | .600 ± .000 | .132 ± .000 | .120 ± .000 | .130 ± .000 | .324 ± .000 | .519 ± .000 |
| Random Forest | .550 ± .001 | .105 ± .001 | .216 ± .003 | .100 ± .000 | .356 ± .001 | .473 ± .001 |

- GraphSAGE mean online training MSE fell from .0361 at epoch 1 to .0097 at epoch 10. Final validation MSE exceeded each seed's best (.0903 vs .0762, .0795 vs .0369, .1090 vs .1066). Seed 42 showed a pronounced early gap, and the other seeds' optima occurred later. ChebNet varied even on fixed data: best epochs 10, 7 and 1, and setting 3 RMSE .166 ± .123 compared with setting 2 .072 ± .021. The maximum absolute scaled-Laplacian eigenvalue was 1.0000000000000029 across these graphs in float64. All sampled arcs had reverse arcs. This checks the implemented spectral scaling and adjacency support for the cohort; it does not establish the cause of variability.
- `.\.venv\Scripts\python.exe -m pytest -q` returned 30 passed and one existing Starlette/httpx deprecation warning in 6.32 s. `git diff --check` passed. Temporary `summarize.py` checked exact manifest equality across runs and generated both CSVs. Temporary `verify.py` checked the nested record subset and spectral bounds. No final test labels were opened and no full-scale training ran.
- Next: keep this validation fingerprint fixed, predefine an epoch/checkpoint policy for all four GNNs, and assess it across additional fixed sampling manifests or a separate calibration cohort. Report scenario-level variation given correlated paths, with particular attention to setting 3 and the largest graphs. The same benchmark chose checkpoints and yielded the metrics above, so these three seeds quantify development-run variation on fixed data rather than final evaluation uncertainty.

# Five-epoch multi-seed CPU scaling pilot (2026-12-09)

- Reviewed and committed the preceding seeded sampling/cache milestone as `b2405c9` and pushed it to `fix/research-validity-and-data-quality`. The scaling work is local on top of that base.
- Training drew 12 paths from one stable scenario per sampled archive, with seven archives per each of the six training sizes at 504 paths and nine per size at 648 paths. Validation used seed `20261211`, four archives per each of the nine setting/size bands, and seven paths per scenario (252 paths, 36 scenarios, 21 distinct labelled adjacencies, sizes 55–300). All runs used identical validation records (SHA-256 of sorted-key JSON `fa558abe2f73ad9125e10065d24111daae0d12d2eead21a55bda0cc42c48c198`). Each train sample covered eight distinct labelled adjacencies, with no overlap against the validation sample. Archive widening changes the draw and is not a nested path comparison.
- Commands from repository root used `OMP_NUM_THREADS=1` and `MKL_NUM_THREADS=1`. The timed wrapper was `$env:TEMP\impacttwin-cpu-scaling-36e1995c8f994c109ba9630846946c3d\pilot.py`. Invocations through `.\.venv\Scripts\python.exe` were `$runner launch 20261209 7 12 4 7`, `$runner launch 20261210 7 12 4 7`, and `$runner launch 20261209 9 12 4 7`, with a 180 s subprocess limit. The underlying command was `scripts/train_gnn.py --gnnet-root data --max-records <504 or 648> --paths-per-scenario 12 --validation-paths-per-scenario 7 --train-archives-per-stratum <7 or 9> --validation-archives-per-stratum 4 --validation-seed 20261211 --compact-cache-dir <fresh cache dir> --epochs 5 --hidden 8 --seed <training seed> --out <models dir>`. Model configuration used AdamW and LR 0.001. All four GNNs used the same epoch path order within each run. Baselines shared the train/validation records and train-only normalization.

| Seed | Train paths / scenarios | Wall s | CPU s | Peak working set bytes | Compact cache bytes | Models and reports bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261209 | 504 / 42 | 55.94 | 50.36 | 749,858,816 | 254,583 | 6,140,336 |
| 20261210 | 504 / 42 | 54.54 | 51.34 | 751,886,336 | 254,325 | 6,121,921 |
| 20261209 | 648 / 54 | 58.98 | 56.19 | 756,641,792 | 271,375 | 7,862,433 |

Validation MAE / RMSE / R². Error units are GNNet simulator time units.

| Model | 504, seed 20261209 | 504, seed 20261210 | 648, seed 20261209 |
| --- | --- | --- | --- |
| GraphSAGE | .185 / .382 / .167 | .156 / .348 / .309 | .147 / .352 / .293 |
| ChebNet | .141 / .300 / .485 | .255 / .434 / −.078 | .153 / .324 / .400 |
| ResGatedGCN | .174 / .362 / .252 | .148 / .382 / .168 | .187 / .371 / .216 |
| GraphTransformer | .107 / .312 / .445 | .175 / .410 / .040 | .138 / .364 / .243 |
| Mean | .211 / .429 / −.050 | .209 / .431 / −.059 | .210 / .430 / −.055 |
| Random Forest | .233 / .439 / −.103 | .225 / .419 / −.002 | .225 / .425 / −.031 |

Frozen training MSE, before training → validation-selected checkpoint, in the same three run columns.

| Model | 504, seed 20261209 | 504, seed 20261210 | 648, seed 20261209 |
| --- | --- | --- | --- |
| GraphSAGE | .17824 → .02241 | .02499 → .00704 | .16994 → .01373 |
| ChebNet | .11024 → .01436 | .02347 → .00379 | .10073 → .01210 |
| ResGatedGCN | .08029 → .01107 | .05528 → .00281 | .07676 → .01347 |
| GraphTransformer | .25340 → .00887 | .03315 → .00403 | .24279 → .00848 |

- All GNNs improved validation MSE versus their untrained states in each run. Full per-epoch online training and validation MSE are in the temporary model reports. Validation-selected training MSE fell about 72–97%. GraphSAGE peaked at epoch 1 in both 504-path runs despite continued training improvement. The larger run was slightly slower and showed mixed validation changes. Model ordering changed across seeds and metric choice. The seed affects both sample composition and initialization/epoch order. Validation was used for checkpoint selection and repeated comparisons; the scores are development results with correlated paths, not an independent final comparison.
- Topology audit: ran `.\.venv\Scripts\python.exe "$env:TEMP\impacttwin-cpu-scaling-36e1995c8f994c109ba9630846946c3d\topology_audit.py"` (23.45 s). Across graph-file inventories (12 train, 156 validation, 156 test, 156 test-with-labels), unique node-labelled directed adjacencies were 8, 27, 40, 40. Checked file hashes, node-labelled adjacency retaining edge multiplicity, and exact isomorphism for relabelled candidates with matching directed WL hashes. Found no shared topology between train, validation, and either test variant. The two test variants matched on all 40 distinct adjacencies and 144 unique file hashes. This is a graph-file inventory audit; it does not audit every archive's graph reference or scenario. No test archive or test label was opened by the scaling runs or topology audit.
- `.\.venv\Scripts\python.exe -m pytest -q` returned 30 passed and one existing Starlette/httpx deprecation warning in 5.05 s. `git diff --check` passed. The expanded sampler checked repeatability and refuses caps that would truncate stratum coverage. The earlier independent 120-path all-feature DataNet audit remains the numerical reference; this pilot verified direct/compact equality before fitting.
- Next: freeze nested scenario manifests before another scaling comparison so added scenarios can be separated from a changed draw. Separate sample seeds and initialization seeds, include a third seed, and report errors by topology size and setting with scenario-level variation. Use the measured 648-path run as the resource baseline and retain explicit caps and a process timeout. Keep labelled test isolated until the evaluation design is frozen.

# Seeded GNNet sampling, compact equivalence and CPU pilot (2026-12-09)

- The preceding verified milestone was reviewed, committed as `2798bcc` and pushed with `git push origin HEAD:refs/heads/fix/research-validity-and-data-quality`. New work builds on that commit.
- Seed `20261209` chooses one archive per train size and one per validation setting and size band (<100, 100–199, 200+), one stable scenario per archive, and eight eligible paths per scenario in seeded order. Training scenario sizes were 25, 30, 35, 40, 45 and 50; validation had nine scenarios at 70–300 nodes across the three settings. Exact selection was independently regenerated from the same seed. The design provides coverage across these strata, with equal path counts per scenario, and is not a dataset-proportional estimate.
- With `OMP_NUM_THREADS=1` and `MKL_NUM_THREADS=1`, ran `scripts/train_gnn.py --gnnet-root data --max-records 72 --paths-per-scenario 8 --compact-cache-dir $pilot/cache --epochs 1 --hidden 8 --seed 20261209 --out $pilot/models` via `runpy.run_path` in `.\.venv\Scripts\python.exe -` to measure process resources. `$pilot` was `$env:TEMP\impacttwin-representative-c73545a16a1e4a958dc1892021572682`. The cache reconstructed all 120 direct-read records exactly before training. All four GNNs and both baselines completed, fitting 48 official train paths and scoring 72 validation paths; zero test paths. The run, including cache creation and equality checks, took 12.50 s wall and 10.89 s process CPU, peaked at 598,237,184 bytes Windows working set, wrote 66,686 cache bytes and 723,145 model/report bytes.
- A separate inline Python audit loaded the pinned DataNet reader from `$env:TEMP\impacttwin-datanetAPI-challenge2021.py` with `runpy.run_path`, read the 15 selected raw scenario rows, and independently decoded routing, traffic and performance with the official reader. All 120 paths matched graph edges, routes, labels, and all 18 features per node (relative tolerance 1e-6, absolute tolerance 1e-7). Configured offered load was independently aggregated from DataNet flow parameters and routes. Audit wall time was 18.57 s. This augments the earlier 2,000-path official-reader smoke comparison. Exhaustive archive coverage, real GNNet samples with bandwidth overrides or non-OK status, additional real-data traffic distributions, topology overlap across the full splits, and simulator-to-lab transfer remain unverified. Bandwidth overrides and non-OK handling have synthetic regression coverage.
- `.\.venv\Scripts\python.exe -m pytest -q` returned 30 passed, one existing Starlette/httpx deprecation warning, in 7.99 s. The archive regression also checks repeatable sampling and compact round-trip equivalence. `git diff --check` passed.
- Next: review the sampled loader and use multiple fixed seeds with wider topology coverage within a measured laptop budget. Add independent evaluation only once the design is frozen. Pilot scores use the same validation set as checkpoint selection and are not final comparisons. No full-scale training or evaluation of labelled test was run.

# Official GNNet split training pilot (2026-12-09)

- Preservation review covered the parser, training CLI and trainer, regressions, and this handover. Independent DataNet comparison covers the 2,000 saved smoke paths and the fields listed below. Full numerical coverage, actual bandwidth-override archives, and simulator-to-lab transfer remain unverified.
- Base `a4163e9b54874058eeb7f987cf8f43534a86b43a`. `git fetch origin` succeeded; `git rev-list --left-right --count HEAD...origin/fix/research-validity-and-data-quality` returned `0 0`.
- `scripts/train_gnn.py` now accepts `--gnnet-root` with a required positive per-split `--max-records`. It streams capped enriched records from official train and validation archives. The trainer keeps these partitions intact, fits feature statistics on train, and reports validation scores with zero test records. Generic JSONL retains topology-group splitting and held-out test scoring.
- With `OMP_NUM_THREADS=1` and `MKL_NUM_THREADS=1`, `.\.venv\Scripts\python.exe scripts/train_gnn.py --gnnet-root data --max-records 16 --epochs 1 --hidden 8 --seed 20261209 --out $pilotDir` completed in 10.17 s. `$pilotDir` was `$env:TEMP\impacttwin-gnnet-pilot-23c69e136e504f06a1d83d5a9d977712`. All four GNNs ran on CPU, and both baselines completed. Six reports contained finite MAE/RMSE with 16 fit, 16 validation and zero test records. A read-only Python check independently recomputed train means and standard deviations and matched them exactly against all four checkpoints.
- `.\.venv\Scripts\python.exe -m pytest -q` returned 30 passed and the existing Starlette/httpx deprecation warning in 6.23 s. A separate inline Python smoke run passed eight synthetic rows with distinct topology IDs through `load_jsonl` and `compare_models` for one epoch, confirming that all six legacy reports scored two held-out test records. `git diff --check` passed.
- The pilot streams then materializes only the capped records and uses first-in-order archive paths. The seed controls training, not scenario selection. Validation is reused for GNN checkpoint selection, so the pilot scores are plumbing checks rather than research results. Next: add seeded scenario sampling and a bounded compact data-only reader checked against direct archive inputs, then run a representative CPU pilot before any final test evaluation.

# Bounded GNNet storage benchmark (2026-12-09)

- Base `a4163e9b54874058eeb7f987cf8f43534a86b43a`. `git fetch origin` succeeded and `git rev-list --left-right --count HEAD...origin/fix/research-validity-and-data-quality` returned `0 0`.
- From the repository root, ran `.\.venv\Scripts\python.exe "$env:TEMP\impacttwin-storage-1bedb12f54ec4e71ae215cbeead4b4a2\benchmark.py" <mode>` for training and `.\.venv\Scripts\python.exe "$env:TEMP\impacttwin-storage-validation-445a077796b54265bbdd8358108447b9\benchmark.py" <mode>` for validation, in mode order `direct`, `hybrid`, `build`, `compact`. Scripts and caches are temporary. Each read mode ran three passes in a separate process. Seed `20261209`; one sorted-list random archive for each training node count (25, 30, 35, 40, 45, 50) and each validation setting (190, 90, 90 nodes); two seeded scenario rows per archive and first 128 eligible paths per row.
- The direct mode decoded archives and static assets each pass. Hybrid kept graph/routing data in memory. Compact stored parsed scenario data per archive and materialized the same enriched inputs on demand. Each mode emitted 1,536 train paths and 768 validation paths per pass. SHA-256 digests matched across all modes and passes, over scenario IDs, edges, path routes/endpoints, features and labels. Train digest `01e6f4c8088272cd50781ceaee9447eae89918c88f494f7511b702f64838b1d2`; validation digest `4ba0e8e705c88d7d073ff6ad70ce5c8f7c511ccffa962b662008781775369127`.
- Train read wall times in seconds, in pass order: direct 1.175/0.673/0.676, hybrid 0.656/0.475/0.481, compact 0.365/0.171/0.124. Peak working sets respectively 241,639,424, 241,897,472 and 221,102,080 bytes. Compact build took 0.532 s, peaked at 237,621,248 bytes, and wrote 1,027,830 file bytes.
- Validation read wall times in seconds: direct 1.580/1.277/1.299, hybrid 1.303/0.842/0.805, compact 0.490/0.383/0.357. Peak working sets respectively 306,589,696, 309,051,392 and 245,743,616 bytes. Compact build took 1.167 s, peaked at 298,389,504 bytes, and wrote 6,199,120 file bytes. Direct and hybrid added zero disk cache bytes.
- Peak working set is whole-process Windows memory including imports. Mode order was fixed and the OS file cache was not cleared. Results cover a single bounded run with a trusted local pickle prototype; they do not establish full-dataset memory, disk or training throughput. No production loader changes or training in this milestone. Next: pilot a bounded, split-aware reader with direct archives as the reference, use a data-only cache format for compact loading, and verify equivalence before a short CPU training run.

# GNNet scenario filtering and bandwidth overrides (2026-12-09)

- Base `a4163e9b54874058eeb7f987cf8f43534a86b43a`. `git fetch origin` succeeded and `git rev-list --left-right --count HEAD...origin/fix/research-validity-and-data-quality` returned `0 0`.
- Before the fix, `.\.venv\Scripts\python.exe -m pytest -q backend/tests/test_gnnet_parser.py -k scenario_status_and_bandwidth_override --tb=line` returned 1 failed, 15 deselected in 3.45 s. The converter emitted the failed scenario's label.
- After the fix, `.\.venv\Scripts\python.exe -m pytest -q` returned 30 passed, one existing Starlette/httpx deprecation warning, in 9.18 s. The three-scenario fixture verifies that filtering preserves row alignment and that a link override changes the capacity and load ratio from 100 and 0.4 to 50 and 0.8 for its scenario only.
- A read-only PowerShell here-string piped to `.\.venv\Scripts\python.exe -` compared `iter_gnnet_records("data", split, 500, capacity)` with the eight saved smoke files using strict zip and dictionary equality. All 4,000 records matched. This real-data check covers compatibility on the sampled archives; the fixture covers the two edge cases absent from the seeded sample.
- Next: benchmark direct archive access and compact or hybrid storage on a bounded seeded sample. Record wall time, peak memory, and disk bytes before choosing the training input representation. Full archive validation and simulator-to-lab transfer remain unverified.

# GNNet traffic parser regression (2026-12-09)

- Base `a4163e9b54874058eeb7f987cf8f43534a86b43a`. `git fetch origin` succeeded and `git rev-list --left-right --count HEAD...origin/fix/research-validity-and-data-quality` returned `0 0`.
- Before the parser edit, `.\.venv\Scripts\python.exe -m pytest -q backend/tests/test_gnnet_parser.py -k 'malformed_active or packet_size_follows' --tb=line` returned 6 failed, 6 deselected in 2.94 s. Five examples were silently accepted and the deterministic fixture read 300 instead of its configured mean packet size of 1000.
- The parser now uses the DataNet time-distribution offsets and reports malformed model inputs or unsupported flow layouts with archive, scenario, and matrix index. The explicit inactive marker still maps to zero demand.
- After the edit and three additional unsupported-input regression cases, `.\.venv\Scripts\python.exe -m pytest -q` returned 29 passed, one Starlette/httpx deprecation warning, in 6.66 s. A read-only PowerShell here-string piped to `.\.venv\Scripts\python.exe -` compared `iter_gnnet_records("data", split, 500, capacity)` with each existing JSONL using strict zip and per-record dictionary equality. All 4,000 basic and enriched records matched exactly across the eight files. `git diff --check` passed.
- Next: verify and address the reference reader's handling of non-OK scenario statuses and scenario-specific bandwidth overrides before the storage benchmark. The prior seeded real-data sample contained only OK statuses and three-column scenario references.

# Seeded GNNet pairing and mask audit (2026-12-09)

- `git fetch origin` and `git pull --ff-only origin fix/research-validity-and-data-quality` advanced the branch from `dac45b5` to `a4163e9b54874058eeb7f987cf8f43534a86b43a`. The incoming commit changed only `AGENTS.md`. The local smoke-verification notes were preserved.
- Two read-only PowerShell here-strings piped to `.\.venv\Scripts\python.exe -` used `Path.rglob("results_*.tar.gz")`, `random.Random(20261209)`, and `tarfile.open`. Inventory matched all 156 archive keys across test and test-with-labels by setting, node-count directory, and filename. Sampled three matched archive keys from each setting using `rng.sample(sorted(keys_for_setting), 3)`, then three archives each from sorted train and validation inventories using the same generator. For the nine test pairs, all 90 ordered scenario references, SHA-256 traffic hashes, and referenced graph and routing file bytes matched.
- Across every scenario in the selected archives, read the third semicolon-separated stability field and inspected traffic and simulation results in aligned row-major order. All sampled statuses were `OK` (75 train, 30 validation, 90 per test variant), and all active entries used time distribution 0. Positive packet counts and nonnegative delays held for all sampled active labelled paths: 83,750 train, 393,611 validation, and 1,638,341 test-with-labels. The corresponding 1,638,341 active inference-only paths had positive packet counts and negative delay sentinels. All 195 distinct sampled scenario references had three columns.
- Scope: matching keys cover the two test inventories; exact contents and masks were checked only for the sampled archives. No archive was extracted to disk, and no application code, dataset or model was changed. Next: add a regression for malformed active traffic being silently treated as inactive, then decide explicit handling for unsupported records and non-OK scenario statuses before storage benchmarking.

# Local verification milestone (2026-12-09)

- Base `dac45b5af6106ecad661aa79412df914c9c70748` on `fix/research-validity-and-data-quality`. `git fetch origin` succeeded with workspace approval. `git rev-list --left-right --count HEAD...origin/fix/research-validity-and-data-quality` returned `0 0`.
- `.\.venv\Scripts\python.exe -m pytest -q` returned 20 passed, one Starlette/httpx deprecation warning, in 6.89 s.
- Read-only JSONL audit via `@'…'@ | .\.venv\Scripts\python.exe -` checked 500 unique sample IDs per split, 18 finite values per node, route endpoints and graph hops, route position, positive bottlenecks, nonnegative load ratios, and exact equality with each corresponding basic export after removing the ten extra features. All 2,000 records passed. The 500 test labels were null and the 1,500 other labels were finite and nonnegative.
- Downloaded the [challenge2021 DataNet reader](https://raw.githubusercontent.com/BNN-UPC/datanetAPI/challenge2021/datanetAPI.py) with `Invoke-WebRequest -UseBasicParsing` to `$env:TEMP\impacttwin-datanetAPI-challenge2021.py`. `Get-FileHash` returned SHA-256 `7FE012351FCD44250EE23AE1C6A24B65243B612DF97CD4A4DE52B1ABAED3FC40`. The inline Python audit loaded it with `runpy.run_path`, restricted each reader to its first sorted archive, and matched scenarios by simulation ID. All 2,000 smoke paths matched on routing, EqLambda, average packet size, delay where labelled, and independently recomputed path bottlenecks and maximum EqLambda-to-bandwidth ratios (relative tolerance 1e-6 for float32 features).
- A second inline reference audit read the first scenario from the first, middle, and last sorted archives per split. Across those 12 scenarios, all inspected active entries used time distribution 0, and the packet-size offset matched the official reader. This bounded sample does not establish full archive coverage. The smoke audit checks the configured offered-load calculation, not measured utilization.
- Next: check broader scenario coverage, test/labelled-test pairing, status masks and handling of malformed or unsupported input before benchmarking storage. Confirmed format risks include distribution-dependent packet-size offsets and the reference reader's optional fourth-column bandwidth overrides. The sampled scenario references had three columns. No parser changes, full conversion, or training were performed.

# Status at handover (2026-12-09)
Branch fix/research-validity-and-data-quality. Last known application commits 98bf299 (optional capacity features), 8551176 (tests), preceded by 479a8ee (test correction), ef5a106 (parser), d02c858 (regression tests), 90f11fb (GNN correction), 6f6ee88 (training split/baselines). Check actual git log and working tree; do not overwrite divergent local changes.
## Verified by user's local terminal
- Original main 15 tests passed; feature branch at 479a8ee: 18 passed, one nonblocking Starlette/httpx warning, 6.46s.
- Real-data basic parser: 500 records each train, validation, test-with-labels and test. All 2000 correct route endpoints; 8 features; 1500 labels and 500 null test labels. Train 25 nodes one topology; other samples 100 nodes two topologies each. Train delay min .028985 max .416495 mean .152195054; validation min .487725 max 3.05217 mean .95763797; labelled test min .094257 max .583608 mean .257142858. First samples only, not representative. Files total 15,151,570 bytes.
- Latest VS Code screenshot shows enriched_*.jsonl files, but contents, successful conversion and 20-test result are NOT verified. Inspect local outputs instead of assuming success.
## Pending / immediate next task
1. Read handover docs and local CLAUDE.md if present. Audit git status, branch, log, Python and datasets. No code edits initially.
2. Run .venv\Scripts\python.exe -m pytest -q (expected 20, not verified).
3. Validate existing enriched files: 500 each, 18 finite features, labels/nulls, route endpoints, bottleneck and load ratios, identical basic fields vs smoke files where matching sample IDs. Re-run capped conversion only if needed: python scripts/prepare_gnnet.py --root data --split train --out data/processed/enriched_train.jsonl --max-records 500 --capacity-features (repeat other splits). Report actual errors.
4. Independently compare official DataNet reader against same raw scenarios, especially EqLambda, average packet size (distribution-dependent offsets), bandwidth units, mean delay, active flows and masks. Current parser may silently coerce malformed traffic to zero; investigate before claiming correctness. Parallel links intentionally rejected in enriched mode because routes identify nodes only. Check eight-feature code/test dimension against actual runtime if inconsistent.
5. Propose minimal corrections and benchmark storage only after numerical verification. Do not start full conversion or training.
## Not verified
Full archive coverage, test/test-with-labels scenario correspondence, official reader numerical comparison, capacity feature real-data correctness, compact storage, official-split training, accuracy, FRR deployment and change-impact prediction. No main merge or PR authorized.

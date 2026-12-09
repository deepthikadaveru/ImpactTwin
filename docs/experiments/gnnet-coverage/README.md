# GNNet 2021 training coverage

This census covers the entire local official **training** inventory identified by SHA-256 `6bc614df25062e48ee0460a4bed06eaaf1816adacc627dedeef9395cdeb7de88` over ordered relative archive names and byte sizes. It is an inventory fingerprint, with no claim of alignment to a separately published checksum. No validation or test archives were opened by the census or sampling comparison.

## Census results

| Size | Eligible scenarios | Eligible paths |
| ---: | ---: | ---: |
| 25 | 20,000 | 12,000,000 |
| 30 | 20,000 | 17,400,000 |
| 35 | 20,000 | 23,800,000 |
| 40 | 20,000 | 31,200,000 |
| 45 | 20,000 | 39,600,000 |
| 50 | 20,000 | 49,000,000 |
| **Total** | **120,000** | **173,000,000** |

All 120,000 scenarios had status `OK`, at least one eligible path, and no scenario-specific bandwidth override. All 173 million active non-self paths had eligible simulator labels. The inventory contains 12 referenced graph files with eight distinct node-labelled directed adjacencies, and 612 routing filenames with 408 distinct normalized routeset fingerprints or topology–routing pairs. The counts describe content under the recorded fingerprints. All eligible flows had Poisson arrival code 0 and binomial packet-size code 2. The configured mean packet size was 1,000 everywhere.

| Measurement | Observed range or tail |
| --- | --- |
| Scenario traffic intensity | 400.052–1,999.99 archive units |
| Configured per-path equivalent rate | 40.0337–1,999.52 archive units |
| Link capacity and path bottleneck | 10,000–100,000 archived capacity units |
| Hops | 1–6. Exact counts by length: 22,200,000; 69,840,000; 66,900,000; 13,260,000; 780,000; 20,000 |
| Path maximum configured offered-load ratio | 0.001690–2.267106. 17,444,063 paths (10.08%) reached 0.8; 3,418,859 (1.98%) reached 1.0 |
| Directed link–scenario load tail | 139,375 observations reached 1.0; 31,915 scenarios contained at least one such link |
| Mean per-packet delay labels | 0.009024–6.05995 simulator time units |

The offered-load calculation sums configured demand from active routes, including any active rows omitted from the delay training set; it does not use measured utilization. Six-hop paths account for about 0.012% of the population. A sample that estimates aggregate error can easily under-represent that length without an explicit support check.

### Runtime and reproduction

The 72-archive pilot read 1,800 scenarios and 2.595 million paths. The original one-worker scan took 45.68 wall seconds and 41.23 CPU seconds. Profiling six archives showed that compiling cold route layouts dominated that slice. With cached route layouts, locality-preserving size shards and four workers, the same 72 archives took 8.35 wall seconds and 17.38 summed worker CPU seconds. The full 4,800-archive scan read a 7,381,063,556-byte compressed inventory in 315.78 wall seconds and 1,106.08 summed worker CPU seconds. The largest observed individual working-set peak was 258,707,456 bytes. This is a per-worker measurement. The full compressed scenario manifest is 5,538,257 bytes. No archive was extracted to disk and no path-level dataset was exported.

```powershell
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.\.venv\Scripts\python.exe scripts/audit_gnnet.py --archives-per-size 12 --seed 20261209 --workers 4 --report <benchmark.json> --manifest <benchmark.jsonl.gz> --max-wall-seconds 120
.\.venv\Scripts\python.exe scripts/audit_gnnet.py --full --workers 4 --report <train-audit.json> --manifest <train-scenarios.jsonl.gz> --max-wall-seconds 1200
```

[Full statistical audit](train-audit.json) · [Optimized bounded benchmark](audit-benchmark.json). The regenerated scenario manifest's uncompressed SHA-256 is `471036df51e49dfa66ebe5bc2ea44f39db441065fbe622f9dbd0d039309b294b`. The local copy lives at `data/processed/gnnet-train-scenarios.jsonl.gz` under an ignored data directory. Forty-eight sampled paths spanning all six sizes matched the existing converter on equivalent rate, packet size, path length, bottleneck, load ratio and label. The earlier official-reader checks remain the independent reference for these format and unit assumptions.

## Nested sampling analysis

The selection manifest is reproducible from the full audit. All budgets are prefixes of the largest list for the same method and seed. This stage used two seeds and equal-budget comparisons, plus explicit measurement of the number of routes and observed combinations. [Sampling manifest](sampling-manifest.json.gz)

```powershell
.\.venv\Scripts\python.exe scripts/sample_gnnet_coverage.py --audit docs/experiments/gnnet-coverage/train-audit.json --scenarios data/processed/gnnet-train-scenarios.jsonl.gz --budgets 432 648 4896 --seeds 20261209 20261213 --out <sampling-manifest.json.gz>
```

Scenario intensity cut points were 794.633, 1,195.92 and 1,591.43. Mean path-length cuts were 2.290, 2.359 and 2.509 hops, and the min-capacity quartiles did not create a separate scenario bin. Path-hop cuts were 1.5 and 2.5, equivalent-rate cuts were 304.44, 558.34 and 861.08, and bottleneck cuts were 23,170.48 and 38,967.94 in configured units, using lower edges of measured quantile bins. Physical-load thresholds were 0.5, 0.8 and 1.0. The comparison took 193.98 wall seconds and reopened 4,157 train archives across the six maximum cohorts, reading only selected scenario rows for feature materialization.

Means across the two sampling seeds. Joint cells use exact hops, topology size and offered-load band. There are 112 observed cells, including 41 with less than 0.1% training prevalence. Total variation is 0 for equal proportions and 1 for disjoint distributions.

| Budget | Method | Scenarios | Topology–routing pairs of 408 | Joint cells | Rare cells | Paths at load ≥1 | Joint total variation |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 432 | Uniform paths | 431 | 250.5 | 65 | 7.5 | 8 | .144 |
| 432 | Seeded | 36 | 34 | 62 | 7 | 6 | .279 |
| 432 | Coverage-first | 36 | 36 | 54.5 | 5 | 1.5 | .448 |
| 648 | Uniform paths | 645.5 | 303 | 74.5 | 10 | 16 | .117 |
| 648 | Seeded | 54 | 50.5 | 69 | 10 | 8.5 | .243 |
| 648 | Coverage-first | 54 | 54 | 59 | 6.5 | 3.5 | .432 |
| 4,896 | Uniform paths | 4,779 | 408 | 100.5 | 29.5 | 102.5 | .040 |
| 4,896 | Seeded | 408 | 249.5 | 100 | 29 | 90 | .198 |
| 4,896 | Coverage-first | 408 | 408 | 81 | 15.5 | 52 | .397 |

**Coverage-first reaches the routing floor and still misses much of the distribution.** At 4,896 paths, it selected 408 scenarios with 12 paths each and reached every topology–routing pair in both seeds. Uniform paths reached every pair too by spreading draws over about 4,779 scenarios. At the same budget, coverage-first saw 81 joint cells, compared with about 100 for the other strategies. Its selected scenario-cell proportions had total variation .963 against the training scenario population. Prioritizing rare cells inside individual routing configurations did not preserve globally rare cells or the high-load tail. This is a useful negative result. The current policy stays an experimental comparison, with uniform paths as the stronger distribution-coverage reference. A revised design should allocate by population-proportional joint strata, then add explicit route and globally rare/congested floors and measure the distortion introduced by those floors.

## Matched model comparison

All six arms ran four epochs at 648 training paths on CPU. Each sampling seed (20261209 and 20261213) had a uniform-path, existing seeded and coverage-first arm. The initialization seed was 41 and the order/dropout seed was 20261212 throughout. The four GNNs, mean and route-aware forest used identical records within an arm, with a train-only scaler fitted separately to each arm. All six used the same 252-path official validation fingerprint `a0d9deaec55f420d2d886b5531c5b9e314126778f4cae9f04d2b93616e9e459a`. Exact training-path replay matched each sample manifest, and both seeded samples matched the pre-existing seeded loader's path sets. The validation fingerprint selected GNN checkpoints and supplied development scores. Only two sampling seeds and one initialization were used. There is no statistical ranking or final model choice.

Mean ± sample SD across the two sampling seeds, in simulator time units. Each cell is validation MAE / RMSE.

| Model | Uniform paths | Existing seeded | Coverage-first |
| --- | --- | --- | --- |
| GraphSAGE | .1614 ± .0246 / .2767 ± .0412 | .1592 ± .0060 / .2525 ± .0368 | .2019 ± .0522 / .3211 ± .0631 |
| ChebNet | .1695 ± .0098 / .3331 ± .0058 | .1502 ± .0126 / .3100 ± .0377 | .2117 ± .0054 / .3358 ± .0060 |
| ResGatedGCN | .1095 ± .0128 / .2467 ± .0287 | .1151 ± .0033 / .2399 ± .0101 | .1353 ± .0398 / .2755 ± .0200 |
| GraphTransformer | .1249 ± .0066 / .2794 ± .0137 | .1424 ± .0388 / .2691 ± .0036 | .1408 ± .0124 / .2618 ± .0014 |
| Mean | .2190 ± .0017 / .3624 ± .0008 | .2156 ± .0009 / .3642 ± .0005 | .2334 ± .0019 / .3575 ± .0004 |
| Route-aware forest | .1935 ± .0004 / .3578 ± .0079 | .1988 ± .0049 / .3581 ± .0075 | .2448 ± .0328 / .4307 ± .0860 |

The seeded reference had lower mean RMSE for GraphSAGE, ChebNet and ResGatedGCN in this small comparison. Coverage-first lowered mean GraphTransformer RMSE relative to the other methods, while its GraphTransformer MAE exceeded the uniform-path result. Its route-aware forest had p95 absolute error of 1.0700 ± .1703, versus .8769 ± .0164 for the uniform-path forest. Wider configuration coverage on one axis did not ensure better error across models.

ResGatedGCN and GraphTransformer had their worst supported setting, size and hop groups in setting 1, at 300 nodes, and at 13 hops in every arm. The 13-hop group had 10 paths from three scenarios. It extends beyond the training maximum of six hops. The fixed validation load-band counts were 140, 81, 26 and 5 paths, from 30, 22, eight and two scenarios respectively. The highest band (≥1.0) is reported with its counts and excluded from worst supported group ranking, which requires at least three distinct scenarios for grouped slices. Its two scenarios cannot support a high-load confidence claim.

All six arm files retain each epoch's training and validation MSE, overall R² and p95 and maximum absolute error, and scenario, exact size, setting, hops and load-band errors. Load bands 0, 1, 2 and 3 are below .5, .5 to below .8, .8 to below 1, and at least 1. Full arm resources were 94.40–112.71 wall seconds, 89.94–107.56 process CPU seconds, 760,020,992–773,992,448 bytes peak working set, and 8,430,319–9,060,703 bytes of cache plus model artifacts per arm. Methods ran concurrently within each sampling seed, so wall timings describe that schedule. Uniform paths took longer to materialize, consistent with reopening far more scenario archives. The generated models and caches are external.

[Matched protocol](model-comparison-protocol.json) · Seed 20261209 [uniform](model-comparison/s09-random.json), [seeded](model-comparison/s09-seeded.json), [coverage](model-comparison/s09-coverage.json) · Seed 20261213 [uniform](model-comparison/s13-random.json), [seeded](model-comparison/s13-seeded.json), [coverage](model-comparison/s13-coverage.json).

```powershell
.\.venv\Scripts\python.exe scripts/run_gnnet_robustness.py --protocol docs/experiments/gnnet-coverage/model-comparison-protocol.json --arm s09-random --work-dir <fresh-work-dir> --reports-dir <fresh-report-dir>
```

Use the arm names in the protocol for the remaining runs. A next sampling tier needs both topology–routing coverage and explicit global tail support, followed by a matched, scenario-aware validation comparison. The 4,896-path tier is a measured coverage audit here; it was not trained. The 648-path trial compares methods under a bounded budget and does not set a production dataset size.

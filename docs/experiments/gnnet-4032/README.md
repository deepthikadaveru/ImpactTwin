# GNNet 4,032-path robustness pilot

The [predefined protocol](../gnnet-4032-protocol.json) uses 4,032 training paths from 336 scenarios in each arm. Each of the six training sizes contributes 56 sampled archives, with one stable scenario and 12 eligible paths per archive. The 2,016 prior cohort-A path IDs are a strict subset of the expanded cohort A. The independently seeded cohorts share two scenario IDs. All arms used the same 252 validation records from 36 scenarios. The recorded validation fingerprint matches the prior fixed benchmark.

Arm A41 uses sampling seed 20261209 and initialization seed 41. B41 and B42 use sampling seed 20261213 and initialization seeds 41 and 42, respectively, and have identical training fingerprints. All arms use order and dropout seed 20261212. A41 to B41 isolates a cohort change at one initialization, while B41 to B42 isolates an initialization change on one cohort. This three-arm design estimates neither factor independently across a population of seeds.

All four GNNs shared AdamW, learning rate 0.001, hidden width 8, the same epoch path order within an arm, and a common checkpoint rule. The first validation MSE establishes the checkpoint. A later epoch must improve it by more than 0.000001 to replace it. Training stops after three epochs without that improvement once at least four epochs have run, with an eight-epoch ceiling. Reported validation errors use the selected checkpoint. The same benchmark selects and scores checkpoints, so these are development comparisons.

## Results

Errors are in GNNet simulator time units. Cells show mean ± sample SD across the three arms. Scenario macro RMSE averages the 36 individual scenario RMSEs in each arm before aggregating across arms. R² is dimensionless.

| Model | MAE | RMSE | R² | Scenario macro RMSE |
| --- | ---: | ---: | ---: | ---: |
| GraphSAGE | .1212 ± .0179 | .1840 ± .0201 | .7309 ± .0576 | .1364 ± .0178 |
| ChebNet | .1113 ± .0300 | .1735 ± .0393 | .7547 ± .1006 | .1257 ± .0297 |
| ResGatedGCN | .1077 ± .0220 | .2124 ± .0620 | .6242 ± .2150 | .1202 ± .0210 |
| GraphTransformer | .0884 ± .0251 | .1787 ± .0445 | .7378 ± .1340 | .0997 ± .0250 |
| Mean | .2193 ± .0013 | .3623 ± .0006 | −.0343 ± .0035 | .2311 ± .0013 |
| Route-aware Random Forest | .1816 ± .0032 | .3402 ± .0007 | .0880 ± .0037 | .1967 ± .0038 |

ResGatedGCN and GraphTransformer changed relative order across the fixed validation scenarios. GraphTransformer had lower scenario MAE on 30, 11 and 33 of 36 scenarios in A41, B41 and B42. ResGatedGCN had lower MAE on the remaining 6, 25 and 3. Their overall RMSEs changed from .279 and .148 in A41 to .203 and .230 in B41, then .156 and .158 in B42. Multiple worst scenarios were 300-node setting-1 graphs. ChebNet had the lowest mean overall RMSE across arms and GraphSAGE had the lowest GNN median inference time. Retain all four architectures.

The Random Forest used the same 18 normalized configuration features and train/validation records as the GNNs. Its 128 inputs retain the 36 original global mean/max values and add source and destination feature vectors, route-only mean/max, average absolute differences across edge endpoints, and graph sizes. The forest sees adjacency summaries, while GNNs see individual edges and can exchange messages. A regression test verifies that changing the label leaves the forest inputs identical. With the forest seed, 300 trees, and minimum leaf size held fixed, richer features improved MAE in both cohorts. Pooled-only → route-aware RMSE was .34390 → .34097 in A and .33812 → .33976 in B. Thus the richer baseline closes an input-information gap, with a mixed RMSE effect.

### Validation RMSE by group

Each setting and each topology-size band contains 84 paths. Exact node-count and scenario rows, including MAE and sample counts, are available in the arm reports.

| Model | Setting 1 | Setting 2 | Setting 3 | <100 nodes | 100–199 nodes | 200+ nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GraphSAGE | .244 ± .002 | .071 ± .014 | .188 ± .058 | .082 ± .021 | .166 ± .010 | .258 ± .041 |
| ChebNet | .215 ± .018 | .064 ± .018 | .190 ± .099 | .082 ± .007 | .156 ± .025 | .242 ± .071 |
| ResGatedGCN | .360 ± .110 | .051 ± .009 | .050 ± .012 | .072 ± .013 | .197 ± .050 | .301 ± .102 |
| GraphTransformer | .304 ± .075 | .045 ± .010 | .038 ± .018 | .063 ± .006 | .166 ± .026 | .253 ± .077 |
| Mean | .604 ± .002 | .127 ± .003 | .114 ± .003 | .128 ± .001 | .325 ± .001 | .521 ± .001 |
| Route-aware Random Forest | .553 ± .009 | .103 ± .005 | .175 ± .033 | .093 ± .003 | .342 ± .013 | .470 ± .009 |

### Learning curves and checkpoints

The entries for epochs 1–4 are mean online training MSE / mean validation MSE. All arms reached these four epochs. The arm reports preserve every additional epoch and the frozen training loss before fit and at the chosen checkpoint.

| Model | Epoch 1 | Epoch 2 | Epoch 3 | Epoch 4 | Best epochs A41/B41/B42 | Epochs run |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| GraphSAGE | .0183 / .0612 | .0095 / .0568 | .0081 / .0570 | .0082 / .0611 | 2 / 2 / 4 | 5 / 5 / 7 |
| ChebNet | .0168 / .0834 | .0098 / .0758 | .0089 / .0446 | .0090 / .0471 | 6 / 6 / 6 | 8 / 8 / 8 |
| ResGatedGCN | .0204 / .0571 | .0094 / .0516 | .0091 / .0579 | .0088 / .0935 | 2 / 1 / 2 | 5 / 4 / 5 |
| GraphTransformer | .0218 / .0597 | .0116 / .0559 | .0099 / .0536 | .0103 / .0681 | 7 / 3 / 8 | 8 / 6 / 8 |

ResGatedGCN's mean validation MSE rose by epoch 4 as online fit loss fell. The common stopping rule retained its earlier checkpoints. GraphTransformer continued improving as late as epoch 8 in one arm. GraphSAGE still showed an early gap, while ChebNet consistently selected epoch 6 here despite substantial variation in setting 3. All four GNNs lowered frozen training MSE from initialization to the selected checkpoint.

## Inference and resources

Independent serial inference reloaded each saved model on one CPU thread, prepared normalized model inputs outside timing, warmed the model with eight calls, and timed all 252 single-path validation predictions. It excludes feature preparation, archive loading, and API or lab overhead. The table reports the mean per-arm percentiles with sample SD. [Serial latency data](serial-latency.json)

| Model | p50 ms | p95 ms |
| --- | ---: | ---: |
| GraphSAGE | .174 ± .006 | .420 ± .255 |
| ChebNet | .271 ± .008 | .522 ± .039 |
| ResGatedGCN | .431 ± .010 | .812 ± .047 |
| GraphTransformer | .982 ± .044 | 2.335 ± .049 |
| Mean constant return | .0001 ± .0000 | .0001 ± .0000 |
| Route-aware Random Forest | 11.309 ± .059 | 12.810 ± .532 |

| Arm | Wall counter s | Process CPU s | Peak working set bytes | Cache bytes | Model and report bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| A41, solo | 312.45 | 298.98 | 961,957,888 | 671,313 | 48,490,844 |
| B41, overlapping | 5,458.71 | 326.23 | 963,473,408 | 669,617 | 48,491,991 |
| B42, overlapping | 5,502.59 | 369.75 | 963,780,608 | 669,617 | 48,493,679 |

A41 cleared the predefined repeat gate of 1,536 MiB peak working set and 80 MiB generated files. B41 and B42 ran together after that gate cleared. Their reported wall counters exceeded the configured 600-second subprocess timeout even though both completed. The shared wall-time anomaly remains unexplained, so only the solo arm supplies a usable wall-time benchmark. The reported B-arm process CPU, per-process memory and measured file sizes are retained separately.

## Reproduction and evidence

Run from the repository root on Windows using the project environment. Choose fresh output folders; only compact evidence belongs in version control.

```powershell
.\.venv\Scripts\python.exe scripts/run_gnnet_robustness.py --arm a41 --work-dir <fresh-work-dir> --reports-dir <fresh-report-dir>
```

Use `b41` and `b42` for the other arms. [A41 report](a41.json) · [B41 report](b41.json) · [B42 report](b42.json). Each report includes scenario manifests, exact record fingerprints, actual CLI arguments, epoch curves, validation slices, and resource measurements. Compact cache and model binaries remain external. Neither inference evaluation nor training opened final test labels.

The 4,032-path stage completed. The anomalous B-arm wall readings and 299–370 process-CPU seconds per arm leave 8,000-path runtime unverified. Prioritize one measured change-and-restoration application slice next. Revisit a bounded 6,048-path stage under an independently checked wall timer only if broader training changes an evaluation or deployment decision.

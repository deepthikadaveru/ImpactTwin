# Roadmap and acceptance gates
1. Local audit and regression verification: clean/safe branch, actual dependency status, 20 expected tests and enriched smoke records checked.
2. Official DataNet numerical validation: same raw scenario and path, independently compare traffic, routes, capacities and labels; resolve distribution parsing, units, missing labels and parallel links. Regression tests for confirmed defects.
3. Capacity features: manually calculated shared-link tests, real-data finite values, no outcome leakage. Keep original baseline reproducible. Queue size and packet rate additions only if verified and useful.
4. Storage benchmark: compare direct archive reading, shared compact binary, hybrid cache on bounded representative sample. Record actual disk bytes, elapsed time, peak RAM; choose simplest workable option under proposed 2 GiB cache or request revised budget.
5. Training: official split-aware loaders, seeded representative scenario sampling, bounded batches, training-only normalization, early stopping, mean/RF and four GNNs with comparable features. Smoke train before longer runs; record hardware and resource costs.
6. Evaluation: validation tuning, held-out test once design frozen, topology/setting breakdown, MAE/RMSE/R²/positive MAPE, runtime, failure analysis. No invented metrics or forced claim that GNN wins.
7. Lab: verify WSL/Docker/Containerlab setup with approval; small FRR OSPF network, baseline/link or cost changes, repeated matched traffic tests and restoration, provenance. Reconcile metric units and domain shift.
8. End-to-end: integrate actual inference, predicted and measured deltas, dashboard, API and experiment controls. Regression and demo rehearsal, documentation, limitations. Consolidated PR review before any main merge.

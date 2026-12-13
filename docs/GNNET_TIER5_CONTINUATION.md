# Approved GNNet Tier 5 continuation

The approved window completes seed **20261214** only. It compares both seeds at the Tier 5 boundary using the existing shared gate. There is no Tier 6 authorization. The locked sampling plan, objective, precision, optimizer updates, batch size and evaluation partitions are unchanged.

## Inputs and exact launch

1. Upload [ImpactTwin-Kaggle-Tier5-Setup.zip](../data/processed/gnnet-tier5-only-20261213/ImpactTwin-Kaggle-Tier5-Setup.zip) as a **private Kaggle Dataset**. The local path is `D:\ImpactTwin\data\processed\gnnet-tier5-only-20261213\ImpactTwin-Kaggle-Tier5-Setup.zip`. It is 5,630,449 bytes with SHA-256 `620f2f93621aa3db31f8384a67616667666dda5e6a4284f6b74597fd62813fb4`. It contains the approved Kaggle export and the scoped source pinned to `2b218f76372510ff7c253242142279d742c6fe66`.
2. Import [ImpactTwin_GNNet_Tier5_Only.ipynb](../notebooks/ImpactTwin_GNNet_Tier5_Only.ipynb) as a new **private notebook**. Attach the setup Dataset and the previous private CPU acquisition notebook output with `gnnet-official/dataset-attestation.json`. The notebook checks that attestation and the train file inventory and verifies three permitted fitting archives by SHA-256.
3. Select **GPU T4 × 2** and set **Internet Off**. Leave `WINDOW_SECONDS = 21600`, `VERIFY_ONLY = False` and `CONTINUATION = None` for the first run. Choose **Save Version → Save & Run All**. The notebook uses one T4 for training. The saved CUDA execution identity is Tesla T4, capability 7.5, Python 3.13.16, PyTorch 2.11.0+cu130 and CUDA 13.0. A different execution identity stops before the worker launches. [Kaggle notebook execution and output limits](https://www.kaggle.com/docs/notebooks)
4. The committed output directory is `tier5-bounded-private-export`. For a partially completed window, attach that private output alongside both original inputs in a fresh session. The notebook auto-detects a single continuation. If more than one is mounted, set `CONTINUATION` to the intended export folder. The remaining budget is recalculated from the durable cursor.

The notebook runs the following commands from the pinned source. Substitute actual mounted paths if invoking the commands directly.

```bash
export PYTHONPATH="$PWD/backend"
python -u scripts/complete_gnnet_tier5.py --source "$APPROVED" --verify-only
python -u scripts/complete_gnnet_tier5.py --source "$APPROVED" --data "$DATA_ROOT" \
  --run /kaggle/working/tier5-bounded-run --out /kaggle/working/tier5-bounded-private-export --seconds 21600
python -u scripts/complete_gnnet_tier5.py --source "$APPROVED" \
  --verify-export /kaggle/working/tier5-bounded-private-export
```

## Audit and estimated quota

The local packaged runner checked all 69 approved receipt entries and restored both sets of weights, optimizer and scheduler states on CPU. It checked the CPU and saved CUDA RNG byte states without advancing the actual campaign.

| Seed | Saved zero-based stage/epoch/archive | Updates per architecture | Scheduler epoch | Progress SHA-256 |
| --- | --- | ---: | ---: | --- |
| 20261212, protected | `5/0/0` | 357,000 | 20 | `46c3ea5376bb44753c5b70e7bb0cc572a04a155d9cf0f1902b53e4d875bffdc6` |
| 20261214, active | `4/0/360` | 126,000 | 16 | `3d07fc0197b7e9ae210bd2a00eb9a8c86e32cc5bdee2fcf1670d26edce051aff` |

Tier 5 requires 2,400 archives per epoch for four epochs. The remaining 9,240 archive visits represent 231,000 scenario batches and 5,544,000 path presentations per architecture. The first 359 consecutive archive intervals for seed 20261214 averaged 1.487 seconds. Across 9,596 intervals from seed 20261212’s completed Tier 5, the mean was 1.574 seconds and the P90 was 2.016 seconds. Those rates imply about **3.8–4.0 hours**, or about **5.2 hours** at the peer’s observed P90 rate, before small setup and export overhead. Treat these as estimates. The window caps worker time at **six hours**. Check the remaining quota in Kaggle and allow up to 12 device-hours for conservative planning if the platform counts both allocated cards. Actual quota debit is account telemetry. [Kaggle GPU usage](https://www.kaggle.com/docs/efficient-gpu-usage)

The earlier two-archive CUDA probe measured 278.5 path presentations/s per architecture with one T4, 304.5 with pinned transfer, 351.7 with one prefetch worker and 317.7 with two prefetch workers plus pinning. The dual run measured 258.6 and 263.4 paths/s per architecture on the separate seeds. The archive-level training estimate is based on the real worker logs. The shorter probes did not prove identical optimizer and RNG trajectories, so this continuation retains the original FP32 execution and archive-by-archive writes. The supervisor excludes all locked calibration and independent evaluation archives from fitting. The labelled test is outside this run.

## Verify the output

- An ordinary pause yields `status = "archive_boundary_pause"` and a verified resume cursor. A cursor at the last archive with zero visits remaining may still need the last epoch’s validation. Resume that output through the same Tier 5 notebook.
- Completion yields `status = "matched_tier5_complete"`, target cursor `[5, 0, 0]`, **357,000 updates** and **8,568,000 path presentations per architecture** for each seed. The protected seed’s progress and selected artifacts must match the original hashes. The gate result is `shared_gate_would_advance`. A pass records scientific evidence and leaves `tier6_authorized = false`.
- To bring the result home, download the export to a new directory. From `D:\ImpactTwin`, verify it with `./.venv/Scripts/python.exe scripts/complete_gnnet_tier5.py --source data/processed/kaggle-final-export/impacttwin-train-private-export --verify-export <downloaded-export>` and `PYTHONPATH=backend`. Then use `prepare_gnnet_kaggle.py restore --source <downloaded-export> --out data/processed/gnnet-tier5-restored`. Point the local API at that restored directory with `GNNET_COMPARISON_RUN_DIR` to show the bounded receipt on the existing research dashboard. The original checkpoints and CPU serving registry retain their own identities.

The actual Kaggle continuation has not run as part of preparation. The existing development forecast remains available on CPU. Independent and official test execution require separately approved freeze records. [Development readiness and cohort controls](experiments/gnnet-campaign/model-readiness-20261213.md)

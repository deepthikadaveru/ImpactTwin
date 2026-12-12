# GNNet training on Kaggle

The notebook moves computation to Kaggle while keeping the local app, CPU inference and FRR lab available. Its code is pinned to `ac6585d8d12bacd317256ffbcde4bd84ea62ebd2`. The resume files use the existing [frozen protocol](experiments/gnnet-campaign/final-protocol.md). Their schema, selected weights, normalization, objective, cohorts and gate criteria carry forward. A runtime transition records the device, PyTorch version and archive cursor. CPU and CUDA use different random-number generators and can leave different floating-point trajectories.

## Local files

| File | Location |
| --- | --- |
| **Upload once as a private Kaggle Dataset** | `D:\ImpactTwin\data\processed\kaggle-migration\ImpactTwin-Kaggle-Setup-v2.zip` |
| Open as a private Kaggle Notebook | `D:\ImpactTwin\notebooks\ImpactTwin_GNNet_Kaggle_Training.ipynb` |
| Verified uncompressed resume bundle | `D:\ImpactTwin\data\processed\kaggle-migration\resume-v2` |
| Exact checksums, positions and CPU evidence | [Migration receipt](experiments/gnnet-campaign/kaggle-migration-receipt.json) |

The upload is 2,710,798 bytes. Its SHA-256 is `70da6b2187e88e8d2a2cfc0a9e841f2159417bc1bfae871d7ed1dd2060abe10c`. It contains the two seeds, protocol files, SHA-256 inventory, benchmark receipts and a scoped source archive. The official GNNet data stays in a separate acquisition output.

## 1. Upload the setup and import the notebook

1. In Kaggle, open **Datasets → New Dataset**, upload **ImpactTwin-Kaggle-Setup-v2.zip**, and set visibility to **Private**. Name it `impacttwin-gnnet-setup`. The attached Dataset should show `transfer-receipt.json`, both `seed-*` directories and `impacttwin-kaggle-code.bundle` at one directory level. If the uploader retains a single ZIP file, unzip this small setup ZIP locally and upload its contents to the same private Dataset.
2. In Kaggle Notebooks, import [ImpactTwin_GNNet_Kaggle_Training.ipynb](../notebooks/ImpactTwin_GNNet_Kaggle_Training.ipynb). Set notebook visibility to **Private**. Use **Add Input** to attach the setup Dataset. Section 2 auto-detects its source archive and validates the embedded commit. [Kaggle Datasets](https://www.kaggle.com/docs/datasets) · [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks)

## 2. Acquire and verify GNNet on CPU

1. Set **Accelerator → None**, enable **Internet**, leave `PHASE = "acquire"` in section 1, and use **Save Version → Save & Run All**. Only sections 1–4 do work in this phase. The notebook retrieves official train and validation, verifies each publisher MD5, streams the outer tar archive to the output directory while preserving the inner compressed files, then compares all 7,086 file SHA-256 values to the local inventory. This downloads about 9.67 GB and produces about 10.20 GB of retained files. Each outer download uses temporary scratch space, so the archive wrapper is absent from the saved output.
2. Check that section 4 prints **Verified 7086 official train and validation files** and **Private CPU output prepared**. Confirm the committed **Output** contains `gnnet-official/dataset-attestation.json` and both split directories. Keep that private output attached in later phases. The GPU preflight checks the attestation, inventories and six representative archive hashes from the committed read-only mount.
3. The official page publishes download checksums and allows fitting on train and evaluation on validation. It does not list an explicit archive redistribution license. Obtain publisher permission before re-uploading local archive copies or sharing a dataset or output. Prefer this direct acquisition in a private workspace where its conditions allow. If the official download is blocked in Kaggle, use an authorized private source and point `DATA_ROOT` to the mounted directory containing both official split folders. This path runs the full checksum check. [GNNet 2021 dataset and usage rules](https://bnn.upc.edu/challenge/gnnet2021/dataset/)

For publishers' authorized private local transfer only, `prepare_gnnet_kaggle.py stage-data --split train` or `--split validation` with `--redistribution-authorized` creates same-volume hardlinks. Supply `--data data` and a new `--out` directory per split. Treat the staged files as read-only, since hardlinks share the original file contents.

## 3. Benchmark and verify CUDA recovery

1. Make a second private copy of the Notebook for the benchmark. Keep the setup input attached and **Add Input** for the committed CPU acquisition notebook output. Select **Accelerator → GPU T4 × 2**. Turn Internet off if desired. Set `PHASE = "benchmark"` and use **Save & Run All**.
2. Section 5 prints both input checkpoint cursors and verifies all transfer hashes. The initial positions are `2/1/147` for seed `20261212` and `2/0/0` for seed `20261214` using zero-based stage index, completed epochs inside the stage and archived cursor. Both have completed two four-epoch tiers. Section 6–8 measures Windows-equivalent CPU code in the Kaggle Linux image, one T4, phase-specific times, pinned transfer, prefetch and both independent seeds on two T4s. The profiling round has a 12-minute shared deadline. The existing 24-path graph batch, FP32 objective and matched per-seed optimizer updates apply throughout.
3. Check the output for `single-t4.json`, `dual-t4-first.json`, `dual-t4-second.json` and `resume-smoke.json` in the private export's `benchmarks/` directory. Section 10 reloads the Windows checkpoint on CUDA, commits one archive into a disposable copy and starts a fresh process for a second archive. It checks cursor advancement, exposure, all four optimizer states, the scheduler, and the saved CUDA RNG. A missing or failed proof blocks the training phase.
4. Read section 9 and `quota-estimate.json`. Estimates extrapolate from a small measured archive sample and conditional future tiers. Each GPU has its own memory. The runner assigns each concurrent seed to a separate GPU and advances both through the existing gate together. It recommends two only if their combined measured throughput exceeds the single-T4 reference. Pinned and prefetch probes are profile-only pending an end-to-end gain. The notebook defaults to keeping four GPU hours for evaluation and uses conservative device-hour accounting. Replace `QUOTA_HOURS` with the value shown for your account. [Kaggle GPU usage and quota](https://www.kaggle.com/docs/efficient-gpu-usage)

## 4. Train, monitor and save progress

1. Make a private training copy. Keep the setup and CPU data attached, then **Add Input** for the committed benchmark output. Set `PHASE = "train"`. The notebook selects the benchmark-proven configuration and starts from its verified durable cursor. Set `WINDOW_SECONDS` to fit your remaining session and quota. The initial default is two hours. Use **Save & Run All** for a private committed run that continues without the interactive browser. Kaggle documents a 12-hour session limit. The notebook reserves 20 minutes for setup and export, subject to the actual session and quota displayed by Kaggle. [Kaggle notebook technical limits](https://www.kaggle.com/docs/notebooks)
2. Section 11–12 displays active seed, epoch archive progress, distinct paths and scenarios, presentations, recent loss, published validation MAE, GPU utilization, VRAM and memory. The ETA is for the current epoch. At each frozen gate the runner uses both seeds and keeps the last completed and in-progress checkpoints. Check section 15–17 for the exported file list and receipt.
3. Let the window end and export. In an interactive run, creating `/kaggle/working/impacttwin-train/pause.request` requests a stop after the current archive. Wait for the export to finish. Quick Save preserves the notebook definition. Use the committed version's **Output** to persist the export between sessions.
4. For the next training window, use a new private Notebook copy and attach the last committed training output, or create a new private Dataset version from that output and attach it to the training notebook. Keep the setup and CPU data attached and use `PHASE = "train"`. The default chooses the highest verified archive exposure. If two files have equal exposure and benchmark status, set `RESUME_INPUT` to the intended folder in section 1. Local checkpoint files are never used as writable Kaggle destinations. [Reusing notebook outputs](https://www.kaggle.com/docs/notebooks)

## 5. Evaluate and bring models back to ImpactTwin

After section 11–12 reports `quality_gate` or `tier_budget_complete`, make a private evaluation copy with that committed output attached, set `PHASE = "evaluate"` and use **Save & Run All**. The evaluator uses the reserved in-domain evaluation group, separate archive calibration and official validation stress benchmark. It exports the best selected checkpoints and receipts for both seeds. Final operational qualification, compatible lab validation and the official labelled test remain separate evaluation gates.

Download and extract `impacttwin-evaluate-private-export` from the committed notebook output into `D:\ImpactTwin\data\processed\kaggle-download\impacttwin-evaluate-private-export`. Run these in PowerShell from `D:\ImpactTwin`. Use a new local output directory for each imported version.

```powershell
$env:PYTHONPATH = 'backend'
$campaignExport = 'data/processed/kaggle-download/impacttwin-evaluate-private-export'
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py restore --source $campaignExport --out data/processed/gnnet-kaggle-import-v1
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py import-models --source $campaignExport --out data/processed/gnnet-kaggle-cpu-registry-v1 --seed 20261212
$env:GNNET_COMPARISON_RUN_DIR = 'D:/ImpactTwin/data/processed/gnnet-kaggle-import-v1'
$env:GNNET_RESEARCH_MODEL_DIR = 'D:/ImpactTwin/data/processed/gnnet-kaggle-cpu-registry-v1'
.\.venv\Scripts\python.exe -m uvicorn impacttwin.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Use an already-closed local backend port or restart your own backend with those two environment variables. The seed argument selects one four-model comparison for local serving after research review. The import checks each model on CPU, records checkpoint hashes and keeps prior model artifacts. The API uses the opt-in registry for provisional GNNet inference. **Research & audit** reads the imported summaries through the same dashboard endpoint. Local serving requires no Kaggle connection.

## Verification and open gates

- The Windows CPU audit verified both progress files, all four optimizer and scheduler states per seed, train-only normalization, exposure ledgers and 16 selected weights. The ZIP and each entry were checksum-verified. Local recovery into a new directory, four-model CPU serving import and both dashboard reports worked.
- The pinned-package CPU probe continued temporary in-memory copies for 600 path presentations per model over 25 training scenarios. The T4 and dual-seed GPU results remain pending.
- Bounded byte-range probes confirmed that both official download URLs returned gzip packages with the expected split roots. The tar acquisition, nested archive byte preservation and HTML rejection were exercised on controlled fixtures. Kaggle egress and full publisher MD5 verification remain part of the CPU acquisition phase.

To reconstruct the upload's data manifest and resume files later, run the tested local tools with new output paths.

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py inventory --data data --out data/processed/kaggle-migration/gnnet-data-manifest-rebuilt.json
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py bundle --source data/processed/gnnet-final-comparison --out data/processed/kaggle-migration/resume-rebuilt --data-manifest data/processed/kaggle-migration/gnnet-data-manifest-rebuilt.json
```

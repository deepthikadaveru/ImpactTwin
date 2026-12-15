# ImpactTwin

**Network Change Impact Prediction Using a Digital Twin and Graph Neural Networks**

ImpactTwin combines an isolated network digital-twin workflow, experiment/data provenance, and a graph-learning pipeline to study how proposed network changes affect performance. The frontend is styled for a clean light-mode UI and documentation screenshots.

## Current development workflow

Use Network Studio to create or import a network, or open a permitted GNNet scenario from the collection. Review the configured route and offered load, build a proposal, and compare the two configurations. The four PyTorch checkpoints provide provisional GNNet estimates. Custom-network transfer remains exploratory.

The packet twin simulates bounded UDP workloads. On the dedicated lab host, an operator can run a paired FRRouting bundle and import the resulting receiver receipt. SQLite stores projects and GNNet runs. The optional DuckDB and Parquet sample serves the permitted warehouse catalog.

[Current status and acceptance evidence](PROJECT_STATUS.md) · [Paired lab and inference reproduction](docs/RECOVERY_ACCEPTANCE.md)

## Setup on Windows (Command Prompt)

Run `SETUP_WINDOWS_CMD.bat`, or use these commands from CMD in the project root:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[gnn,dev]"
set PYTHONPATH=backend
python -m pytest -q
```

Start the API with `START_BACKEND_CMD.bat` and the Vite frontend with `START_FRONTEND_CMD.bat`. Docker Compose is an optional deployment path; the network lab must still be validated on your own Windows/WSL2 setup.

Start API/UI through Docker Compose after configuring `.env` as described in `docs/DEPLOYMENT.md`. Containerlab/FRR remains a separate lab integration that must be validated on the target Windows/WSL/Docker Desktop setup before allowing network mutations. The campaign API deliberately does not claim measured results for blocked/planned experiments.

## Prepare GNNet data and train the four GNNs

From CMD in the project root, first make a small test conversion (do not start with the full dataset):

```bat
.venv\Scripts\activate.bat
set PYTHONPATH=backend
python scripts\prepare_gnnet.py --root D:\ImpactTwin\data --split train --out datasets\processed\gnnet_train_smoke.jsonl --max-records 2000
```

Inspect the record count and disk usage. Keep the original compressed archives as the bulk research source. The research runner controls reserved evaluation access through checksum-bound authorizations. [Full sampling protocol and split controls](docs/experiments/gnnet-campaign/final-protocol.md)

## Train and compare the four GNNs

Prepare one JSONL graph per line using the schema and precautions in `docs/GNN_TRAINING.md`, then run:

```powershell
$env:PYTHONPATH="backend"
python scripts/train_gnn.py --data datasets/processed/graphs.jsonl --epochs 60
```

This command requires actual preprocessed graph records. It does not fabricate a dataset or silently treat a demo fixture as real measurements. The output contains one checkpoint and metrics file per architecture plus `model_comparison.json`.

## Public data and limits

GNNet 2021 is a large **simulator-generated benchmark**, useful for scalable network performance prediction, not real-world production telemetry. Download instructions: `scripts/download_gnnet2021.ps1`. RIPE Atlas contains **real Internet measurements** such as ping RTT and traceroutes, but those measurements do not by themselves provide counterfactual labels for unperformed network changes. Keep provenance and tasks separate. Details and links are in `docs/GNN_TRAINING.md`.

No accuracy guarantee is made. Real-world confidence requires correctly parsed data, consistent targets/units, repeated held-out-topology evaluation, baselines, and comparison against measurements from ImpactTwin's isolated lab.

# Local deployment

1. Install Docker Desktop for Windows and ensure its Linux/WSL2 engine is running.
2. Copy `.env.example` to `.env` and change the local database password.
3. Run `docker compose up --build` from the repository root.
4. Open the UI at `http://localhost:5173` and API docs at `http://localhost:8000/docs`.

The API container intentionally does **not** mount the host Docker socket by default. A Docker socket gives a container broad control over the host; add a narrowly controlled lab integration only after validating Containerlab/FRR mappings and recovery procedures. The current campaign mutation endpoint remains safety-blocked and must not be described as an actual measured experiment.

For local GNN training on Windows, use Python 3.11/3.12 and run `python -m pip install -e ".[gnn,dev]"`. The production API image does not install PyTorch by default, avoiding a large ML runtime in the web service. See `docs/GNN_TRAINING.md`.

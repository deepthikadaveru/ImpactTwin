# Architecture
React/TypeScript UI → FastAPI → SQLAlchemy/PostgreSQL → campaign/dataset/model services. Containerlab/FRR is a separate isolated lab. Docker socket access is privileged; keep it local and never expose the API publicly.

Campaign lifecycle intended: queued → running ↔ paused → completed/failed/cancelled. The current safety behavior creates scenario plans and blocks mutations until the exact endpoint-interface map, baseline snapshot, guaranteed restoration and post-restore verification have been implemented and tested.

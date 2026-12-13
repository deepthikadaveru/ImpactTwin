"""Read published campaign receipts without loading model artifacts."""
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path


@lru_cache(maxsize=6)
def _seed_report(path, modified, size):
    data = json.loads(path.read_text(encoding="utf-8"))
    arms = {}
    for index, tier in enumerate(data["history"]):
        for name, arm in tier["candidates"].items():
            rows = arms.setdefault(name, {"curve": [], "selected": None})
            rows["curve"].extend(_epoch(index, row) for row in arm["curve"])
            rows["selected"] = _epoch(index, arm["best"])
    for name, rows in data["partial_curves"].items():
        arms.setdefault(name, {"curve": [], "selected": None})["curve"].extend(
            _epoch(data["stage"], row) for row in rows)
    return {key: data[key] for key in ("status", "stage", "epoch", "cursor", "unique_paths", "path_exposures",
                                      "unique_scenarios", "routing_pairs", "resources")} | {
        "completed_tiers": len(data["history"]), "arms": arms,
        "published_at": datetime.fromtimestamp(modified / 1e9, timezone.utc).isoformat()}


def _epoch(stage, row):
    return {"stage": stage, "epoch": row["epoch"], "updates": row["updates"],
            "learning_rate": row["lr"], "training_loss": row["training_loss"],
            "development_mae": {target: metrics["mae"] for target, metrics in row["scores"]["core"].items()},
            "failed_gates": {target: [name for name, passed in checks.items() if not passed]
                             for target, checks in row["checks"].items()}}


def campaign_progress(data_dir, run_dir=None):
    root = Path(run_dir) if run_dir else Path(data_dir) / "processed" / "gnnet-final-comparison"
    seeds = []
    for seed in (20261212, 20261214):
        path = root / f"seed-{seed}" / "summary.json"
        try:
            stat = path.stat()
            if stat.st_size > 48 * 1024**2:
                raise ValueError("Unexpectedly large campaign summary")
            report = _seed_report(path, stat.st_mtime_ns, stat.st_size)
        except (OSError, ValueError, KeyError):
            report = None
        seeds.append({"seed": seed, "report": report})
    events = []
    try:
        with (root / "supervisor.log").open("rb") as log:
            length = log.seek(0, 2)
            log.seek(max(0, length - 16384))
            for line in log.read().decode("utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    events.append({key: value for key, value in row.items()
                                   if key in ("worker_pid", "seed", "stage", "stop", "completed_stage", "advanced_after_stage")})
    except OSError:
        pass
    boundary = None
    try:
        with (root / "tier5-boundary.json").open("rb") as stream:
            raw = stream.read(8193)
        if len(raw) <= 8192:
            saved = json.loads(raw)
            peer, target = (row["report"] for row in seeds)
            if (saved["schema"] == 1 and saved["tier_limit"] == 5 and saved["tier6_authorized"] is False and peer and target
                    and peer["completed_tiers"] == 5
                    and saved["target_cursor"] == [target[k] for k in ("stage", "epoch", "cursor")]
                    and saved["target_presentations_per_architecture"] == target["path_exposures"]
                    and ((saved["status"] == "matched_tier5_complete" and target["completed_tiers"] == 5
                          and saved["remaining_archive_visits"] == 0 and type(saved["shared_gate_would_advance"]) is bool)
                         or (saved["status"] == "archive_boundary_pause" and target["completed_tiers"] == 4
                             and type(saved["remaining_archive_visits"]) is int and saved["remaining_archive_visits"] >= 0
                             and saved["shared_gate_would_advance"] is None))):
                boundary = {key: saved[key] for key in ("status", "remaining_archive_visits", "shared_gate_would_advance")}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"seeds": seeds, "last_event": events[-1] if events else None, "tier5_boundary": boundary,
            "independent_report_available": (root / "independent-development.json").is_file()}

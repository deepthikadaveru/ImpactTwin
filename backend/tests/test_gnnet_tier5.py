import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch


@pytest.fixture
def tier5(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import complete_gnnet_tier5
    return complete_gnnet_tier5


def test_tier5_budget_and_actual_boundary_are_distinct(tier5):
    plan = {"quotas": [3, 9, 37, 146, 400, 794], "epochs": 4}
    assert tier5.remaining((4, 0, 360), plan) == 9240
    assert tier5.remaining((4, 3, 2400), plan) == 0
    assert tier5.remaining((5, 0, 0), plan) == 0
    for invalid in ((3, 0, 0), (5, 0, 1), (6, 0, 0)):
        with pytest.raises(ValueError, match="outside"):
            tier5.remaining(invalid, plan)


@pytest.mark.parametrize("position,gate", [((4, 3, 2400), None), ((5, 0, 0), True), ((5, 0, 0), False)])
def test_final_epoch_publication_and_quality_gate_cannot_launch_tier6(tier5, tmp_path, monkeypatch, position, gate):
    for seed in (tier5.PEER, tier5.TARGET):
        (tmp_path / seed).mkdir()
        (tmp_path / seed / "progress.pt").write_bytes(seed.encode())
    state = dict(zip(("stage", "epoch", "cursor"), position, strict=True)) | {
        "rng": torch.tensor([1], dtype=torch.uint8), "cuda_rng": torch.tensor([2], dtype=torch.uint8),
        "path_exposures": 123, "arms": {"GraphSAGE": {"updates": 7}},
    }
    calls = []
    monkeypatch.setattr(tier5, "verify_pair", lambda *args: (state, {"peer": {}, "target": {}}, 0))
    monkeypatch.setattr(tier5, "promotable", lambda reports, stage: calls.append(stage) or gate)
    receipt = tier5.boundary_receipt(tmp_path, {"protocol_sha256": "locked"}, {})
    assert receipt["tier6_authorized"] is False
    assert receipt["shared_gate_would_advance"] is gate
    assert receipt["status"] == ("archive_boundary_pause" if gate is None else "matched_tier5_complete")
    assert calls == ([] if gate is None else [4])


def test_worker_command_only_targets_seed_20261214_through_tier5(tier5, tmp_path, monkeypatch):
    (tmp_path / tier5.TARGET).mkdir()
    args = SimpleNamespace(data=tmp_path / "data", run=tmp_path, seconds=300, ram_mib=4500, disk_mib=750)
    plan = {"profile": {"choice": {"threads": 2, "paths_per_scenario": 24}}, "quotas": [3, 9, 37, 146, 400, 794],
            "epochs": 4, "sampling_seed": 42}
    commands = []

    class Worker:
        def __init__(self, command, **kwargs):
            commands.append(command)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def wait(self):
            return 0

    monkeypatch.setattr(tier5.subprocess, "Popen", Worker)
    tier5.run_worker(args, plan)
    assert len(commands) == 1
    args = commands[0]
    assert args[args.index("--stop-after-stage") + 1] == "5"
    assert args[args.index("--initialization-seed") + 1] == "20261214"
    assert args[args.index("--device") + 1] == "cuda:0"
    assert "--resume-runtime" not in args


def test_dashboard_consumes_only_a_current_tier_boundary(tmp_path):
    from impacttwin.services.research_progress import campaign_progress

    for seed in (20261212, 20261214):
        path = tmp_path / f"seed-{seed}"
        path.mkdir()
        (path / "summary.json").write_text(json.dumps({
            "status": "stage_boundary", "stage": 5, "epoch": 0, "cursor": 0, "unique_paths": 120,
            "path_exposures": 123, "unique_scenarios": 4, "routing_pairs": 1, "resources": {},
            "history": [{"candidates": {}}] * 5, "partial_curves": {},
        }))
    receipt = tmp_path / "tier5-boundary.json"
    payload = {"schema": 1, "tier_limit": 5, "tier6_authorized": False, "target_cursor": [5, 0, 0],
               "target_presentations_per_architecture": 123, "status": "matched_tier5_complete",
               "remaining_archive_visits": 0, "shared_gate_would_advance": True}
    receipt.write_text(json.dumps(payload))
    progress = campaign_progress(tmp_path, tmp_path)
    assert progress["tier5_boundary"]["shared_gate_would_advance"] is True
    assert progress["seeds"][1]["report"]["completed_tiers"] == 5
    receipt.write_text(json.dumps(payload | {"target_presentations_per_architecture": 122}))
    assert campaign_progress(tmp_path, tmp_path)["tier5_boundary"] is None

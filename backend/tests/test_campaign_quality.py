import sys
from pathlib import Path

import numpy as np
import pytest
import torch

from impacttwin.gnn.campaign_quality import (
    STRESS, assess, build_candidate, decode, fit_calibration, objective, score, standardized,
)
from impacttwin.gnn.models import MODEL_REGISTRY


def sample():
    x = torch.arange(3 * 4 * 18, dtype=torch.float32).reshape(3, 4, 18)
    x[..., 4] = torch.tensor([1, 1, 0, 0])
    x[..., 17] = torch.tensor([0, 1, -1, -1])
    edges = torch.tensor([[0, 1, 2], [1, 2, 3]])
    y = torch.tensor([[.02, .001, 0], [.04, .006, .1], [.23, .08, .2]])
    return x, edges, y, torch.ones_like(y, dtype=torch.bool)


@pytest.mark.parametrize("name", (*MODEL_REGISTRY, "RouteGRU"))
def test_shared_graph_matches_serial_outputs_and_gradients(name):
    x, edges, y, valid = sample()
    calibration = fit_calibration([(x, edges, y, valid)])
    x = standardized(x, calibration)
    model = build_candidate(name, 8, calibration).eval()
    head = model.head if name == "RouteGRU" else model.head[-1]
    torch.nn.init.normal_(head.weight)
    batch = model(x, edges)
    single = torch.cat([model(row[None], edges) for row in x])
    torch.testing.assert_close(batch, single, atol=1e-6, rtol=1e-5)
    batched_grads = torch.autograd.grad(objective(batch, y, valid, calibration, (0, 1, 2)), model.parameters())
    serial_grads = torch.autograd.grad(objective(single, y, valid, calibration, (0, 1, 2)), model.parameters())
    for a, b in zip(batched_grads, serial_grads, strict=True):
        torch.testing.assert_close(a, b, atol=1e-5, rtol=1e-5)


def test_inverse_and_hurdle_masks():
    x, edges, y, valid = sample()
    calibration = fit_calibration([(x, edges, y, valid)])
    logits = torch.zeros((3, 4))
    coordinates = (y.log1p() - calibration["y_mean"]) / calibration["y_scale"]
    logits[:, (0, 1, 3)] = coordinates
    logits[:, 2] = 30
    torch.testing.assert_close(decode(logits, calibration), y)
    logits.requires_grad_()
    valid[1, 2] = False
    y[1, 2] = float("nan")
    loss = objective(logits, y, valid, calibration, (2,))
    grad, = torch.autograd.grad(loss, logits)
    assert torch.isfinite(grad).all()
    assert grad[1].abs().sum() == 0
    assert grad[0, 3] == 0
    assert grad[:, 2].abs().sum() > 0


def test_core_improvement_cannot_override_failed_stress_gate():
    _, _, y, valid = sample()
    y = y.repeat(20, 1)
    valid = valid.repeat(20, 1)
    all_rows = np.ones(len(y), dtype=bool)
    stress = np.arange(len(y)) < 20
    groups = dict.fromkeys(STRESS, stress)
    groups["core"] = all_rows
    baseline = score(y + .1, y, valid, groups)
    perfect = score(y, y, valid, groups)
    _, passing = assess(perfect, baseline, baseline, (0,))
    assert all(passing["delay"].values())
    changed = y.clone()
    changed[stress, 0] += .15
    _, failing = assess(score(changed, y, valid, groups), baseline, baseline, (0,))
    assert failing["delay"]["overall"]
    assert not failing["delay"][STRESS[0]]
    missing = dict(perfect)
    missing.pop(STRESS[0])
    objective_value, unsupported = assess(missing, baseline, baseline, (0,))
    assert np.isfinite(objective_value)
    assert not unsupported["delay"][STRESS[0]]


def test_windows_checkpoint_replaces_only_after_transient_file_error(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import run_gnnet_quality_campaign as runner

    original = Path.replace
    calls = []

    def replace(path, destination):
        calls.append(destination)
        if len(calls) == 1:
            error = PermissionError("file in use")
            error.winerror = 5
            raise error
        return original(path, destination)

    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(runner, "sleep", lambda _: None)
    path = tmp_path / "checkpoint.pt"
    path.write_text("previous")
    pending = path.with_suffix(".pending")
    pending.write_text("latest")
    runner.publish_atomic(pending, path)
    assert path.read_text() == "latest"
    assert calls == [path, path]


def test_interrupted_quality_campaign_preserves_progression(tmp_path, monkeypatch):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import run_gnnet_quality_campaign as runner

    root = tmp_path / "train"
    archives = [root / "25" / name for name in ("first", "second")]
    archives[0].parent.mkdir(parents=True)
    for archive in archives:
        archive.write_text("fixture", encoding="utf-8")
    dev_manifest = tmp_path / "validation.json.gz"
    dev_manifest.touch()
    batch = sample()
    groups = dict.fromkeys((*STRESS, "core"), np.ones(3, dtype=bool))
    monkeypatch.setattr(runner, "CANDIDATES", {"GraphSAGE:delay": ("GraphSAGE", (0,))})
    monkeypatch.setattr(runner, "training_inventory", lambda path: (root, archives))
    monkeypatch.setattr(runner, "cached_development", lambda *args: ([batch], groups, 1))
    monkeypatch.setattr(runner, "visit_archive", lambda *args: iter([
        ({"eligible": 30, "structure": "s", "routing": "r"}, batch),
    ]))
    monkeypatch.setattr(runner, "sanity", lambda *args: {"passed": True})
    monkeypatch.setattr(runner, "assess", lambda *args: (.5, {"delay": {"fixture": True}}))

    def invoke(out, *extra):
        monkeypatch.setattr(sys, "argv", ["campaign", "--out", str(out), "--manifest", str(dev_manifest),
                                          "--quotas", "1", "2", "--epochs", "4", *extra])
        runner.main()
        return torch.load(out / "progress.pt", weights_only=True)

    continuous = invoke(tmp_path / "continuous")
    interrupted = invoke(tmp_path / "interrupted", "--pause-after-archives", "3")
    assert interrupted["stage"] == 0 and interrupted["cursor"] == 1
    resumed = invoke(tmp_path / "interrupted")
    assert continuous["stage"] == resumed["stage"] == 2
    for key in ("unique_paths", "unique_scenarios", "visits", "active", "target_exposures"):
        assert continuous[key] == resumed[key]
    assert torch.equal(continuous["rng"], resumed["rng"])
    for key, value in continuous["arms"]["GraphSAGE:delay"]["model"].items():
        assert torch.equal(value, resumed["arms"]["GraphSAGE:delay"]["model"][key])


def test_comparison_resumes_all_four_arms_with_equal_updates(tmp_path, monkeypatch):
    import gzip
    import json

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import run_gnnet_quality_campaign as runner

    root = tmp_path / "train"
    root.mkdir()
    archives = [root / f"archive-{i}" for i in range(5)]
    for archive in archives:
        archive.touch()
    plan = tmp_path / "plan.json.gz"
    plan.write_bytes(gzip.compress(json.dumps({
        "archives": {role: [archives[i].name] for i, role in enumerate(("selection", "calibration", "evaluation"))},
        "groups": {"selection": {}}, "quotas": [1, 2], "epochs": 4, "sampling_seed": 7,
        "initialization_seeds": [8, 9], "profile": {"choice": {"threads": 1, "paths_per_scenario": 3}},
    }).encode()))
    dev_manifest = tmp_path / "official-dev.json.gz"
    dev_manifest.touch()
    batch = sample()
    groups = dict.fromkeys((*runner.IN_DOMAIN_STRESS, "core"), np.ones(3, dtype=bool))
    monkeypatch.setattr(runner, "training_inventory", lambda _: (root, archives))
    monkeypatch.setattr(runner, "load_evaluation", lambda *_: ([batch], groups, 1))
    monkeypatch.setattr(runner, "sanity", lambda *_: {"passed": True})
    monkeypatch.setattr(runner, "host_available_bytes", lambda: 2**32)

    def archive_batches(path, *args):
        assert path in archives[3:]
        yield {"structure": "s", "routing": "r", "eligible": 50}, batch

    monkeypatch.setattr(runner, "visit_archive", archive_batches)

    def invoke(out, *options):
        monkeypatch.setattr(sys, "argv", ["comparison", "--out", str(out), "--manifest", str(dev_manifest),
                                          "--comparison-plan", str(plan), "--quotas", "1", "2", "--epochs", "4",
                                          "--paths-per-scenario", "3", "--sampling-seed", "7",
                                          "--initialization-seed", "8", "--stop-after-stage", "1", *options])
        runner.main()
        return torch.load(out / "progress.pt", weights_only=True)

    uninterrupted = invoke(tmp_path / "full")
    paused = invoke(tmp_path / "resume", "--pause-after-archives", "1")
    assert paused["stage"] == 0 and paused["cursor"] == 1
    resumed = invoke(tmp_path / "resume")
    assert resumed["stage"] == 1 and resumed["epoch"] == resumed["cursor"] == 0
    assert not list((tmp_path / "resume").glob("stage-1-*.pt"))
    checkpoint = tmp_path / "resume" / "progress.pt"
    durable = checkpoint.read_bytes()
    invoke(tmp_path / "resume")
    assert checkpoint.read_bytes() == durable
    assert set(resumed["arms"]) == set(MODEL_REGISTRY)
    for name, arm in uninterrupted["arms"].items():
        assert arm["updates"] == resumed["arms"][name]["updates"] == 4
        for key, weights in arm["model"].items():
            assert torch.equal(weights, resumed["arms"][name]["model"][key])

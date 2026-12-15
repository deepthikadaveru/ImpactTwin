from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def research_scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))


def test_delta_scoring_and_affected_ties(research_scripts):
    from validate_gnnet_readiness import delta_metrics

    actual = np.array([4., 1., 0., 0., -2., -1., 0., 0.])
    predicted = np.array([4., -1., 0., 0., 0., 0., 0., 0.])
    result = delta_metrics(actual, predicted, np.repeat(["first", "second"], 4))
    assert result["delta_mae"] == .625
    assert result["direction_agreement"] == .25
    assert result["affected_precision"] == 1
    assert result["affected_recall"] == .5
    assert result["no_change_mae"] == 1


def test_paired_intervention_preserves_configuration_and_rejects_mixed_changes(research_scripts):
    from validate_gnnet_readiness import intervention

    before = {"graph_path": "graph", "route_path": "route", "capacity": [10], "traffic_rows": [1],
              "traffic_config": "distribution-a"}
    assert intervention(before, before | {"traffic_rows": [2]}) == "traffic_matrix"
    assert intervention(before, before | {"capacity": [20]}) == "link_capacity"
    assert intervention(before, before | {"capacity": [20], "traffic_config": "distribution-b"}) is None
    assert intervention(before, before | {"traffic_rows": [2], "route_path": "other"}) is None


def test_independent_freeze_rejects_a_changed_stress_manifest(tmp_path, research_scripts):
    from evaluate_gnnet_comparison import file_sha, verify_stress_manifest

    manifest = tmp_path / "validation-manifest.json"
    manifest.write_bytes(b"approved validation cohort")
    freeze = {"stress_manifest_sha256": file_sha(manifest)}
    verify_stress_manifest(freeze, manifest)
    manifest.write_bytes(b"different validation cohort")
    with pytest.raises(ValueError, match="approved freeze"):
        verify_stress_manifest(freeze, manifest)


def test_reserved_evaluation_requires_matching_freeze_and_durable_state(tmp_path, research_scripts):
    import json

    from evaluate_gnnet_comparison import file_sha, require_freeze

    seed = tmp_path / "seed-1"
    seed.mkdir()
    summary = {"config": {"candidates": ["ChebNet"]}, "history": [
        {"candidates": {"ChebNet": {"best": {"passed": True, "objective": .2, "epoch": 2}}}}]}
    (seed / "summary.json").write_text(json.dumps(summary))
    (seed / "progress.pt").write_bytes(b"test progress")
    snapshot = seed / "stage-0-ChebNet.pt"
    snapshot.write_bytes(b"test snapshot")
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps({"schema": 1, "decision": "freeze_selection", "training_decision": "fixture",
        "scope": "independent_development", "protocol_sha256": "locked", "shared_completed_tiers": 1,
        "seeds": {seed.name: {"summary_sha256": file_sha(seed / "summary.json"),
                            "progress_sha256": file_sha(seed / "progress.pt"),
                            "checkpoints": {"ChebNet": {"stage": 0, "epoch": 2, "sha256": file_sha(snapshot)}}}}}))
    with pytest.raises(ValueError, match="required"):
        require_freeze(None, "locked", [seed], [summary], 1, "independent_development")
    assert require_freeze(freeze, "locked", [seed], [summary], 1, "independent_development")
    with pytest.raises(ValueError, match="does not authorize"):
        require_freeze(freeze, "locked", [seed], [summary], 1, "official_labelled_test")
    (seed / "progress.pt").write_bytes(b"new state")
    with pytest.raises(ValueError, match="durable campaign state changed"):
        require_freeze(freeze, "locked", [seed], [summary], 1, "independent_development")


def test_official_test_streams_only_approved_fixture_paths(tmp_path, monkeypatch, research_scripts):
    import gzip
    import json
    from types import SimpleNamespace

    import torch
    import evaluate_gnnet_comparison as evaluation

    seed = tmp_path / "seed-1"
    seed.mkdir()
    manifest = tmp_path / "cohort.json.gz"
    records = [["archive-a:0:0", 1], ["archive-b:0:1", 1]]
    with gzip.open(manifest, "wt") as stream:
        json.dump({"split": "test-with-labels", "records": 2, "groups": {"core": records, "rare": records[:1]}}, stream)
    independent = tmp_path / "independent-development.json"
    independent.write_text('{"protocol_sha256": "locked"}')
    freeze_path = tmp_path / "approved-fixture.json"
    freeze_path.write_text("{}")
    freeze = {"independent_report_sha256": evaluation.file_sha(independent),
              "test_manifest_sha256": evaluation.file_sha(manifest),
              "targets": {target: {"seed": seed.name, "architecture": "ChebNet"} for target in evaluation.TARGETS},
              "seeds": {seed.name: {"checkpoints": {"ChebNet": {"stage": 0, "epoch": 1, "sha256": "fixture"}}}}}
    calls = []

    def mock_load(data, subset, split, allowed, **options):
        calls.append((split, allowed, options))
        return [(None, None, torch.ones(1, 3), torch.ones(1, 3, dtype=torch.bool))], {
            tag: np.array([True]) for tag in subset["groups"]
        }, 1

    model = torch.nn.Linear(1, 1)
    monkeypatch.setattr(evaluation, "load_evaluation", mock_load)
    monkeypatch.setattr(evaluation, "build_candidate", lambda *args: model)
    monkeypatch.setattr(evaluation, "predict", lambda *args: torch.ones(1, 3))
    monkeypatch.setattr(torch, "load", lambda *args, **kwargs: {
        "calibration": {}, "config": {"hidden": 1}, "model": model.state_dict()})
    args = SimpleNamespace(run=tmp_path, test_manifest=manifest, freeze=freeze_path, data=tmp_path, verify_only=True)
    evaluation.official_test(args, freeze, "locked", [seed], torch.device("cpu"))
    assert calls == []
    args.verify_only = False
    evaluation.official_test(args, freeze, "locked", [seed], torch.device("cpu"))
    assert calls == [("test-with-labels", [f"archive-{letter}"], {"allow_labelled_test": True, "intensity_groups": True})
                     for letter in "ab"]
    result = json.loads((tmp_path / "official-labelled-test.json").read_text())
    assert result["targets"]["delay"]["scores"]["core"]["n"] == 2
    assert result["targets"]["delay"]["scores"]["rare"]["n"] == 1

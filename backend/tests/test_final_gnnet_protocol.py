from pathlib import Path

import numpy as np
import torch

from impacttwin.gnn.campaign import configuration_batch, make_batch
from impacttwin.gnn.gnnet import _read_route_file, _scenario_load
from impacttwin.gnn.gnnet_audit import _topology, iter_archive


def test_frozen_protocol_has_disjoint_fitting_and_evaluation_archives(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    from run_gnnet_quality_campaign import read_comparison_plan

    plan = read_comparison_plan(root / "docs/experiments/gnnet-campaign/final-protocol.json.gz")
    archives = plan["archives"]
    assert len(set().union(*map(set, archives.values()))) == sum(map(len, archives.values())) == 36
    for role, manifest in plan["groups"].items():
        paths = {tuple(pair) for group in manifest["groups"].values() for pair in group}
        assert len(paths) == manifest["records"]
        assert {identity.rsplit(":", 2)[0] for identity, _ in paths} == set(archives[role])


def test_full_scenario_inputs_match_training_without_outcomes(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    train = root / "data/gnnet-ch21-dataset-train"
    if not train.is_dir():
        import pytest
        pytest.skip("Local GNNet dataset is unavailable")
    monkeypatch.syspath_prepend(str(root / "scripts"))
    from predict_gnnet_scenario import scenario
    from impacttwin.services.gnnet_examples import DEMO_ARCHIVES, demonstration_archive

    archive = demonstration_archive(train, DEMO_ARCHIVES[0])
    meta, row = next(iter_archive(archive, train, {11}, training_inputs=True))
    old_x, old_edges, _, _ = make_batch(meta, row, list(range(4)))
    graph, routes, traffic = scenario(train, meta["id"])
    traffic_array = np.asarray(traffic, dtype=np.float64)
    np.testing.assert_array_equal(traffic_array, row["traffic_rows"])
    pairs = [(*divmod(int(index), meta["n"]), *traffic[int(index)]) for index in row["index"][:4]]
    x, edges = configuration_batch(graph, routes, _scenario_load(graph, routes, traffic_array), pairs)
    torch.testing.assert_close(x, old_x, rtol=0, atol=0)
    torch.testing.assert_close(edges, old_edges, rtol=0, atol=0)
    # The config-only caller also supports ordinary floats. This can round a node summary one float32 step differently.
    native, _ = configuration_batch(graph, routes, _scenario_load(graph, routes, traffic), pairs)
    np.testing.assert_array_max_ulp(native.numpy(), x.numpy(), maxulp=1)
    assert routes == _read_route_file(row["route_path"], meta["n"])
    assert sorted(graph.edges()) == sorted(_topology(row["graph_path"]).edges())


def test_supervisor_requires_common_target_and_improvement_in_both_seeds(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from supervise_gnnet_comparison import promotable

    def report(first, second, name="GraphSAGE"):
        return {"history": [{"candidates": {name: {"best": {
            "checks": {"delay": {"overall": True}},
            "scores": {"core": {"delay": {"mae": error}}},
        }}}} for error in (first, second)]}

    assert promotable([report(.1, .09), report(.12, .11)], 1)
    assert not promotable([report(.1, .09), report(.12, .12)], 1)
    assert not promotable([report(.1, .09), report(.12, .11, name="ChebNet")], 0)

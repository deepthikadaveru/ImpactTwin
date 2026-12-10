from impacttwin.gnn.scenario_schedule import rotating_path_ranks, scenario_batches
from impacttwin.gnn.constrained_allocation import allocate_joint_quotas

import pytest
import numpy as np
from pathlib import Path
import runpy


def test_rotation_exhausts_composite_sized_population_before_repeating():
    ranks = [rank for epoch in range(4) for rank in rotating_path_ranks("archive:0:0", 12, 3, epoch, 41)]
    assert sorted(ranks) == list(range(12))
    assert rotating_path_ranks("archive:0:0", 12, 3, 4, 41) == tuple(ranks[:3])


def test_resume_skips_completed_batches_and_ineligible_scenarios():
    rows = [{"id": str(i), "eligible": i} for i in range(6)]
    full = list(scenario_batches(rows, 2, 3, 4, 41))
    assert list(scenario_batches(iter(rows), 2, 3, 4, 41, start_batch=1)) == full[1:]
    assert [scenario for batch in full for scenario, _ in batch] == ["1", "2", "3", "4", "5"]


def test_constrained_allocation_preserves_reservations_rare_cells_and_high_load():
    census = {"25:1:0": 2000, "25:6:2": 1, "25:4:3": 50}
    quotas = allocate_joint_quotas(census, 20, {"25:1:0": 10}, 6)
    assert sum(quotas.values()) == 20
    assert quotas["25:1:0"] >= 10 and quotas["25:6:2"] == 1 and quotas["25:4:3"] >= 6
    with pytest.raises(ValueError, match="exceed"):
        allocate_joint_quotas(census, 12, {"25:1:0": 10}, 6)


def test_draw_excludes_reservations_only_from_constrained_ranks(monkeypatch):
    script = Path(__file__).resolve().parents[2] / "scripts" / "sample_gnnet_constrained.py"
    draw = runpy.run_path(str(script))["draw"]

    def scenarios(*_):
        yield {"id": "a:0:0", "eligible": 3, "n": 25}, {
            "index": np.array([1, 2, 3]), "hops": np.array([1, 1, 2]),
            "load_ratio": np.array([.2, .3, 1.1]),
        }

    monkeypatch.setitem(draw.__globals__, "iter_archive", scenarios)
    constrained, uniform, counts = draw(None, ["a"], {
        "cells": {"25:1:0": [0], "25:2:3": [0]}, "uniform": [0, 2],
    }, {"a:0:0": 1}, float("inf"))
    assert constrained == [["a:0:0", 2], ["a:0:0", 3]]
    assert uniform == [["a:0:0", 1], ["a:0:0", 3]]
    assert counts == {"25:1:0": 1, "25:2:3": 1}

import pytest

from impacttwin.services.planner import Draft, baseline, review


def draft(kind, link_id="r1-r2", source="r1", **change):
    return Draft(baseline_id=baseline()["baseline_id"], kind=kind, link_id=link_id, source=source, **change)


def route(result, phase, source="r1", destination="r5"):
    return next(r for r in result["comparison"][phase]["flows"]
                if r["source"] == source and r["destination"] == destination)


def test_cost_review_matches_verified_next_hop_change_and_keeps_other_direction():
    result = review(draft("cost", cost=50))
    assert route(result, "baseline")["next_hops"] == ["r2", "r3"]
    assert route(result, "proposed")["next_hops"] == ["r3"]
    assert route(result, "proposed")["cost"] == 30
    assert result["unreachable_pairs"] == []
    assert ["r1", "r5"] in [list(pair) for pair in result["fewer_next_hops"]]
    assert result["prediction"]["lab_prediction"] is None
    assert result["alternatives"][1]["value"] == 30


def test_cutting_bridge_identifies_reachability_loss_and_cost_alternative():
    result = review(draft("failure", "r4-r5", "r4"))
    assert len(result["unreachable_pairs"]) == 8
    assert route(result, "proposed")["reachable"] is False
    alternative = result["alternatives"][1]["comparison"]
    assert all(row["reachable"] for row in alternative["proposed"]["flows"])


def test_bandwidth_uses_only_declared_demand_and_cap():
    result = review(draft("bandwidth", cap_mbps=2, offered_mbps=8))
    assert result["selected_link_load_ratio"] == 4
    assert result["route_pairs_changed"] == []
    assert route(result, "baseline", "r1", "r2")["bottleneck_capacity"] is None
    assert route(result, "proposed", "r1", "r2")["bottleneck_capacity"] == 2_000_000
    assert result["alternatives"][1]["value"] == 8


def test_review_rejects_stale_baseline_and_invalid_link():
    with pytest.raises(ValueError, match="Refresh"):
        review(draft("cost", cost=20).model_copy(update={"baseline_id": "stale"}))
    with pytest.raises(ValueError, match="Choose"):
        review(draft("failure", "unknown", "r1"))


def test_clean_install_exposes_archived_evidence_without_calling_it_live(tmp_path, monkeypatch):
    from impacttwin.config import settings
    from impacttwin.main import lab_trials, research_progress

    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    evidence = lab_trials()
    assert evidence["trials"]
    assert all(trial["origin"] == "archive" for trial in evidence["trials"])
    assert not evidence["restoration_pending"]
    assert research_progress() == []

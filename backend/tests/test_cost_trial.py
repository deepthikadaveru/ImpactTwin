import json

import pytest

from impacttwin.services.cost_trial import CostTrial, parse_ping
from impacttwin.services.lab import LabAdapter


def test_ping_preserves_loss_and_individual_samples():
    observed = parse_ping("64 bytes: seq=0 time=0.8 ms\n2 packets transmitted, 1 packets received", 2)
    assert observed == {"transmitted": 2, "received": 1, "packet_loss_rate": .5,
                        "rtt_ms": .8, "samples_ms": [.8]}
    assert parse_ping("2 packets transmitted, 0 packets received", 2)["rtt_ms"] is None
    with pytest.raises(ValueError):
        parse_ping("2 packets transmitted, 1 packets received", 2)


def test_wsl_transport_has_fixed_unix_socket():
    adapter = LabAdapter("Debian")
    assert adapter.command == ["wsl.exe", "--distribution", "Debian", "--user", "root", "--exec",
                               "/usr/bin/docker", "--host", "unix:///var/run/docker.sock"]
    with pytest.raises(ValueError):
        LabAdapter("--exec")
    with pytest.raises(ValueError):
        adapter.exec("clab-impacttwin-r1", ["vtysh"])


def test_failure_after_application_restores_and_keeps_incomplete_evidence(tmp_path, monkeypatch):
    trial = CostTrial.__new__(CostTrial)
    calls = []
    monkeypatch.setattr(trial, "verify_rebuilt", lambda: ({}, {}, {}))
    monkeypatch.setattr(trial, "expected", lambda *args, **kwargs: {})
    monkeypatch.setattr(trial, "configure", calls.append)
    monkeypatch.setattr(trial, "probe", lambda *args: {"received": 1})

    def collect(record, phase, *args, **kwargs):
        if phase == "changed" and record["action"] == "ospf_cost_change":
            raise RuntimeError("measurement failed")
        record["phases"].append({"phase": phase})

    monkeypatch.setattr(trial, "collect", collect)
    path = tmp_path / "trial.json"
    with pytest.raises(RuntimeError, match="measurement failed"):
        trial.run(path, 1, 5)
    assert calls == [10, 10, 50, 10]
    evidence = json.loads(path.read_text())
    assert not evidence["restoration_pending"]
    assert evidence["trials"][-1]["restoration_verified"]
    assert "completed_at" not in evidence

    collected = []

    def collect_resumed(record, phase, *args, **kwargs):
        collected.append(record["action"])
        record["phases"].append({"phase": phase})

    monkeypatch.setattr(trial, "collect", collect_resumed)
    with pytest.raises(ValueError, match="original protocol"):
        trial.run(path, 2, 5, resume=True)
    resumed = trial.run(path, 1, 5, resume=True)
    assert collected == ["ospf_cost_change"] * 3
    assert [row["action"] for row in resumed["trials"]] == ["sham", "ospf_cost_change"]
    assert len(resumed["interrupted_trials"]) == 1


def test_udp_sham_keeps_fixed_high_offer_and_leaves_qdisc_untouched(monkeypatch):
    from types import SimpleNamespace

    trial = CostTrial.__new__(CostTrial)
    calls = []
    trial.ids = {"r1": "first", "r2": "second"}
    trial.lab = SimpleNamespace(udp_probe=lambda *args: calls.append(args) or {})
    monkeypatch.setattr(trial, "converge", lambda *args, **kwargs: {})
    monkeypatch.setattr(trial, "probe", lambda *args: {})
    monkeypatch.setattr(trial, "qdisc", lambda: {
        "kind": "noqueue", "handle": "0:", "options": {}, "drops": 0, "overlimits": 0, "packets": 0,
    })
    monkeypatch.setattr(trial, "port_counters", lambda: {"bytes": 0, "packets": 0, "dropped": 0})
    record = {"action": "traffic_sham", "phases": []}
    for phase in ("baseline", "changed", "restored"):
        trial.collect(record, phase, {}, 10, 5)
    assert calls == [("first", "second", 8_000_000)] * 3
    assert all(row["traffic"]["configured_cap_bps"] is None for row in record["phases"])


def test_link_failure_removes_both_arcs_from_calculation():
    from impacttwin.services.cost_trial import BASE_COST, FAILURE, NODES
    from impacttwin.services.topology import load_topology

    trial = CostTrial.__new__(CostTrial)
    trial.links = [tuple(tuple(ep.split(":")) for ep in link["endpoints"])
                   for link in load_topology()["topology"]["links"]]
    interfaces = {router: {} for router in NODES}
    for index, pair in enumerate(trial.links):
        for side, (node, port) in enumerate(pair):
            interfaces[node][port] = {"ifUp": True, "ospfEnabled": True, "area": "0.0.0.0",
                                      "cost": 10, "bandwidthMbit": 100, "ipAddress": f"10.0.{index}.{side+1}"}
    before = trial.expected(interfaces, BASE_COST)
    after = trial.expected(interfaces, BASE_COST, failed=True)
    assert len(before["r1:r5"]["next_hops"]) == 2
    assert len(after["r1:r5"]["next_hops"]) == 1
    assert all(set(edge) != {end[0] for end in FAILURE} for route in after.values() for edge in route["edges"])


def test_recovery_preserves_an_unrelated_qdisc(monkeypatch):
    trial = CostTrial.__new__(CostTrial)
    monkeypatch.setattr(trial, "qdisc", lambda: {"kind": "fq_codel", "handle": "8022:"})
    with pytest.raises(RuntimeError, match="noqueue baseline"):
        trial.restore("bandwidth_change")


def test_five_router_lab_prediction_is_abstained():
    from impacttwin.services.prediction_support import lab_prediction_support

    evaluation = lab_prediction_support(5)
    assert evaluation["status"] == "abstained"
    assert evaluation["lab_prediction"] is evaluation["lab_interval"] is None
    assert "25–50" in evaluation["reasons"][0]

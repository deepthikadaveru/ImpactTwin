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
    monkeypatch.setattr(trial, "expected", lambda *args: {})
    monkeypatch.setattr(trial, "configure", calls.append)
    monkeypatch.setattr(trial, "probe", lambda *args: {"received": 1})

    def collect(record, phase, *args):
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

import json
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_paired_runner_attempts_scoped_cleanup_after_partial_deploy(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import run_paired_frr as runner

    side = tmp_path / "baseline"
    side.mkdir()
    (side / "design.json").write_text(json.dumps({}), encoding="utf-8")
    name = "it-0123456789abcdefbaseline-v1"
    calls = []

    def command(args, **options):
        calls.append(args)
        if args[:2] == ["containerlab", "deploy"] and "--dry-run" not in args:
            raise RuntimeError("fixture deploy interrupted")
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(runner, "cmd", command)
    monkeypatch.setattr(runner, "expected_ospf", lambda *_: {})
    with pytest.raises(RuntimeError, match="fixture deploy interrupted"):
        runner.run_side(tmp_path, "baseline", {"lab_name": name, "device_mapping": {}, "loopbacks": {}}, 1)

    assert any(args[:2] == ["containerlab", "destroy"]
               and str(side / "topology.clab.yml") in args for args in calls)
    assert sum(f"label=containerlab={name}" in args for args in calls) == 2

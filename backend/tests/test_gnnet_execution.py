from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tarfile

import pytest
import torch

from impacttwin.gnn.execution import move_tree, resolve_device, restore_rng, runtime_identity, store_rng


def test_cpu_resume_preserves_rng_and_records_allowed_version_transition():
    device = resolve_device("cpu")
    state = {"config": {"torch": "previous"}, "stage": 2, "epoch": 1, "cursor": 147}
    state["rng"] = torch.Generator().manual_seed(7).get_state()
    before = sha256(bytes(state["rng"])).hexdigest()
    with pytest.raises(ValueError, match="runtime changed"):
        restore_rng(state, device, runtime_identity(device))
    restore_rng(state, device, runtime_identity(device), allow_transition=True)
    store_rng(state, device)
    assert sha256(bytes(state["rng"])).hexdigest() == before
    assert state["execution"][0]["cursor"] == 147
    assert state["execution"][0]["from_runtime"]["torch"] == "previous"
    restore_rng(state, device, runtime_identity(device))
    assert len(state["execution"]) == 1


@pytest.mark.skipif(not torch.cuda.is_available(), reason="Requires a CUDA device")
def test_cuda_checkpoint_restores_next_dropout_draw_and_exports_cpu_tensors():
    device = resolve_device("cuda")
    state = {"config": {"torch": str(torch.__version__)}, "stage": 0, "epoch": 0, "cursor": 1}
    state["rng"] = torch.Generator().manual_seed(7).get_state()
    runtime = runtime_identity(device)
    restore_rng(state, device, runtime, allow_transition=True)
    store_rng(state, device)
    sample = torch.rand(12, device=device)
    restore_rng(state, device, runtime)
    torch.testing.assert_close(sample, torch.rand(12, device=device), rtol=0, atol=0)
    assert move_tree({"state": (sample,)}, "cpu")["state"][0].device.type == "cpu"


def test_transfer_verification_rejects_changed_bytes_and_escaping_paths(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from prepare_gnnet_kaggle import record, verify, verified_path

    artifact = tmp_path / "seed-progress.pt"
    artifact.write_bytes(b"old")
    entry = record(tmp_path, artifact)
    verify(tmp_path, [entry])
    artifact.write_bytes(b"new")
    with pytest.raises(ValueError, match="Checksum"):
        verify(tmp_path, [entry])
    with pytest.raises(ValueError, match="Unsafe"):
        verified_path(tmp_path, "../outside.pt")


def test_official_outer_tar_preserves_inner_archives_and_rejects_html(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import prepare_gnnet_kaggle as transfer

    split = transfer.DATASETS[0]
    nested = b"stand-in for compressed simulation payload"
    package = tmp_path / "official.tar.gz"
    with tarfile.open(package, "w:gz") as archive:
        member = tarfile.TarInfo(f"{split}/25/results_25_sample.tar.gz")
        member.size = len(nested)
        archive.addfile(member, BytesIO(nested))
    monkeypatch.setitem(transfer.OFFICIAL, split, ("https://example.invalid/train", transfer.digest(package, "md5")))
    monkeypatch.setattr(transfer, "urlopen", lambda *args, **kwargs: package.open("rb"))
    transfer.acquire(tmp_path / "verified", "train", tmp_path)
    assert (tmp_path / "verified" / split / "25" / "results_25_sample.tar.gz").read_bytes() == nested
    monkeypatch.setattr(transfer, "urlopen", lambda *args, **kwargs: BytesIO(b"<html>"))
    with pytest.raises(ValueError, match="did not return a gzip archive"):
        transfer.acquire(tmp_path / "rejected", "train", tmp_path)
    assert not (tmp_path / "rejected" / split).exists()

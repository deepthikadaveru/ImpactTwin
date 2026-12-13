"""Plan and verify private GNNet data, resume and model transfers."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path, PurePosixPath
from shutil import copy2, copyfileobj
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

PLAN = Path("docs/experiments/gnnet-campaign/final-protocol.json.gz")
STRESS = Path("docs/experiments/gnnet-constrained/development.json.gz")
DATASETS = ("gnnet-ch21-dataset-train", "gnnet-ch21-dataset-validation")
NAMES = ("GraphSAGE", "ChebNet", "ResGatedGCN", "GraphTransformer")
RUNTIME_FILES = ("progress.pt", "summary.json", "worker.log")
OFFICIAL = {
    DATASETS[0]: ("https://bnn.upc.edu/download/ch21-training-dataset/", "43594151cbddd968a5ebc38614999cd5"),
    DATASETS[1]: ("https://bnn.upc.edu/download/ch21-validation-dataset/", "cd1da75419add2700607bbd44d4b0a66"),
}


def digest(path, algorithm="sha256"):
    with path.open("rb") as source:
        return file_digest(source, algorithm).hexdigest()


def write_json(path, payload):
    temporary = path.with_suffix(".pending")
    temporary.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    from run_gnnet_quality_campaign import publish_atomic
    publish_atomic(temporary, path)


def record(root, path):
    return {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size, "sha256": digest(path)}


def verified_path(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError(f"Unsafe transfer path: {relative}")
    return path


def verify(root, entries):
    for row in entries:
        file = verified_path(root, row["path"])
        if file.stat().st_size != row["bytes"] or digest(file) != row["sha256"]:
            raise ValueError(f"Checksum or size mismatch: {row['path']}")


def dataset_files(data):
    for name, expected in zip(DATASETS, (4800, 312), strict=True):
        partition = data / name
        entries = sorted(path for path in partition.rglob("*") if path.is_file()
                         and (path.name.endswith(".tar.gz") or path.suffix in {".txt", ".gml"}))
        if sum(path.name.endswith(".tar.gz") for path in entries) != expected:
            raise ValueError(f"Incomplete official split under {partition}")
        for path in entries:
            verified_path(partition.resolve(), path.relative_to(partition))
            yield path


def verify_dataset(data, manifest):
    paths = {p.relative_to(data).as_posix(): p for p in dataset_files(data)}
    if manifest["schema"] != 1 or paths.keys() != {row["path"] for row in manifest["files"]}:
        raise ValueError("Local and transferred dataset inventories differ")
    for row in manifest["files"]:
        path = paths[row["path"]]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError(f"GNNet data changed: {row['path']}")


def acquire(data, split, scratch):
    name = "gnnet-ch21-dataset-" + split
    url, expected_hash = OFFICIAL[name]
    destination = data / name
    if destination.exists():
        raise FileExistsError(destination)
    data.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="impacttwin-gnnet-", dir=scratch) as work:
        packaging = Path(work) / "official.tar.gz"
        with urlopen(url, timeout=60) as response, packaging.open("wb") as stream:
            signature = response.read(2)
            if signature != b"\x1f\x8b":
                raise ValueError(f"The official {split} download did not return a gzip archive.")
            stream.write(signature)
            copyfileobj(response, stream, length=4 * 2**20)
        if digest(packaging, "md5") != expected_hash:
            raise ValueError(f"Publisher MD5 mismatch for {split}")
        pending = data / (name + ".pending")
        pending.mkdir()
        with tarfile.open(packaging, mode="r|gz") as archive:
            for entry in archive:
                path = PurePosixPath(entry.name)
                if not entry.isfile() or not (path.name.endswith(".tar.gz") or path.suffix in {".gml", ".txt"}):
                    continue
                if path.is_absolute() or ".." in path.parts or "\\" in entry.name or path.parts[0] != name:
                    raise ValueError("Unsafe official packaging member")
                target = verified_path(pending, Path(*path.parts[1:]))
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(entry) as source, target.open("xb") as stream:
                    copyfileobj(source, stream, length=2**20)
        pending.rename(destination)
    print(f"Verified publisher MD5 and staged compressed {split} archives")


def inspect_run(run, plan_digest):
    import torch
    from impacttwin.gnn.campaign_quality import build_candidate

    state = torch.load(run / "progress.pt", map_location="cpu", weights_only=True)
    if state["config"]["comparison_plan"] != plan_digest or set(state["active"]) != set(NAMES):
        raise ValueError(f"Unexpected comparison identity in {run.name}")
    report = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    position = {key: state[key] for key in ("stage", "epoch", "cursor")}
    report_cursor = tuple(report[key] for key in position)
    saved_cursor = tuple(position.values())
    if report_cursor > saved_cursor:
        raise ValueError(f"Summary advances beyond the durable checkpoint in {run.name}")
    if state["rng"].dtype != torch.uint8 or not state["visits"]:
        raise ValueError(f"Missing RNG or exposure ledger in {run.name}")
    norm = state["calibration"]
    arms = {}
    for name, arm in state["arms"].items():
        model = build_candidate(name, state["config"]["hidden"], norm)
        model.load_state_dict(arm["model"], strict=True)
        optimizer = torch.optim.AdamW(model.parameters())
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer)
        optimizer.load_state_dict(arm["optimizer"])
        scheduler.load_state_dict(arm["scheduler"])
        current = report["partial_curves"].get(name, [])
        selected = []
        for stage, result in enumerate(state["history"]):
            path = run / f"stage-{stage}-{name}.pt"
            checkpoint = torch.load(path, map_location="cpu", weights_only=True)
            if checkpoint["name"] != name or checkpoint["config"]["comparison_plan"] != plan_digest:
                raise ValueError(f"Selected checkpoint identity mismatch: {path.name}")
            model.load_state_dict(checkpoint["model"], strict=True)
            choice = result["candidates"][name]["best"]
            selected.append({k: choice[k] for k in ("epoch", "updates", "unique_paths_at_selection",
                            "path_exposures_at_selection", "scenarios_at_selection", "routing_pairs_at_selection")}
                            | {"stage": stage, "file": path.name,
                               "core_mae": {target: row["mae"] for target, row in choice["scores"]["core"].items()}})
        arms[name] = {"updates": arm["updates"], "optimizer_parameter_states": len(optimizer.state),
                      "learning_rate": optimizer.param_groups[0]["lr"], "scheduler_last_epoch": scheduler.last_epoch,
                      "ongoing_epoch_updates": arm["batches"], "partial_curve_epochs": len(current),
                      "selected": selected}
    return position | {key: state[key] for key in ("unique_paths", "unique_scenarios", "path_exposures")} | {
        "routing_pairs": len(state["routing"]), "archive_identities": len(state["visits"]),
        "archive_visits": sum(state["visits"].values()), "completed_stages": len(state["history"]),
        "config": state["config"], "normalization": {key: value.tolist() for key, value in norm.items()
                                                     if isinstance(value, torch.Tensor)},
        "cpu_rng_bytes": state["rng"].numel(), "cuda_rng_present": "cuda_rng" in state,
        "summary_matches_checkpoint": report_cursor == saved_cursor, "arms": arms}


def make_bundle(run, out, *, data_manifest=None, reports=None):
    from impacttwin.gnn.campaign import LOG_FEATURES, TARGETS
    from impacttwin.gnn.gnnet import CAPACITY_FEATURE_NAMES
    from run_gnnet_quality_campaign import campaign_lock, read_comparison_plan

    protocol = read_comparison_plan(PLAN)
    plan_digest = digest(PLAN)
    with campaign_lock(run / "supervisor.lock"):
        states = {f"seed-{seed}": inspect_run(run / f"seed-{seed}", plan_digest)
                  for seed in protocol["initialization_seeds"]}
        out.mkdir(parents=True, exist_ok=False)
        for folder, state in states.items():
            (out / folder).mkdir()
            files = [name for name in RUNTIME_FILES if (run / folder / name).is_file()]
            files += [f"stage-{stage}-{arch}.pt" for stage in range(state["completed_stages"]) for arch in NAMES]
            for file in files:
                copy2(run / folder / file, out / folder / file)
        for path in (PLAN, STRESS, run / "supervisor.log", run / "window-gate.json", run / "tier5-boundary.json",
                     run / "independent-development.json", data_manifest):
            if path and path.is_file():
                copy2(path, out / path.name)
        if reports and reports.is_dir():
            (out / "benchmarks").mkdir()
            for path in reports.glob("*.json"):
                copy2(path, out / "benchmarks" / path.name)
        files = [record(out, path) for path in sorted(out.rglob("*")) if path.is_file()]
        receipt = {"schema": 1, "protocol_sha256": plan_digest, "seeds": states, "files": files,
                   "input": {"features": ("degree", "relative_degree", "is_source", "is_destination", "on_route",
                             "offered_rate", "mean_packet_size", "route_nodes") + CAPACITY_FEATURE_NAMES,
                             "log1p_indices": LOG_FEATURES},
                   "targets": dict(zip(TARGETS, ("mean packet delay in simulator time units",
                       "delay variance in squared simulator time units",
                       "dropped/generated packets with finite nonnegative counts and a positive denominator"), strict=True))}
        write_json(out / "transfer-receipt.json", receipt)
    return receipt


def restore(bundle, out):
    receipt = json.loads((bundle / "transfer-receipt.json").read_text(encoding="utf-8"))
    if receipt["schema"] != 1 or receipt["protocol_sha256"] != digest(PLAN):
        raise ValueError("Transfer bundle uses a different protocol")
    verify(bundle, receipt["files"])
    out.mkdir(parents=True, exist_ok=False)
    for row in receipt["files"]:
        path = Path(row["path"])
        eligible_seed = path.parent.as_posix() in receipt["seeds"]
        if eligible_seed or path.as_posix() in {"independent-development.json", "supervisor.log", "window-gate.json",
                                               "tier5-boundary.json"}:
            destination = verified_path(out, path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy2(bundle / path, destination)
    copy2(bundle / "transfer-receipt.json", out / "source-transfer-receipt.json")
    for name in receipt["seeds"]:
        inspect_run(out / name, receipt["protocol_sha256"])
    return receipt


def import_models(bundle, out, seed):
    import torch
    from evaluate_gnnet_comparison import select_checkpoint
    from impacttwin.gnn.campaign import TARGETS
    from impacttwin.gnn.campaign_quality import build_candidate, decode, standardized

    receipt = json.loads((bundle / "transfer-receipt.json").read_text(encoding="utf-8"))
    if receipt["schema"] != 1 or receipt["protocol_sha256"] != digest(PLAN):
        raise ValueError("Model export uses a different frozen protocol")
    verify(bundle, receipt["files"])
    folder = f"seed-{seed}"
    if folder not in receipt["seeds"]:
        raise ValueError("Selected seed is absent from the export")
    shared = min(item["completed_stages"] for item in receipt["seeds"].values())
    summary = json.loads((bundle / folder / "summary.json").read_text(encoding="utf-8"))
    if not shared or len(summary["history"]) < shared:
        raise ValueError("Model import requires synchronized receipts for a common completed tier")
    registered = {}
    for name in NAMES:
        stage, best = select_checkpoint(summary, name, shared)
        path = bundle / folder / f"stage-{stage}-{name}.pt"
        artifact = torch.load(path, map_location="cpu", weights_only=True)
        if artifact["name"] != name or artifact["config"]["comparison_plan"] != receipt["protocol_sha256"]:
            raise ValueError(f"Invalid export for {name}")
        calibration = artifact["calibration"]
        model = build_candidate(name, artifact["config"]["hidden"], calibration)
        model.load_state_dict(artifact["model"], strict=True)
        with torch.inference_mode():
            x = standardized(torch.zeros(1, 25, 18), calibration)
            y = decode(model.eval()(x, torch.tensor([[0, 1], [1, 0]])), calibration)
            if y.shape != (1, len(TARGETS)) or not torch.isfinite(y).all():
                raise ValueError(f"Checkpoint CPU smoke failed for {name}")
        registered[name] = {"file": path.name, "sha256": digest(path), "stage": stage, "epoch": best["epoch"]}
    out.mkdir(parents=True, exist_ok=False)
    for item in registered.values():
        copy2(bundle / folder / item["file"], out / item["file"])
    write_json(out / "registry.json", {"schema": 1, "protocol_sha256": receipt["protocol_sha256"],
               "status": "provisional_research", "seed": seed, "shared_completed_tiers": shared,
               "targets": TARGETS, "feature_contract": "campaign-configuration-18-v1",
               "eligibility": {"nodes": [25, 50], "maximum_hops": 6, "configured_load_ratio_max": 2.267106,
                               "proposed_capacity_range": [10_000, 100_000], "curated_configuration_required": True},
               "models": registered})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    inventory = sub.add_parser("inventory")
    inventory.add_argument("--data", type=Path, default=Path("data"))
    inventory.add_argument("--out", type=Path, required=True)
    for name in ("bundle", "restore"):
        command = sub.add_parser(name)
        command.add_argument("--source", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
        if name == "bundle":
            command.add_argument("--data-manifest", type=Path)
    verify_data = sub.add_parser("verify-data")
    verify_data.add_argument("--data", type=Path, required=True)
    verify_data.add_argument("--manifest", type=Path, required=True)
    models = sub.add_parser("import-models")
    models.add_argument("--source", type=Path, required=True)
    models.add_argument("--out", type=Path, required=True)
    models.add_argument("--seed", type=int, required=True)
    download = sub.add_parser("acquire-official")
    download.add_argument("--data", type=Path, required=True)
    download.add_argument("--scratch", type=Path, required=True)
    download.add_argument("--split", choices=("train", "validation"), required=True)
    stage = sub.add_parser("stage-data")
    stage.add_argument("--data", type=Path, required=True)
    stage.add_argument("--out", type=Path, required=True)
    stage.add_argument("--split", choices=("train", "validation"), required=True)
    stage.add_argument("--redistribution-authorized", action="store_true", required=True)
    args = parser.parse_args()
    if args.mode == "inventory":
        files = [record(args.data, path) for path in dataset_files(args.data)]
        if args.out.exists():
            raise FileExistsError(args.out)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.out, {"schema": 1, "files": files})
        print(json.dumps({"files": len(files), "bytes": sum(row["bytes"] for row in files)}))
    elif args.mode == "verify-data":
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        verify_dataset(args.data, manifest)
        print(f"Verified {len(manifest['files'])} official train and validation files")
    elif args.mode == "acquire-official":
        acquire(args.data, args.split, args.scratch)
    elif args.mode == "bundle":
        receipt = make_bundle(args.source, args.out, data_manifest=args.data_manifest)
        print(json.dumps({"protocol_sha256": receipt["protocol_sha256"], "files": len(receipt["files"])}))
    elif args.mode == "restore":
        restore(args.source, args.out)
    elif args.mode == "import-models":
        import_models(args.source, args.out, args.seed)
    else:
        args.out.mkdir(parents=True, exist_ok=False)
        split = "gnnet-ch21-dataset-" + args.split
        for path in dataset_files(args.data):
            relative = path.relative_to(args.data)
            if relative.parts[0] == split:
                destination = args.out / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.link(path, destination)
        print(f"Staged {split} using same-volume hardlinks")


if __name__ == "__main__":
    main()

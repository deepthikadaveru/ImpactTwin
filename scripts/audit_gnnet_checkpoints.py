"""Read local GNNet checkpoints without updating weights or loading dataset labels."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import torch
from impacttwin.gnn.campaign_quality import build_candidate
from impacttwin.gnn.gnnet_audit import training_inventory


def metrics(row):
    if not row:
        return None
    keys = ("epoch", "updates", "lr", "training_loss", "passed",
            "unique_paths_at_selection", "path_exposures_at_selection")
    return {key: row[key] for key in keys if key in row} | {"scores": row["scores"]}


def inspect_weights(name, weights, config, calibration):
    model = build_candidate(name.split(":")[0], config["hidden"], calibration)
    model.load_state_dict(weights, strict=True)
    if not all(torch.isfinite(tensor).all() for tensor in model.state_dict().values()):
        raise ValueError(f"Nonfinite model tensor in {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    args = parser.parse_args()
    torch.set_num_threads(1)
    root, train = training_inventory(args.data)
    train_digest = hashlib.sha256()
    for archive in train:
        train_digest.update(f"{archive.relative_to(root).as_posix()}:{archive.stat().st_size}\n".encode())
    manifest = Path("docs/experiments/gnnet-constrained/development.json.gz")
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    print(json.dumps({"train_inventory_sha256": train_digest.hexdigest(), "development_manifest_sha256": manifest_hash}))
    for progress in sorted((args.data / "processed").glob("*/progress.pt")):
        state = torch.load(progress, map_location="cpu", weights_only=True)
        config = state["config"]
        if config["inventory"] != train_digest.hexdigest() or config["manifest"] != manifest_hash:
            raise ValueError(f"Input fingerprint mismatch: {progress}")
        summary = json.loads(progress.with_name("summary.json").read_text(encoding="utf-8"))
        counters = ("stage", "epoch", "cursor", "unique_paths", "unique_scenarios", "path_exposures")
        print(json.dumps({"run": progress.parent.name, "progress_sha256": hashlib.sha256(progress.read_bytes()).hexdigest(),
                          "config": config, "resources": summary["resources"], "status": summary["status"],
                          "summary_counters_match": all(state[k] == summary[k] for k in counters),
                          "routing_pairs": len(state["routing"]), **{k: state[k] for k in counters}}))
        for name, arm in state["arms"].items():
            inspect_weights(name, arm["model"], config, state["calibration"])
            if arm["best"] is not None:
                inspect_weights(name, arm["best"], config, state["calibration"])
            optimizer_values = (value for parameter in arm["optimizer"]["state"].values()
                                for value in parameter.values() if isinstance(value, torch.Tensor))
            if not all(torch.isfinite(value).all() for value in optimizer_values):
                raise ValueError(f"Nonfinite optimizer state in {progress}: {name}")
            print(json.dumps({"arm": name, "updates": arm["updates"], "active": name in state["active"],
                              "optimizer_state_entries": len(arm["optimizer"]["state"]),
                              "optimizer_lr": arm["optimizer"]["param_groups"][0]["lr"],
                              "curve": [{k: row[k] for k in ("epoch", "updates", "lr", "training_loss")}
                                        for row in arm["curve"]],
                              "current_stage_best": metrics(arm.get("best_row")) if arm.get("best") is not None else None}))
        for path in sorted(progress.parent.glob("stage-*.pt")):
            payload = torch.load(path, map_location="cpu", weights_only=True)
            stage = int(re.match(r"stage-(\d+)-", path.name)[1])
            name = payload["name"]
            inspect_weights(name, payload["model"], payload["config"], payload["calibration"])
            history = state["history"][stage]
            decision = history["candidates"][name]
            print(json.dumps({"artifact": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                              "stage": stage, "selected": metrics(decision["best"]),
                              "curve": [metrics(row) for row in decision["curve"]],
                              "stage_end_scenarios_upper_bound": 25 * history["archives_seen"],
                              "stage_end_paths": history["unique_paths"]}))


if __name__ == "__main__":
    main()

"""Score a CPU campaign checkpoint on the frozen expanded development manifest."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from impacttwin.gnn.campaign import TARGETS, make_batch, make_model
from impacttwin.gnn.gnnet_audit import iter_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("docs/experiments/gnnet-constrained/development.json.gz"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a fresh report path")
    torch.set_num_threads(1)
    config = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if config["schema"] != 1 or config["config"]["targets"] != list(TARGETS):
        parser.error("Checkpoint has an incompatible target contract")
    model = make_model(config["config"]["hidden"])
    model.load_state_dict(config["model"])
    model.eval()
    with gzip.open(args.manifest, "rt", encoding="utf-8") as source:
        manifest = json.load(source)
    if manifest["split"] != "validation":
        parser.error("Only official development validation manifests are accepted")
    by_archive = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for group, pairs in manifest["groups"].items():
        for scenario, index in pairs:
            archive, row, _ = scenario.rsplit(":", 2)
            by_archive[archive][int(row)][(scenario, index)].add(group)
    root = Path("data/gnnet-ch21-dataset-validation")
    inventory = {path.relative_to(root).as_posix(): path for path in root.glob("*/*/results_*.tar.gz")}
    errors = defaultdict(lambda: defaultdict(list))
    counts = 0
    start = perf_counter()
    with torch.inference_mode():
        for archive, rows in sorted(by_archive.items()):
            for meta, data in iter_archive(inventory[archive], root, set(rows), training_inputs=True):
                row = int(meta["id"].rsplit(":", 2)[1])
                requested = rows[row]
                lookup = {int(index): i for i, index in enumerate(data["index"])}
                if any(scenario != meta["id"] or index not in lookup for scenario, index in requested):
                    raise ValueError(f"Manifest identity or eligibility changed at {meta['id']}")
                keys = sorted(requested)
                x, edges, target, valid = make_batch(meta, data, [lookup[index] for _, index in keys])
                logits = model(x, edges)
                prediction = torch.cat((torch.expm1(torch.nn.functional.softplus(logits[:, :2])),
                                        torch.sigmoid(logits[:, 2:])), dim=1)
                for i, key in enumerate(keys):
                    for col, name in enumerate(TARGETS):
                        if valid[i, col]:
                            error = float(prediction[i, col] - target[i, col])
                            for group in requested[key] | {"combined"}:
                                errors[group][name].append(error)
                counts += len(keys)
    if counts != manifest["records"]:
        raise ValueError("Development record count differs from the manifest")
    scores = {}
    for group, targets in sorted(errors.items()):
        scores[group] = {name: {"valid_labels": len(e), "mae": float(np.mean(np.abs(e))),
                               "rmse": float(np.sqrt(np.mean(np.square(e)))),
                               "p95_absolute_error": float(np.quantile(np.abs(e), .95)),
                               "bias": float(np.mean(e))}
                         for name, e in targets.items()}
    result = {"split": "official_validation", "scores": scores, "records": counts,
              "checkpoint_updates": config["progress"]["updates"], "wall_seconds": perf_counter()-start,
              "gate_status": "development_metrics_only", "deployment_ready": False}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({"records": counts, "wall_seconds": result["wall_seconds"], "core": scores["core"]}))


if __name__ == "__main__":
    main()

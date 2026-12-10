"""Evaluate archive-clustered residual intervals on disjoint official development data."""

import argparse
from collections import defaultdict
from hashlib import sha256
import gzip
import json
from math import ceil
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from impacttwin.gnn.campaign import TARGETS, make_batch
from impacttwin.gnn.campaign_quality import build_candidate, decode, standardized
from impacttwin.gnn.gnnet_audit import iter_archive
from impacttwin.gnn.scenario_schedule import rotating_path_ranks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", required=True, type=Path)
    parser.add_argument("--variance", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    start = perf_counter()
    frozen = Path("docs/experiments/gnnet-constrained/development.json.gz")
    with gzip.open(frozen, "rt", encoding="utf-8") as stream:
        manifest = json.load(stream)
    if manifest["split"] != "validation":
        parser.error("Expected an official validation development manifest")
    excluded = {key.rsplit(":", 2)[0] for rows in manifest["groups"].values() for key, _ in rows}
    loss_report = Path("docs/experiments/gnnet-campaign/loss-disjoint-development.json")
    excluded.update(row.rsplit(":", 2)[0] for row in json.loads(loss_report.read_text())["scenarios"])
    root = Path("data/gnnet-ch21-dataset-validation")
    strata = defaultdict(list)
    seed = 20261226
    rank = lambda name: sha256(f"{seed}:{name}".encode()).digest()
    for archive in root.glob("*/*/results_*.tar.gz"):
        name = archive.relative_to(root).as_posix()
        if name not in excluded:
            size = int(archive.parent.name)
            strata[(archive.parent.parent.name, 0 if size < 100 else 1 if size < 200 else 2)].append(name)
    partitions = {key: [name for _, rows in sorted(strata.items()) for name in sorted(rows, key=rank)[i:i+2]]
                  for key, i in (("calibration", 0), ("evaluation", 2))}
    if any(len(archives) != 18 for archives in partitions.values()):
        parser.error("Each partition needs two unseen archives per validation stratum")
    models = {}
    for col, path in enumerate((args.delay, args.variance)):
        state = torch.load(path, map_location="cpu", weights_only=True)
        arch, target = state["name"].split(":")
        if target != TARGETS[col]:
            parser.error(f"Wrong checkpoint target for {path}")
        cal = state["calibration"]
        model = build_candidate(arch, state["config"]["hidden"], cal)
        model.load_state_dict(state["model"])
        models[col] = (state["name"], model.eval(), cal, sha256(path.read_bytes()).hexdigest())
    errors = {split: defaultdict(dict) for split in partitions}
    with torch.inference_mode():
        for split, archives in partitions.items():
            for name in archives:
                rows = defaultdict(list)
                for meta, data in iter_archive(root / name, root, {0, 1}, training_inputs=True):
                    if not meta.get("eligible"):
                        continue
                    indices = rotating_path_ranks(meta["id"], meta["eligible"], 12, 0, seed)
                    x, graph, y, valid = make_batch(meta, data, indices)
                    for col, (_, model, cal, _) in models.items():
                        prediction = decode(model(standardized(x, cal), graph), cal)[:, col]
                        rows[col].extend((prediction - y[:, col])[valid[:, col]].tolist())
                if any(not rows[col] for col in models):
                    raise ValueError(f"No eligible observations from {name}")
                for col in models:
                    errors[split][col][name] = np.asarray(rows[col])
    report = {}
    for col, (model_name, _, _, digest) in models.items():
        calibration = [np.abs(v).max() for v in errors["calibration"][col].values()]
        evaluation = list(errors["evaluation"][col].values())
        radius = sorted(calibration)[ceil((len(calibration) + 1) * .9) - 1]
        per_path = np.concatenate(evaluation)
        report[TARGETS[col]] = {"checkpoint": model_name, "checkpoint_sha256": digest,
                               "nominal_archive_coverage": .9, "radius_raw_simulator_units": float(radius),
                               "archive_coverage": float(np.mean([np.abs(v).max() <= radius for v in evaluation])),
                               "path_coverage": float(np.mean(np.abs(per_path) <= radius)),
                               "mae": float(np.abs(per_path).mean()), "bias": float(per_path.mean()),
                               "p95": float(np.quantile(np.abs(per_path), .95)), "evaluated_paths": len(per_path)}
    with args.out.open("x", encoding="utf-8") as output:
        json.dump({"split": "official_validation", "seed": seed, "archive_partitions": partitions,
                   "lab_transfer_validated": False, "targets": report, "wall_seconds": perf_counter() - start},
                  output, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()

"""Evaluate train-fitted loss curves on disjoint official-development archives."""

import argparse
from collections import defaultdict
from hashlib import sha256
import gzip
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from impacttwin.gnn.gnnet_audit import iter_archive
from impacttwin.gnn.load_loss import LoadLossPredictor
from evaluate_gnnet_ports import errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fits", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = perf_counter()
    manifest_path = Path("docs/experiments/gnnet-constrained/development.json.gz")
    with gzip.open(manifest_path, "rt", encoding="utf-8") as source:
        manifest = json.load(source)
    if manifest["split"] != "validation":
        raise ValueError("The frozen reference must use official validation")
    frozen = {r[0].rsplit(":", 2)[0] for rows in manifest["groups"].values() for r in rows}
    root = Path("data/gnnet-ch21-dataset-validation")
    strata = defaultdict(list)
    for archive in root.glob("*/*/results_*.tar.gz"):
        if archive.relative_to(root).as_posix() in frozen:
            continue
        size = int(archive.parent.name)
        strata[(archive.parent.parent.name, 0 if size < 100 else 1 if size < 200 else 2)].append(archive)
    seed = 20261224
    chosen = [min(v, key=lambda p: sha256(f"{seed}:{p.relative_to(root).as_posix()}".encode()).digest())
              for _, v in sorted(strata.items())]
    data = []
    scenarios = []
    for archive in chosen:
        for meta, paths in iter_archive(archive, root, {0, 1}, training_inputs=True):
            if not meta.get("eligible"):
                continue
            labels = paths["target_rows"]
            generated, dropped = labels[:, 1], labels[:, 2]
            valid = np.isfinite(generated) & np.isfinite(dropped) & (generated > 0) & (dropped >= 0) & (dropped <= generated)
            scenarios.append(meta["id"])
            data.append(np.column_stack((paths["load_ratio"][valid], paths["hops"][valid],
                                         np.full(valid.sum(), meta["n"]), dropped[valid] / generated[valid])))
    load, hops, nodes, target = np.concatenate(data).T
    cluster = np.repeat(np.arange(len(data)), [len(rows) for rows in data])
    slices = {"overall": np.ones(len(target), dtype=bool), "nonzero": target > 0,
              "zero": target == 0, "at_capacity": load >= 1, "long": hops > 6, "large": nodes >= 200,
              "rare_near_capacity": (load >= .8) & (load < 1)}
    result = {}
    for file in args.fits:
        fit = json.loads(file.read_text(encoding="utf-8"))
        model = LoadLossPredictor(**fit["load_reference"]["model"])
        prediction, flags = model.predict(load, hops, nodes)
        issued = np.isfinite(prediction)
        analytical = np.clip(1 - 1 / np.maximum(load, 1), 0, 1)
        key = str(fit["config"]["sampling_seed"])
        scores = {}
        for name, mask in slices.items():
            eligible = mask & issued
            count = np.bincount(cluster[eligible], minlength=len(data))
            sums = np.bincount(cluster[eligible], weights=np.abs(prediction[eligible] - target[eligible]), minlength=len(data))
            group_mae = sums[count > 0] / count[count > 0]
            interval = None
            if len(group_mae) >= 2:
                bootstrap = np.random.default_rng(seed).choice(group_mae, size=(2000, len(group_mae))).mean(1)
                interval = np.quantile(bootstrap, [.025, .975]).tolist()
            scores[name] = {"score": errors(target, prediction, eligible),
                            "idealized_capacity_baseline": errors(target, analytical, eligible),
                            "total": int(mask.sum()), "issued": int(eligible.sum()),
                            "scenarios": len(group_mae), "scenario_mae_mean": float(group_mae.mean()) if len(group_mae) else None,
                            "scenario_mae_bootstrap_95": interval}
        result[key] = {"flags": {n: int(mask.sum()) for n, mask in flags.items()}, "groups": scores}
    with args.out.open("x", encoding="utf-8") as output:
        json.dump({"split": "official_validation", "sampling_seed": seed, "scenarios": scenarios,
                   "paths": len(load), "models": result, "wall_seconds": perf_counter() - start},
                  output, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()

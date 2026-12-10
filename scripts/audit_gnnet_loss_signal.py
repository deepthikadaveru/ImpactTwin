"""Measure configured path-load signal for GNNet drop fraction on the frozen split."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from sklearn.isotonic import IsotonicRegression

from impacttwin.gnn.campaign_quality import score
from impacttwin.gnn.gnnet_audit import training_inventory
from run_gnnet_quality_campaign import cached_development, visit_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--development-cache", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    started = perf_counter()
    data = Path("data")
    seed = 20261209
    root, inventory = training_inventory(data)
    ranked = lambda path: sha256(f"{seed}:{path.relative_to(root).as_posix()}".encode()).digest()
    archives = [min((p for p in inventory if p.parent.name == size), key=ranked)
                for size in sorted({p.parent.name for p in inventory})]
    fit = [b for archive in archives for _, b in visit_archive(archive, root, 0, 12, seed)]
    dev, groups, _ = cached_development(
        data, Path("docs/experiments/gnnet-constrained/development.json.gz"), args.development_cache)

    def fields(batches):
        # Path maximum configured offered-load / capacity is constant across
        # the nodes of a path. Feature 16 preserves the ratio without log1p.
        return [torch.cat(values) for values in zip(*[(x[:, 0, 16], y, valid) for x, _, y, valid in batches], strict=True)]

    load, train_y, valid = fields(fit)
    observed = valid[:, 2]
    model = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1)
    model.fit(load[observed], train_y[observed, 2])
    test_load, target, mask = fields(dev)
    est = torch.zeros_like(target)
    est[:, 2] = torch.from_numpy(model.predict(test_load))
    metrics = score(est, target, mask, groups)
    bins = {}
    for lower, upper in zip((0, .5, .8, 1), (.5, .8, 1, float("inf")), strict=True):
        bins[str(lower)] = {}
        for name, signal, labels, elig in (("train", load, train_y, observed), ("development", test_load, target, mask[:, 2])):
            chosen = (signal >= lower) & (signal < upper) & elig
            values = labels[chosen, 2]
            bins[str(lower)][name] = {"paths": len(values), "positive": int((values > 0).sum()),
                                      "mean": float(values.mean()) if len(values) else None}
    result = {"train_paths": len(train_y), "development_paths": len(target), "load_bins": bins,
              "scores": {group: columns["drop_fraction"] for group, columns in metrics.items()},
              "highest_train_load": float(load.max()), "highest_development_load": float(test_load.max()),
              "development_beyond_train_load": int((test_load > load.max()).sum()),
              "wall_seconds": perf_counter() - started}
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
    print(json.dumps(result["scores"]["core"]))


if __name__ == "__main__":
    main()

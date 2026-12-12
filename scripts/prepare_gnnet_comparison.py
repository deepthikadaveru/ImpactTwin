"""Freeze an archive-grouped in-domain GNNet protocol and profile its CPU worker."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import torch

from impacttwin.gnn.campaign_quality import build_candidate, fit_calibration
from impacttwin.gnn.gnnet_audit import iter_archive, training_inventory
from impacttwin.gnn.models import MODEL_REGISTRY
from impacttwin.gnn.scenario_schedule import rotating_path_ranks
from run_gnnet_quality_campaign import one_update, visit_archive


def key(seed, value):
    return sha256(f"{seed}:{value}".encode()).digest()


def select_archives(root, inventory, visited, seed):
    roles = {role: [] for role in ("selection", "calibration", "evaluation")}
    for size in sorted({p.parent.name for p in inventory}):
        candidates = [p.relative_to(root).as_posix() for p in inventory if p.parent.name == size
                      and p.relative_to(root).as_posix() not in visited]
        chosen = sorted(candidates, key=lambda name: key(seed, name))[:6]
        if len(chosen) != 6:
            raise ValueError(f"Insufficient unseen archives at size {size}")
        for index, role in enumerate(roles):
            roles[role].extend(chosen[2 * index:2 * index + 2])
    return roles


def frozen_paths(root, archives, seed):
    groups = {"core": [], "at_or_above_capacity": [], "long_train_routes": []}
    all_paths = set()
    for archive in archives:
        for meta, data in iter_archive(root / archive, root, {2, 8, 14, 20}):
            if not meta.get("eligible"):
                raise ValueError(f"Expected an eligible scenario in {archive}")
            identity = meta["id"]
            order = np.array(rotating_path_ranks(identity, meta["eligible"], meta["eligible"], 0, seed))
            # Gate tails using configured load and route length, without selecting on outcomes.
            populations = (order[:24], order[data["load_ratio"][order] >= 1][:12],
                           order[data["hops"][order] >= 4][:12])
            for name, ranks in zip(groups, populations, strict=True):
                rows = [(identity, int(data["index"][rank])) for rank in ranks]
                groups[name].extend(rows)
                all_paths.update(rows)
    return {"split": "train", "groups": groups, "records": len(all_paths)}


def profile(root, archive, seed):
    torch.set_num_threads(1)
    start = perf_counter()
    pool = [batch for _, batch in visit_archive(archive, root, 0, 48, seed)]
    preparation = perf_counter() - start
    calibration = fit_calibration(pool)
    batches = pool[::4][:6]
    rows = []
    for threads in (1, 2, 4):
        torch.set_num_threads(threads)
        for size in (12, 24, 48):
            arm_times = {}
            for arch in MODEL_REGISTRY:
                torch.manual_seed(seed)
                model = build_candidate(arch, 16, calibration)
                optimizer = torch.optim.AdamW(model.parameters(), lr=.003)
                elapsed = []
                for _ in range(3):
                    start = perf_counter()
                    for x, edges, y, valid in batches:
                        for begin in range(0, 48, size):
                            rowslice = slice(begin, begin + size)
                            one_update(model, optimizer, (x[rowslice], edges, y[rowslice], valid[rowslice]),
                                       calibration, (0, 1, 2))
                    elapsed.append(perf_counter() - start)
                arm_times[arch] = median(elapsed[1:])
            rows.append({"threads": threads, "paths_per_scenario": size, "seconds": sum(arm_times.values()),
                         "seconds_by_architecture": arm_times})
    # Retain 12 or 24 paths initially to spread equal path budgets over more scenarios.
    choice = min((row for row in rows if row["paths_per_scenario"] <= 24), key=lambda row: row["seconds"])
    return {"preparation_seconds": preparation, "paths_per_arm": 288, "rows": rows, "choice": choice,
            "profile_archive": archive.relative_to(root).as_posix()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root, inventory = training_inventory(args.data)
    prior = {}
    for path in sorted((args.data / "processed").glob("*/progress.pt")):
        state = torch.load(path, map_location="cpu", weights_only=True)
        prior[path.parent.name] = set(state["visits"])
    visited = set().union(*prior.values())
    seed = 20261212
    archives = select_archives(root, inventory, visited, seed)
    reserved = set().union(*map(set, archives.values()))
    eligible_train = [p for p in inventory if p.relative_to(root).as_posix() not in reserved]
    assert len(reserved) == 36 and reserved.isdisjoint(visited)
    probe = sorted((p for p in eligible_train if p.parent.name == "50"),
                   key=lambda p: key(seed, p.relative_to(root).as_posix()))[0]
    config = {"schema": 1, "archives": archives, "previous_progress_overlap": 0,
              "prior_runs": {name: len(rows) for name, rows in prior.items()},
              "groups": {role: frozen_paths(root, paths, seed) for role, paths in archives.items()},
              "profile": profile(root, probe, seed),
              "sampling_seed": seed, "initialization_seeds": [20261212, 20261214],
              "quotas": [3, 9, 37, 146, 400, 794], "epochs": 4}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as output:
        output.write(gzip.compress(json.dumps(config, separators=(",", ":"), allow_nan=False).encode(), mtime=0))
    print(json.dumps({"holdout_archives": len(reserved), "prior_seen_archives": len(visited),
                      "training_archives": len(eligible_train), "profile": config["profile"]}))


if __name__ == "__main__":
    main()

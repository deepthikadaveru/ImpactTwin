"""Draw exact proportional joint-cell samples with rare, load and routing floors."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np

from impacttwin.gnn.constrained_allocation import allocate_joint_quotas
from impacttwin.gnn.gnnet_audit import LOAD_BANDS, iter_archive, training_inventory


def cell_codes(paths):
    return paths["hops"] * 4 + np.searchsorted(LOAD_BANDS, paths["load_ratio"], side="right")


def read_reservations(rows, root, inventory, seed):
    by_pair = {}
    for row in rows:
        if not row.get("eligible"):
            continue
        pair = row["structure"], row["routing"]
        rank = sha256(f"{seed}:{row['id']}".encode()).digest()
        if pair not in by_pair or rank < by_pair[pair][0]:
            by_pair[pair] = rank, row["id"]
    requests = defaultdict(set)
    for _, scenario in by_pair.values():
        archive, index, _ = scenario.rsplit(":", 2)
        requests[archive].add(int(index))
    reservations = {}
    counts = Counter()
    for archive, indices in sorted(requests.items()):
        for row, paths in iter_archive(inventory[archive], root, indices):
            ordinal = Random(f"{seed}:reserved:{row['id']}").randrange(len(paths["index"]))
            code = int(cell_codes(paths)[ordinal])
            cell = f"{row['n']}:{code//4}:{code%4}"
            reservations[row["id"]] = int(paths["index"][ordinal])
            counts[cell] += 1
    if len(reservations) != len(by_pair):
        raise ValueError("Could not reserve a path for each topology–routing pair.")
    return reservations, counts


def draw(root, archives, requested, reserved, deadline):
    offsets = Counter()
    found = []
    uniform = []
    full_offset = 0
    for archive in archives:
        if perf_counter() >= deadline:
            raise TimeoutError("Constrained sampling reached the archive-boundary limit.")
        for row, paths in iter_archive(archive, root):
            if paths is None or not row["eligible"]:
                continue
            indices = paths["index"]
            ranks = requested["uniform"]
            for pick in ranks[bisect_left(ranks, full_offset):bisect_left(ranks, full_offset + len(indices))]:
                uniform.append([row["id"], int(indices[pick-full_offset])])
            full_offset += len(indices)
            codes = cell_codes(paths)
            if row["id"] in reserved:
                keep = indices != reserved[row["id"]]
                indices, codes = indices[keep], codes[keep]
            counts = np.bincount(codes)
            for code in np.flatnonzero(counts):
                cell = f"{row['n']}:{int(code)//4}:{int(code)%4}"
                ranks = requested["cells"].get(cell, ())
                start = offsets[cell]
                end = start + int(counts[code])
                picks = ranks[bisect_left(ranks, start):bisect_left(ranks, end)]
                if picks:
                    group = indices[codes == code]
                    found.extend([row["id"], int(group[pick-start])] for pick in picks)
                offsets[cell] = end
    return found, uniform, dict(offsets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--budget", type=int, default=4896)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-wall-seconds", type=float, default=900)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a fresh output path")
    census = json.loads(Path("docs/experiments/gnnet-coverage/train-audit.json").read_text())
    digest = sha256()
    rows = []
    with gzip.open("data/processed/gnnet-train-scenarios.jsonl.gz", "rb") as stream:
        for line in stream:
            digest.update(line)
            rows.append(json.loads(line))
    if digest.hexdigest() != census["manifest_uncompressed_sha256"]:
        raise ValueError("Training census sidecar does not match the recorded fingerprint.")
    root, archives = training_inventory(args.root)
    inventory = {path.relative_to(root).as_posix(): path for path in archives}
    reserves, floor_counts = read_reservations(rows, root, inventory, args.seed)
    population = census["joint_node_count_hops_load_band"]
    total = sum(population.values())
    high_floor = ceil(args.budget * census["counts"]["paths_load_ge_1"] / total)
    quotas = allocate_joint_quotas(population, args.budget, floor_counts, high_floor)
    uniform = sorted(Random(args.seed).sample(range(total), args.budget))
    by_size = defaultdict(list)
    for archive in archives:
        by_size[archive.parent.name].append(archive)
    offset = 0
    requests = {}
    for size in sorted(by_size, key=int):
        cells = {k: count for k, count in population.items() if k.startswith(f"{size}:")}
        width = sum(cells.values())
        requests[size] = {"uniform": [i-offset for i in uniform if offset <= i < offset+width],
                          "cells": {k: sorted(Random(f"{args.seed}:{k}").sample(
                              range(count-floor_counts[k]), quotas[k]-floor_counts[k])) for k, count in cells.items()}}
        offset += width
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        deadline = perf_counter() + args.max_wall_seconds
        jobs = [pool.submit(draw, root, by_size[size], requests[size], reserves, deadline)
                for size in sorted(by_size, key=int, reverse=True)]
        constrained = [[scenario, index] for scenario, index in reserves.items()]
        ordinary = []
        measured = {}
        for job in jobs:
            picked, sampled, counts = job.result()
            constrained.extend(picked)
            ordinary.extend(sampled)
            measured.update(counts)
    if any(measured.get(k, 0) + floor_counts[k] != count for k, count in population.items()):
        raise ValueError("Scanned cell population differs from the audited counts.")
    for paths in (constrained, ordinary):
        if len(paths) != args.budget or len({tuple(path) for path in paths}) != args.budget:
            raise ValueError("Path count or uniqueness mismatch.")
    output = {"schema_version": 1, "audit_manifest_sha256": digest.hexdigest(),
              "high_load_floor": high_floor, "routing_reservations": len(reserves), "joint_quotas": quotas,
              "cohorts": {f"{args.seed}:{method}": {"paths": paths, "metrics": {str(args.budget): {}}}
                          for method, paths in (("coverage", constrained), ("random_paths", ordinary))}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(args.out, "xt", encoding="utf-8") as stream:
        json.dump(output, stream, separators=(",", ":"))
    print(f"Saved two matched {args.budget}-path cohorts; reserved {len(reserves)} routing pairs.")


if __name__ == "__main__":
    main()

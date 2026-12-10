"""Freeze an expanded, configuration-selected GNNet development benchmark."""

import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np

from impacttwin.gnn.gnnet import iter_gnnet_records
from impacttwin.gnn.gnnet_audit import _archive_members, iter_archive


HISTORICAL_SHA256 = "a0d9deaec55f420d2d886b5531c5b9e314126778f4cae9f04d2b93616e9e459a"


def fingerprint(records):
    digest = sha256()
    for row in records:
        digest.update((json.dumps(row, sort_keys=True) + "\n").encode())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a fresh development manifest path")
    start = perf_counter()
    original = list(iter_gnnet_records(args.root, "validation", 252, True, sample_seed=20261211,
                                       paths_per_scenario=7, archives_per_stratum=4))
    if fingerprint(original) != HISTORICAL_SHA256:
        raise ValueError("Historical validation benchmark changed.")
    excluded = {f"{d}/{a}.gz" for _, d, a, *_ in (row["sample_id"].split(":") for row in original)}
    root = args.root / "gnnet-ch21-dataset-validation"
    strata = defaultdict(list)
    for path in root.glob("*/*/results_*.tar.gz"):
        setting, n, _ = path.relative_to(root).parts
        n = int(n)
        if path.relative_to(root).as_posix() not in excluded:
            strata[setting, 0 if n < 100 else 1 if n < 200 else 2].append(path)
    selected = {}
    groups = defaultdict(list)
    full_counts = Counter()
    status_counts = Counter()
    for key, candidates in sorted(strata.items()):
        rank = lambda path: sha256(f"{args.seed}:{path.relative_to(root).as_posix()}".encode()).digest()
        if len(candidates) < 4:
            raise ValueError(f"Too few validation archives in {key}")
        for archive in sorted(candidates, key=rank)[:4]:
            relative = archive.relative_to(root).as_posix()
            status = _archive_members(archive)["stability.txt"]
            rng = Random(f"{args.seed}:{relative}")
            stable = [i for i, row in enumerate(status) if row.split(";")[2].strip() == "OK"]
            if len(stable) < 3:
                raise ValueError(f"Too few stable validation scenarios in {relative}")
            for row, paths in iter_archive(archive, root, set(rng.sample(stable, 3))):
                n = row["n"]
                eligible = paths["index"]
                if len(eligible) < 6:
                    raise ValueError(f"Too few eligible paths in {row['id']}")
                full_counts["eligible_paths"] += len(eligible)
                full_counts["long_paths"] += int(np.count_nonzero(paths["hops"] > 6))
                full_counts["high_load_paths"] += int(np.count_nonzero(paths["load_ratio"] >= 1))
                core = set(rng.sample(range(len(eligible)), 6))
                chosen = set(core)
                for name, mask in (
                    ("long_extension", paths["hops"] > 6),
                    ("high_load_extension", paths["load_ratio"] >= 1),
                    ("large_extension", np.full(len(eligible), n >= 200)),
                ):
                    candidates = sorted(set(map(int, np.flatnonzero(mask))) - chosen)
                    additions = rng.sample(candidates, min(2, len(candidates)))
                    groups[name].extend([row["id"], int(eligible[i])] for i in additions)
                    chosen.update(additions)
                groups["core"].extend([row["id"], int(eligible[i])] for i in sorted(core))
                for i in chosen:
                    full_path = [row["id"], int(eligible[i])]
                    for name, hit in (("over_six_hops", paths["hops"][i] > 6),
                                      ("at_or_above_capacity", paths["load_ratio"][i] >= 1),
                                      ("at_least_200_nodes", n >= 200)):
                        if hit:
                            groups[name].append(full_path)
                _, index, sim = row["id"].rsplit(":", 2)
                selected.setdefault(relative, {})[int(index)] = (sim, [int(eligible[i]) for i in sorted(chosen)])
                status_counts[n] += 1
    records = list(iter_gnnet_records(args.root, "validation", capacity_features=True,
                                     path_manifest=selected))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(args.out, "xt", encoding="utf-8", compresslevel=5) as stream:
        json.dump({"schema_version": 1, "split": "validation", "seed": args.seed,
                   "historical_record_sha256": HISTORICAL_SHA256, "excluded_historical_archives": sorted(excluded),
                   "record_sha256": fingerprint(records), "archives": len(selected),
                   "scenarios": sum(status_counts.values()), "scenarios_by_size": dict(status_counts),
                   "records": len(records), "candidate_path_counts": dict(full_counts),
                   "groups": dict(groups), "wall_seconds": perf_counter()-start},
                  stream, separators=(",", ":"), allow_nan=False)
    print("Validation:", len(records), "paths", sum(status_counts.values()), "scenarios",
          {key: len(val) for key, val in groups.items()}, fingerprint(records))


if __name__ == "__main__":
    main()

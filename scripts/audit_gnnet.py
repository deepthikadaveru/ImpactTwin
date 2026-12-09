"""Audit GNNet train archives without extraction or path-level exports."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter, process_time

from impacttwin.gnn.gnnet_audit import Summary, iter_archive, training_inventory


def scan(root, archives, destination, deadline):
    summary = Summary()
    cpu = process_time()
    compressed_bytes = 0
    completed = 0
    with gzip.open(destination, "xt", encoding="utf-8", newline="\n", compresslevel=3) as output:
        for archive in archives:
            if perf_counter() >= deadline:
                break
            for data, paths in iter_archive(archive, root):
                summary.add(data, paths)
                output.write(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")
            completed += 1
            compressed_bytes += archive.stat().st_size
            if completed % 100 == 0:
                print(f"{archive.parent.name} nodes: audited {completed}/{len(archives)} archives in this shard", flush=True)
    if sys.platform == "win32":
        from run_gnnet_robustness import peak_working_set
        peak = peak_working_set()
    else:
        peak = None
    return summary, completed, compressed_bytes, process_time() - cpu, peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--archives-per-size", type=int)
    scope.add_argument("--full", action="store_true")
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--max-wall-seconds", type=float, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1 or args.max_wall_seconds <= 0 or (args.archives_per_size is not None and args.archives_per_size < 1):
        parser.error("positive wall limit and archive quota required")
    if args.report.exists() or args.manifest.exists():
        parser.error("choose fresh report and manifest paths")

    root, population = training_inventory(args.root)
    total_bytes = sum(path.stat().st_size for path in population)
    inventory_hash = sha256()
    strata = defaultdict(list)
    for archive in population:
        name = archive.relative_to(root).as_posix()
        inventory_hash.update(f"{name}:{archive.stat().st_size}\n".encode())
        strata[archive.parent.name].append(archive)
    if args.full:
        selected = population
    else:
        selected = []
        for candidates in strata.values():
            ranked = sorted(candidates, key=lambda path: sha256(
                f"{args.seed}:{path.relative_to(root).as_posix()}".encode()).digest())
            selected.extend(ranked[:args.archives_per_size])
        selected.sort()

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    summary = Summary()
    wall = perf_counter()
    deadline = wall + args.max_wall_seconds
    if args.workers == 1:
        scanned = [scan(root, selected, args.manifest, deadline)]
    else:
        by_size = defaultdict(list)
        for archive in selected:
            by_size[archive.parent.name].append(archive)
        scratch = Path(tempfile.mkdtemp(prefix="impacttwin-audit-shards-"))
        shard_files = {size: scratch / f"{size}.jsonl.gz" for size in by_size}
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            jobs = {size: pool.submit(scan, root, by_size[size], shard_files[size], deadline)
                    for size in sorted(by_size, key=int, reverse=True)}
            scanned = [jobs[size].result() for size in by_size]
        with args.manifest.open("xb") as output:
            for part in shard_files.values():
                with part.open("rb") as source:
                    shutil.copyfileobj(source, output)
    for shard, *_ in scanned:
        summary.merge(shard)
    completed = sum(row[1] for row in scanned)
    compressed_bytes = sum(row[2] for row in scanned)
    manifest_hash = sha256()
    with gzip.open(args.manifest, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            manifest_hash.update(block)
    resources = {"wall_seconds": perf_counter() - wall, "worker_cpu_seconds": sum(row[3] for row in scanned),
                 "manifest_bytes": args.manifest.stat().st_size, "workers": args.workers,
                 "shard_worker_peak_working_set_bytes": [row[4] for row in scanned]}
    report = {
        "schema_version": 1, "scope": "official_train", "full_requested": args.full,
        "complete": completed == len(selected), "seed": args.seed,
        "archives_per_size": args.archives_per_size, "population_archives": len(population),
        "population_compressed_bytes": total_bytes, "inventory_path_and_size_sha256": inventory_hash.hexdigest(),
        "planned_archives": len(selected), "audited_archives": completed, "audited_compressed_bytes": compressed_bytes,
        "manifest_uncompressed_sha256": manifest_hash.hexdigest(), "resources": resources, **summary.report(),
    }
    args.report.write_text(json.dumps(report, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("complete", "audited_archives", "resources", "counts", "diversity")}))
    return 0 if report["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())

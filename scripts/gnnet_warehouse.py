"""Audit, ingest, benchmark and restore bounded GNNet training warehouse shards."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
from shutil import disk_usage
from statistics import median
from time import perf_counter

from impacttwin.gnn.gnnet import SPLITS
from impacttwin.gnn.gnnet_audit import _archive_members
from impacttwin.services.dataset_catalog import (
    canonical_sha, configuration_metrics, load_outcomes, load_port_outcomes,
)
from impacttwin.services.gnnet_examples import DEMO_ARCHIVES, child_file, configuration_document
from impacttwin.services.gnnet_warehouse import (
    MEMBERS, inventory, line, open_warehouse, permitted_key, source_path,
)

from benchmark_gnnet_catalog import peak_bytes


def available_keys(root, batch):
    if batch == "first":
        return list(DEMO_ARCHIVES)
    result = []
    for size in range(25, 51, 5):
        keys = [path.relative_to(root).as_posix() for path in (root / str(size)).glob("results_*.tar.gz")]
        candidates = [key for key in keys if permitted_key(key) and key not in DEMO_ARCHIVES]
        if not candidates:
            raise ValueError(f"No additional eligible training archive for {size} nodes.")
        result.append(min(candidates, key=lambda key: sha256(f"20261214:{key}".encode()).digest()))
    return sorted((*DEMO_ARCHIVES, *result)) if batch == "pilot" else result


def out_of_raw(path, data):
    if path == data or any(path.is_relative_to(data / folder) for folder in SPLITS.values()):
        raise ValueError("All warehouse outputs must be outside the original GNNet dataset folders.")


def total_bytes(path):
    return sum(file.stat().st_size for file in path.rglob("*") if file.is_file())


def stats(values):
    ordered = sorted(values)
    return {"n": len(ordered), "median_ms": round(1000 * median(ordered), 3),
            "p95_ms": round(1000 * ordered[(95 * len(ordered) + 99) // 100 - 1], 3)}


def benchmark(mode, warehouse, root, keys):
    results, read_times, decode_times = {}, [], []
    record_counts = {"flows": 0, "ports": 0, "valid_delay": 0, "valid_variance": 0, "valid_loss": 0}
    for key in keys:
        source = source_path(root, key)
        for row in (0, 12, 24):
            started = perf_counter()
            if mode == "archive":
                text = _archive_members(source, tuple(MEMBERS))
                values = {column: text[name][row] for name, column in MEMBERS.items()}
                read_asset = lambda folder, name: child_file(source.parent / folder, name).read_bytes()
            else:
                data = warehouse.members(key, row)
                values = {name: line(value) for name, value in data.items()}
                read_asset = lambda folder, name: warehouse.asset(key, folder, name)
            read_times.append(perf_counter() - started)
            start_decode = perf_counter()
            document = configuration_document(key, row, values["inputs"], values["traffic"], read_asset)
            paths = sorted(load_outcomes(document, values["path_outcomes"]), key=lambda row: (row["source"], row["target"]))
            ports = sorted(load_port_outcomes(document, values["ports_queues"]), key=lambda row: (row["source"], row["target"]))
            counts = (len(paths), len(ports), sum(row["delay"] is not None for row in paths),
                      sum(row["delay_variance"] is not None for row in paths),
                      sum(row["drop_fraction"] is not None for row in paths))
            for name, count in zip(record_counts, counts, strict=True):
                record_counts[name] += count
            results[f"{key}:{row}"] = canonical_sha(
                [document.model_dump(mode="json"), values["stability"], paths, ports, configuration_metrics(document)])
            decode_times.append(perf_counter() - start_decode)
    return {"mode": mode, "reconstructed": len(results), "decoded_sha256": canonical_sha(results),
            "counts": record_counts, "record_retrieval": stats(read_times), "scenario_reconstruction": stats(decode_times)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "ingest", "benchmark", "restore"))
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--warehouse", type=Path)
    parser.add_argument("--batch", choices=("first", "spread", "pilot"), default="first")
    parser.add_argument("--archive", action="append", default=[])
    parser.add_argument("--mode", choices=("archive", "warehouse"), default="warehouse")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = args.data.resolve()
    root = data / SPLITS["train"]
    started = perf_counter()
    if args.command == "audit":
        disk = disk_usage(data)
        result = {"inventory": inventory(data), "disk_total": disk.total, "disk_free": disk.free}
    else:
        if len(args.archive) > 12 or len(set(args.archive)) != len(args.archive):
            parser.error("A bounded batch takes up to 12 distinct archive keys.")
        with ExitStack() as stack:
            warehouse = None
            if args.command != "benchmark" or args.mode == "warehouse" or args.warehouse:
                if args.warehouse is None:
                    parser.error("--warehouse is required for this operation")
                out_of_raw(args.warehouse.resolve(), data)
                warehouse = stack.enter_context(open_warehouse(args.warehouse, write=args.command == "ingest"))
            if args.archive:
                keys = args.archive
            elif args.command == "ingest" or warehouse is None:
                keys = available_keys(root, args.batch)
            else:
                keys = warehouse.keys()
            if not keys or len(keys) > 12 or any(not permitted_key(key) for key in keys):
                parser.error("Select a bounded set of permitted training archives.")
            if args.command == "ingest":
                ingested = [key for key in keys if warehouse.ingest_archive(root, key)]
                records = [warehouse.manifest(key) for key in warehouse.keys()]
                result = {"requested": keys, "ingested": ingested, "published_archives": len(records),
                          "published_scenarios": sum(entry[4] for entry in records),
                          "original_archive_bytes": sum(entry[3] for entry in records),
                          "unique_assets": warehouse.connection.execute("SELECT count(*) FROM assets").fetchone()[0]}
            elif args.command == "benchmark":
                result = benchmark(args.mode, warehouse, root, keys)
            else:
                if args.out is None:
                    parser.error("--out is required for a separate restore directory")
                out_of_raw(args.out.resolve(), data)
                result = {"restored": [str(warehouse.restore(key, args.out)) for key in keys]}
        if args.warehouse is not None:
            result["warehouse_bytes"] = total_bytes(args.warehouse)
    print(json.dumps(result | {"wall_seconds": round(perf_counter() - started, 3),
                               "process_peak_bytes": peak_bytes()}, indent=2))


if __name__ == "__main__":
    main()

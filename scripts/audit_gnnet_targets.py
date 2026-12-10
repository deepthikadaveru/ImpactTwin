"""Count path and directed-port/queue target validity without exporting records."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from impacttwin.gnn.gnnet_audit import MEMBERS, _archive_members, _matrix, _traffic_audit, _topology, training_inventory

PATH_FIELDS = ("avg_bw_raw", "packets_generated", "packets_dropped", "delay", "log_delay",
               "delay_p10", "delay_p20", "delay_p50", "delay_p80", "delay_p90", "jitter")
PORT_FIELDS = ("port_utilization", "port_loss", "port_mean_packet_size",
               "queue_utilization", "queue_loss", "queue_avg_occupancy",
               "queue_max_occupancy", "queue_mean_packet_size")
POSITIVE_EDGES = 2.0 ** (np.arange(-80, 81) / 2)
EDGES = np.r_[-POSITIVE_EDGES[::-1], 0, POSITIVE_EDGES]


def record(report, key, values, mask):
    row = report.setdefault(key, {"examined": 0, "valid": 0, "negative": 0, "nonfinite": 0,
                                  "min": None, "max": None, "zero": 0,
                                  "histogram": np.zeros(len(EDGES) + 1, dtype=np.int64)})
    row["examined"] += values.size
    row["nonfinite"] += int((~np.isfinite(values)).sum())
    row["negative"] += int((values < 0).sum())
    valid = values[mask & np.isfinite(values)]
    row["valid"] += valid.size
    if valid.size:
        row["histogram"] += np.bincount(np.searchsorted(EDGES, valid, side="right"), minlength=len(EDGES)+1)
        low, high = float(valid.min()), float(valid.max())
        row["zero"] += int((valid == 0).sum())
        row["min"] = low if row["min"] is None else min(row["min"], low)
        row["max"] = high if row["max"] is None else max(row["max"], high)


def scan(archives, deadline):
    report = {}
    counts = Counter()
    graph_fields = set()
    for archive in archives:
        if perf_counter() >= deadline:
            break
        data = _archive_members(archive, (*MEMBERS, "linkUsage.txt"))
        for ref, state, traffic, raw_path, raw_port in zip(*(data[key] for key in (*MEMBERS, "linkUsage.txt")), strict=True):
            if state.split(";")[2].strip() != "OK":
                counts["excluded_status"] += 1
                continue
            graph = _topology(archive.parent / "graphs" / ref.split(";")[1])
            n = len(graph)
            graph_fields.update(key for _, _, attrs in graph.edges(data=True) for key in attrs)
            _, rate, packet, _, _ = _traffic_audit(traffic, n*n)
            active = (rate > 0) & (packet > 0)
            active[::n+1] = False
            values = _matrix(raw_path, 11, n*n)[active]
            counts["active_paths"] += len(values)
            counts["scenarios"] += 1
            generated, dropped = values[:, 1], values[:, 2]
            received = np.isfinite(generated) & np.isfinite(dropped) & (dropped >= 0) & (generated > dropped)
            finite_loss = np.isfinite(generated) & (generated > 0) & np.isfinite(dropped) & (dropped >= 0) & (dropped <= generated)
            for i, name in enumerate(PATH_FIELDS):
                column = values[:, i]
                mask = received if i == 4 else received & (column >= 0) if i >= 3 else column >= 0
                record(report, name, column, mask)
            ratios = np.divide(dropped, generated, out=np.zeros_like(dropped), where=finite_loss)
            record(report, "path_drop_fraction", ratios, finite_loss)
            entries = raw_port.rstrip(";").split(";")
            if len(entries) != n*n:
                raise ValueError(f"Invalid port matrix shape in {archive}")
            ports = {i for i, item in enumerate(entries) if item != "-1"}
            edge_ids = {src*n+dst for src, dst in graph.edges()}
            if ports != edge_ids:
                raise ValueError(f"Port observations and configured edges differ in {archive}")
            cells = [entries[i] for i in sorted(ports)]
            if any(item.count(",") != 7 for item in cells):
                raise ValueError(f"Expected a single queue per observed port in {archive}")
            port = _matrix("|" + ";".join(cells), 8, len(cells))
            counts["port_rows"] += len(port)
            for i, name in enumerate(PORT_FIELDS):
                column = port[:, i]
                valid = column >= 0
                if i in (0, 1, 3, 4):
                    valid &= column <= 1
                record(report, name, column, valid)
        counts["archives"] += 1
    return report, counts, graph_fields


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--full", action="store_true")
    scope.add_argument("--archives-per-size", type=int)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seconds", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.workers < 1 or args.seconds < 1 or (args.archives_per_size is not None and args.archives_per_size < 1):
        parser.error("positive limits and a fresh output are required")
    root, inventory = training_inventory("data")
    strata = {}
    for path in inventory:
        strata.setdefault(path.parent.name, []).append(path)
    if not args.full:
        strata = {size: sorted(paths, key=lambda path: sha256(
            f"20261209:{path.relative_to(root).as_posix()}".encode()).digest())[:args.archives_per_size]
            for size, paths in strata.items()}
    start = perf_counter()
    counts = Counter()
    combined = {}
    fields = set()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = [pool.submit(scan, paths, start + args.seconds) for paths in reversed(list(strata.values()))]
        for job in jobs:
            report, seen, attrs = job.result()
            counts.update(seen)
            fields.update(attrs)
            for key, data in report.items():
                row = combined.setdefault(key, {k: None if k in ("min", "max") else
                    np.zeros(len(EDGES) + 1, dtype=np.int64) if k == "histogram" else 0 for k in data})
                for field, value in data.items():
                    if field in ("min", "max"):
                        if value is not None:
                            row[field] = value if row[field] is None else (min if field == "min" else max)(value, row[field])
                    else:
                        row[field] += value
    planned = sum(map(len, strata.values()))
    for row in combined.values():
        row["histogram"] = row["histogram"].tolist()
    result = {"scope": "official_train", "full_requested": args.full, "complete": counts["archives"] == planned,
              "planned_archives": planned, "counts": counts, "targets": combined, "edge_attributes": sorted(fields),
              "archives_per_size": args.archives_per_size, "workers": args.workers,
              "histogram_edges": EDGES.tolist(), "wall_seconds": perf_counter()-start}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({k: result[k] for k in ("counts", "complete", "wall_seconds")}))
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

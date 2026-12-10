"""Bounded train/validation check for directed FIFO port outcomes and bandwidth semantics."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.isotonic import IsotonicRegression

from impacttwin.gnn.gnnet import _with_bandwidth_overrides
from impacttwin.gnn.gnnet_audit import (
    MEMBERS, _archive_members, _bandwidths, _matrix, _routing_layout, _topology, _traffic_audit, training_inventory,
)
from run_gnnet_robustness import peak_working_set


TARGETS = {"port_utilization": 0, "queue_utilization": 3, "queue_mean_occupancy": 5, "queue_max_occupancy": 6}


def read_ports(archive, limit):
    members = (*MEMBERS, "linkUsage.txt")
    raw = _archive_members(archive, members)
    used = 0
    for row, (ref, status, traffic, performance, ports) in enumerate(zip(*(raw[k] for k in members), strict=True)):
        if status.split(";")[2].strip() != "OK":
            continue
        _, topo, route, *override = ref.split(";")
        topo_path = archive.parent / "graphs" / topo
        route_path = archive.parent / "routings" / route
        graph = _topology(topo_path)
        edges, _, _, pair, edge, capacity, _, _ = _routing_layout(topo_path, route_path)
        if override:
            capacity = _bandwidths(_with_bandwidth_overrides(graph, archive.parent / "links_bw" / override[0]), edges)
        n = len(graph)
        entries = ports.rstrip(";").split(";")
        indices = [src * n + dst for src, dst in edges]
        if len(entries) != n*n or set(indices) != {i for i, cell in enumerate(entries) if cell != "-1"}:
            raise ValueError(f"Directed port identity mismatch at {archive}:{row}")
        labels = _matrix("|" + ";".join(entries[i] for i in indices), 8, len(edges))
        _, rate, packets, _, _ = _traffic_audit(traffic, n*n)
        load = np.bincount(edge, weights=rate[pair], minlength=len(edges)) / capacity
        src, dst = np.asarray(edges).T
        features = np.column_stack((load, np.log1p(capacity),
                                    np.bincount(src, minlength=n)[src], np.bincount(dst, minlength=n)[dst],
                                    np.bincount(edge, minlength=len(edges))))
        # The raw bandwidth field is in kbits per simulator time unit.
        records = _matrix(performance, 11, n*n)
        bw, generated, dropped = records[:, :3].T
        valid = ((rate > 0) & (packets > 0) & np.isfinite(bw) & np.isfinite(generated) & np.isfinite(dropped)
                 & (bw > 0) & (generated > 0) & (dropped >= 0) & (dropped <= generated))
        offered = generated[valid] * packets[valid] / 1000
        receiver_proxy = (generated[valid] - dropped[valid]) * packets[valid] / 1000
        size_check = np.column_stack((dropped[valid] / generated[valid], bw[valid] / offered,
                                      (bw[valid] - receiver_proxy) / offered))
        yield features, labels, size_check
        used += 1
        if used == limit:
            return


def errors(y, estimate, mask):
    err = (estimate - y)[mask]
    return {"n": len(err), "mae": float(np.abs(err).mean()), "bias": float(err.mean()),
            "rmse": float(np.sqrt(np.square(err).mean())), "p95": float(np.quantile(np.abs(err), .95))} if len(err) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = perf_counter(), process_time()
    seed = 20261217
    data = Path("data")
    train, inventory = training_inventory(data)
    valid_root = data / "gnnet-ch21-dataset-validation"
    groups = defaultdict(list)
    for archive in inventory:
        groups[("train", archive.parent.name)].append(archive)
    for archive in valid_root.glob("*/*/results_*.tar.gz"):
        setting, size = archive.parent.parent.name, int(archive.parent.name)
        groups[(setting, 0 if size < 100 else 1 if size < 200 else 2)].append(archive)
    train_rows, validation_rows, manifest = [], [], {}
    for (group, band), archives in sorted(groups.items()):
        root = train if group == "train" else valid_root
        rank = lambda p: sha256(f"{seed}:{p.relative_to(root).as_posix()}".encode()).digest()
        archive = min(archives, key=rank)
        manifest[f"{group}/{band}"] = archive.relative_to(root).as_posix()
        rows = list(read_ports(archive, 2))
        if len(rows) != 2:
            raise ValueError(f"Too few eligible scenarios in {archive}")
        (train_rows if group == "train" else validation_rows).extend(rows)
    x, y, train_bw = [np.concatenate(rows) for rows in zip(*train_rows, strict=True)]
    dx, dy, validation_bw = [np.concatenate(rows) for rows in zip(*validation_rows, strict=True)]
    scores = {}
    for name, column in TARGETS.items():
        domain = 1 if column in (0, 3) else np.inf
        mask = np.isfinite(y[:, column]) & (y[:, column] >= 0) & (y[:, column] <= domain)
        check = np.isfinite(dy[:, column]) & (dy[:, column] >= 0) & (dy[:, column] <= domain)
        label = dy[:, column]
        isotonic = IsotonicRegression(out_of_bounds="clip").fit(x[mask, 0], y[mask, column])
        forest = RandomForestRegressor(n_estimators=48, min_samples_leaf=10, random_state=seed, n_jobs=1)
        predictions = {"mean": np.full(len(dx), y[mask, column].mean()),
                       "configured_load_curve": isotonic.predict(dx[:, 0]),
                       "forest": forest.fit(x[mask], y[mask, column]).predict(dx)}
        if column in (0, 3):
            predictions["clipped_offered_load"] = np.clip(dx[:, 0], 0, 1)
        scores[name] = {model: {"overall": errors(label, estimate, check),
                                "at_capacity": errors(label, estimate, check & (dx[:, 0] >= 1))}
                        for model, estimate in predictions.items()}
    bandwidth = {}
    for name, rows in (("train", train_bw), ("development", validation_bw)):
        bandwidth[name] = {}
        for group, keep in (("all", np.ones(len(rows), dtype=bool)), ("drop_ge_5pct", rows[:, 0] >= .05)):
            x = rows[keep]
            if len(x):
                bandwidth[name][group] = {"n": len(x), "median_raw_over_generated_rate_proxy": float(np.median(x[:, 1])),
                                          "median_abs_generated_rate_relative_error": float(np.median(np.abs(x[:, 1] - 1))),
                                          "median_abs_delivered_rate_relative_error": float(np.median(np.abs(x[:, 2])))}
    result = {"seed": seed, "archives": manifest, "train_scenarios": len(train_rows),
              "development_scenarios": len(validation_rows), "train_ports": len(y), "development_ports": len(dy),
              "scores": scores, "bandwidth_semantics": bandwidth, "resources": {"wall_seconds": perf_counter() - start,
                 "cpu_seconds": process_time() - cpu, "peak_ram_bytes": peak_working_set() if os.name == "nt" else None}}
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2, allow_nan=False)
    print(json.dumps(result["bandwidth_semantics"]))


if __name__ == "__main__":
    main()

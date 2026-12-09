"""Compare nested GNNet training samples against the audited eligible population."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict, deque
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np

from impacttwin.gnn.gnnet_audit import LOAD_BANDS, iter_archive, training_inventory


def rank(seed, value):
    return sha256(f"{seed}:{value}".encode()).digest()


def interleave(groups):
    """Emit one item per nonempty group each cycle."""
    queue = deque(map(iter, groups))
    while queue:
        group = queue.popleft()
        item = next(group, None)
        if item is not None:
            yield item
            queue.append(group)


def bins(values):
    if not values:
        return []
    low = min(values)
    return sorted({float(value) for value in np.quantile(values, (.25, .5, .75), method="inverted_cdf")
                   if value > low})


def histogram_bins(histogram, extrema):
    cumulative = np.cumsum(histogram["counts"])
    selected = set()
    for q in (.25, .5, .75):
        slot = int(np.searchsorted(cumulative, q * cumulative[-1]))
        if slot and slot <= len(histogram["edges"]):
            edge = histogram["edges"][slot - 1]
            if extrema[0] < edge <= extrema[1]:
                selected.add(edge)
    return sorted(selected)


def scenario_joint(row, boundaries):
    return (row["structure"], bisect_right(boundaries["intensity"], row["intensity"]),
            bisect_right(boundaries["mean_hops"], row["mean_hops"]),
            bisect_right(boundaries["min_capacity"], row["min_capacity"]),
            bisect_right(LOAD_BANDS, row["max_load_ratio"]))


def coverage_order(rows, seed, boundaries):
    # Visit structures and each of their graph/routing pairs in round robin.
    # Within each pair visit distinct joint cells before revisiting a cell.
    population = Counter(scenario_joint(row, boundaries) for row in rows)
    structures = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for row in rows:
        structures[row["structure"]][row["routing"]][scenario_joint(row, boundaries)].append(row)
    queues = []
    for structure in sorted(structures, key=lambda key: rank(seed, key)):
        routes = structures[structure]
        route_queues = []
        for key in sorted(routes, key=lambda key: rank(seed, key)):
            strata = routes[key]
            ordered = sorted(strata, key=lambda cell: (population[cell], rank(seed, cell)))
            route_queues.append(interleave([sorted(strata[cell], key=lambda row: rank(seed, row["id"]))
                                            for cell in ordered]))
        queues.append(interleave(route_queues))
    return interleave(queues)


def path_priority(paths, boundaries, seed, scenario):
    columns = [np.searchsorted(boundaries[field], paths[field], side="right")
               for field in ("hops", "rate", "bottleneck", "load_ratio")]
    cells = defaultdict(list)
    for ordinal, key in enumerate(zip(*columns, strict=True)):
        cells[key].append(ordinal)
    ordered = sorted(cells, key=lambda cell: (len(cells[cell]), rank(seed, f"{scenario}:{cell}")))
    return interleave(sorted(cells[cell], key=lambda i: rank(seed, f"{scenario}:{paths['index'][i]}"))
                      for cell in ordered)


def plans(all_rows, rows, seed, budget, quota, thresholds):
    cumulative = np.cumsum([row["eligible"] for row in rows]).tolist()
    ordinary = []
    for pid in Random(seed).sample(range(cumulative[-1]), budget):
        scenario = bisect_right(cumulative, pid)
        ordinary.append((rows[scenario]["id"], pid - (cumulative[scenario - 1] if scenario else 0)))
    by_size = defaultdict(lambda: defaultdict(list))
    for row in all_rows:
        archive, _, _ = row["id"].rsplit(":", 2)
        if row["status"] == "OK":
            by_size[archive.split("/")[0]][archive].append(row)
    iterator = []
    path_rng = {}
    for size, archives in sorted(by_size.items()):
        chosen = []
        for archive in sorted(archives, key=lambda value: rank(seed, value))[:budget // quota // len(by_size)]:
            rng = Random(f"{seed}:train:{archive}")
            row = rng.choice(archives[archive])
            if row["eligible"] < quota:
                raise ValueError(f"Seeded sampler quota exceeds eligibility in {row['id']}")
            path_rng[row["id"]] = rng
            chosen.append(row)
        iterator.append(chosen)
    seeded = [(row["id"], i) for row in interleave(iterator) for i in range(quota)]
    selected = []
    for row in coverage_order(rows, seed, thresholds["scenario"]):
        selected.extend((row["id"], i) for i in range(min(row["eligible"], quota, budget - len(selected))))
        if len(selected) == budget:
            break
    if len(ordinary) != len(seeded) or len(seeded) != len(selected):
        raise ValueError("The audited pool cannot provide equal nested budgets")
    return {"random_paths": ordinary, "seeded": seeded, "coverage": selected}, path_rng


def total_variation(sample, population):
    length = sum(sample.values())
    total = sum(population.values())
    return .5 * sum(abs(sample.get(k, 0) / length - population.get(k, 0) / total)
                    for k in sample.keys() | population.keys())


def summarize(selected, census, eligible_rows, thresholds):
    scenarios = {item["scenario"] for item in selected}
    sampled_rows = [eligible_rows[sid] for sid in scenarios]
    joint = Counter(f"{x['n']}:{int(x['hops'])}:{bisect_right(LOAD_BANDS, x['load_ratio'])}" for x in selected)
    population = census["joint_node_count_hops_load_band"]
    rare = {key for key, count in population.items() if count / census["counts"]["eligible_paths"] < .001}
    scenario_joint_population = Counter(scenario_joint(row, thresholds["scenario"]) for row in eligible_rows.values())
    scenario_joint_sample = Counter(scenario_joint(row, thresholds["scenario"]) for row in sampled_rows)
    marginal = {}
    for feature in ("hops", "rate", "bottleneck", "load_ratio"):
        hist = census["histograms"][feature]
        counts = Counter(np.searchsorted(hist["edges"], [x[feature] for x in selected], side="right"))
        marginal[feature] = total_variation(counts, dict(enumerate(hist["counts"])))
    return {"paths": len(selected), "scenarios": len(scenarios),
            "structures": len({row["structure"] for row in sampled_rows}),
            "graph_routing_pairs": len({(row["structure"], row["routing"]) for row in sampled_rows}),
            "sizes": dict(Counter(x["n"] for x in selected)),
            "paths_load_ge_0_8": sum(x["load_ratio"] >= .8 for x in selected),
            "paths_load_ge_1": sum(x["load_ratio"] >= 1 for x in selected),
            "joint_cells_seen": len(joint), "joint_cells_population": len(population),
            "joint_population_mass_seen": sum(population[k] for k in joint) / sum(population.values()),
            "rare_joint_cells_seen": len(joint.keys() & rare), "rare_joint_cells_population": len(rare),
            "joint_total_variation": total_variation(joint, population),
            "scenario_joint_cells_seen": len(scenario_joint_sample),
            "scenario_joint_cells_population": len(scenario_joint_population),
            "scenario_joint_total_variation": total_variation(scenario_joint_sample, scenario_joint_population),
            "marginal_total_variation": marginal}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="data", type=Path)
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--scenarios", required=True, type=Path)
    parser.add_argument("--budgets", required=True, type=int, nargs="+")
    parser.add_argument("--seeds", required=True, type=int, nargs="+")
    parser.add_argument("--paths-per-scenario", default=12, type=int)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a fresh output path")
    start = perf_counter()
    census = json.loads(args.audit.read_text(encoding="utf-8"))
    if not census["complete"] or census["scope"] != "official_train":
        parser.error("a completed training audit of the comparison pool is required")
    manifest_digest = sha256()
    all_rows = []
    with gzip.open(args.scenarios, "rb") as stream:
        for line in stream:
            manifest_digest.update(line)
            all_rows.append(json.loads(line))
    if manifest_digest.hexdigest() != census["manifest_uncompressed_sha256"]:
        raise ValueError("Scenario manifest does not match audit report")
    rows = [row for row in all_rows if row.get("eligible")]
    row_by_id = {row["id"]: row for row in rows}
    budgets = sorted(set(args.budgets))
    quota = args.paths_per_scenario
    if quota < 1 or min(budgets) <= 0 or any(b % (quota * len(census["eligible_scenarios_by_size"])) for b in budgets):
        parser.error("each budget must be a positive multiple of quota × number of sizes")
    fields = ("intensity", "mean_hops", "min_capacity")
    thresholds = {
        "scenario": {field: bins([row[field] for row in rows]) for field in fields},
        **{field: histogram_bins(census["histograms"][field], census["extrema"][field])
           for field in ("hops", "rate", "bottleneck")},
        "load_ratio": list(LOAD_BANDS),
    }
    requests = defaultdict(lambda: defaultdict(list))
    selection = {}
    for seed in args.seeds:
        methods, rng = plans(all_rows, rows, seed, budgets[-1], quota, thresholds)
        for method, planned in methods.items():
            key = f"{seed}:{method}"
            selection[key] = [None] * len(planned)
            for slot, (scenario, ordinal) in enumerate(planned):
                archive, index, _ = scenario.rsplit(":", 2)
                requests[archive][int(index)].append((key, method, scenario, seed, slot, ordinal, rng.get(scenario)))
    root, population = training_inventory(args.root)
    available = {path.relative_to(root).as_posix(): path for path in population}
    for filename, requested in sorted(requests.items()):
        for row, paths in iter_archive(available[filename], root, set(requested)):
            index = int(row["id"].rsplit(":", 2)[1])
            priorities = {}
            for key, method, scenario, seed, slot, ordinal, rng in requested[index]:
                if row != row_by_id[scenario]:
                    raise ValueError(f"Audited metadata no longer matches {scenario}")
                if method == "seeded" and key not in priorities:
                    ordinal_by_index = {i: j for j, i in enumerate(paths["index"])}
                    priorities[key] = [ordinal_by_index[i] for i in rng.sample(range(row["n"] ** 2), row["n"] ** 2)
                                       if i in ordinal_by_index][:quota]
                elif method == "coverage" and key not in priorities:
                    order = path_priority(paths, thresholds, seed, scenario)
                    priorities[key] = [next(order) for _ in range(min(quota, len(paths["index"])))]
                chosen = ordinal if method == "random_paths" else priorities[key][ordinal]
                selection[key][slot] = {
                    "scenario": scenario, "n": row["n"], "index": int(paths["index"][chosen]),
                    **{field: float(paths[field][chosen]) for field in ("hops", "rate", "bottleneck", "load_ratio")},
                }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    output = (gzip.open(args.out, "xt", encoding="utf-8", compresslevel=5)
              if args.out.suffix == ".gz" else args.out.open("x", encoding="utf-8"))
    with output as stream:
        comparisons = {}
        for key, selected in selection.items():
            if len({(x["scenario"], x["index"]) for x in selected}) != len(selected):
                raise ValueError(f"Duplicate path in {key}")
            comparisons[key] = {
                "paths": [[x["scenario"], x["index"]] for x in selected],
                "metrics": {b: summarize(selected[:b], census, row_by_id, thresholds) for b in budgets},
            }
        json.dump({"schema_version": 1, "audit_manifest_sha256": manifest_digest.hexdigest(),
                   "boundaries": thresholds, "budget_rule": "prefix of listed paths",
                   "paths_per_scenario": quota, "wall_seconds": perf_counter() - start,
                   "cohorts": comparisons}, stream, separators=(",", ":"), allow_nan=False)
    print(f"Compared {len(selection)} seeded methods at budgets {budgets}; read {len(requests)} archives.")


if __name__ == "__main__":
    main()

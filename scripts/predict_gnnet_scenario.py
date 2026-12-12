"""Run four-model inference on a complete configured GNNet scenario."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import torch

from impacttwin.gnn.campaign import TARGETS, configuration_batch
from impacttwin.gnn.campaign_quality import build_candidate, decode, standardized
from impacttwin.gnn.gnnet import _read_route_file, _scenario_load, _traffic_values, _with_bandwidth_overrides
from impacttwin.gnn.gnnet_audit import _archive_members, _topology
from impacttwin.gnn.models import MODEL_REGISTRY
from run_gnnet_quality_campaign import read_comparison_plan


def scenario(root, identity):
    archive, row, sim_id = identity.rsplit(":", 2)
    path = root / archive
    source = _archive_members(path, ("input_files.txt", "traffic.txt"))
    actual, graph_name, route_name, *override = source["input_files.txt"][int(row)].split(";")
    if actual != sim_id:
        raise ValueError("Frozen scenario identity changed")
    graph = _topology(path.parent / "graphs" / graph_name)
    if override:
        graph = _with_bandwidth_overrides(graph, path.parent / "links_bw" / override[0])
    n = len(graph)
    routes = _read_route_file(path.parent / "routings" / route_name, n)
    traffic = _traffic_values(source["traffic.txt"][int(row)], n * n)
    return graph, routes, traffic


def predict(model, norm, graph, routes, traffic, pairs):
    shared = _scenario_load(graph, routes, traffic)
    estimates = []
    limits = []
    with torch.inference_mode():
        for start in range(0, len(pairs), 24):
            rows = pairs[start:start + 24]
            x, edges = configuration_batch(graph, routes, shared, rows)
            outputs = decode(model(standardized(x, norm), edges), norm).tolist()
            for (src, dst, _, _), output in zip(rows, outputs, strict=True):
                route = routes[src, dst]
                capacities = [shared[0][link] for link in zip(route, route[1:])]
                ratio = max(shared[1][link] / shared[0][link] for link in zip(route, route[1:]))
                supported = (25 <= len(graph) <= 50 and len(route) - 1 <= 6 and ratio <= 2.267106
                             and min(capacities) >= 10_000 and max(capacities) <= 100_000)
                estimates.append(dict(zip(TARGETS, output, strict=True)) if supported else None)
                limits.append(None if supported else "Outside observed training topology, hops, capacity or load range")
    return estimates, limits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--seed-run", required=True, type=Path)
    parser.add_argument("--stage", required=True, type=int)
    parser.add_argument("--nodes", type=int, choices=(25, 30, 35, 40, 45, 50), default=25)
    changes = parser.add_mutually_exclusive_group()
    changes.add_argument("--change-capacity", nargs=3, type=int, metavar=("SOURCE", "DESTINATION", "CAPACITY"))
    changes.add_argument("--suggest-capacity-change", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    plan = read_comparison_plan(args.plan)
    plan_hash = sha256(args.plan.read_bytes()).hexdigest()
    identity = next(name for name, _ in plan["groups"]["evaluation"]["groups"]["core"]
                    if name.startswith(f"{args.nodes}/"))
    graph, routes, traffic = scenario(Path("data/gnnet-ch21-dataset-train"), identity)
    change = args.change_capacity
    if args.suggest_capacity_change:
        a, b, data = sorted(graph.edges(data=True), key=lambda row: (row[0], row[1]))[0]
        cap = float(data["bandwidth"])
        change = [a, b, max(10_000, int(cap * .8)) if cap > 10_000 else 12_000]
    proposed = None
    if change:
        src, dst, cap = change
        if not graph.is_directed() or not graph.has_edge(src, dst) or cap <= 0:
            parser.error("Choose an existing directed edge and positive capacity")
        proposed = graph.copy()
        edge = next(iter(proposed[src][dst].values())) if proposed.is_multigraph() else proposed[src][dst]
        edge["bandwidth"] = cap
    pairs = [(i, j, rate, packet) for k, (rate, packet) in enumerate(traffic)
             for i, j in [divmod(k, len(graph))] if i != j and rate > 0 and packet > 0]
    result = {"scenario": identity, "plan_sha256": plan_hash, "eligible_for_production": False,
              "units": {"delay": "simulator time units", "delay_variance": "squared simulator time units",
                        "drop_fraction": "fraction", "configuration": "GNNet archived units"},
              "links": [(a, b, d["bandwidth"]) for a, b, d in graph.edges(data=True)],
              "paths": [{"source": a, "destination": b, "route": routes[a, b], "configured_rate": rate,
                         "packet_size": packet} for a, b, rate, packet in pairs],
              "proposal": change, "models": {}}
    for name in MODEL_REGISTRY:
        path = args.seed_run / f"stage-{args.stage}-{name}.pt"
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        if checkpoint["config"].get("comparison_plan") != plan_hash or checkpoint["name"] != name:
            raise ValueError(f"Checkpoint protocol or architecture mismatch: {path}")
        model = build_candidate(name, checkpoint["config"]["hidden"], checkpoint["calibration"])
        model.load_state_dict(checkpoint["model"])
        model.eval()
        estimates, flags = predict(model, checkpoint["calibration"], graph, routes, traffic, pairs)
        values = {"checkpoint": str(path), "sha256": sha256(path.read_bytes()).hexdigest(),
                  "baseline": estimates, "baseline_flags": flags}
        if proposed is not None:
            after, flags = predict(model, checkpoint["calibration"], proposed, routes, traffic, pairs)
            values.update(proposed=after, proposed_flags=flags, delta=[
                {target: right[target] - left[target] for target in TARGETS} if left and right else None
                for left, right in zip(estimates, after, strict=True)])
        result["models"][name] = values
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(result, output, allow_nan=False)
    print(json.dumps({"paths": len(pairs), "architectures": list(result["models"]), "out": str(args.out)}))


if __name__ == "__main__":
    main()

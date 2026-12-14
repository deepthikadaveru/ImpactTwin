"""Read-only characterization of GNNet training archives at scenario/path granularity."""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import tarfile
import warnings

import numpy as np

from .gnnet import SPLITS, _parse_gml, _read_route_file, _traffic_values, _with_bandwidth_overrides


MEMBERS = ("input_files.txt", "stability.txt", "traffic.txt", "simulationResults.txt")
LOAD_BANDS = (0.5, 0.8, 1.0)
LOG_EDGES = 2.0 ** (np.arange(-128, 257, dtype=float) / 8)
HISTOGRAM_EDGES = {
    "intensity": LOG_EDGES, "rate": LOG_EDGES, "packet_size": LOG_EDGES, "delay": LOG_EDGES,
    "capacity": LOG_EDGES, "bottleneck": LOG_EDGES,
    "load_ratio": np.unique(np.r_[np.arange(0, 2.01, .025), LOAD_BANDS, LOG_EDGES[LOG_EDGES > 2.01]]),
    "link_load_ratio": np.unique(np.r_[np.arange(0, 2.01, .025), LOAD_BANDS, LOG_EDGES[LOG_EDGES > 2.01]]),
    "hops": np.arange(.5, 50.5, 1),
}


def training_inventory(root):
    root = Path(root)
    root = root if root.name == SPLITS["train"] else root / SPLITS["train"]
    archives = sorted(root.glob("[0-9]*/results_*.tar.gz"))
    if not archives:
        raise ValueError(f"No official training archives under {root}")
    return root, archives


def _archive_members(archive, members=MEMBERS):
    found = {}
    with tarfile.open(archive, "r|gz", bufsize=256 * 1024) as source:
        for member in source:
            name = Path(member.name).name
            if member.isfile() and name in members:
                if name in found:
                    raise ValueError(f"Duplicate {name} in {archive}")
                found[name] = source.extractfile(member).read().decode("utf-8").splitlines()
    if found.keys() != set(members) or len({len(rows) for rows in found.values()}) != 1:
        raise ValueError(f"Missing or misaligned members in {archive}")
    return found


@lru_cache(maxsize=16)
def _topology(graph_path):
    return _parse_gml(graph_path)


@lru_cache(maxsize=128)
def _routing_layout(graph_path, route_path):
    graph = _topology(graph_path)
    n = len(graph)
    if sorted(graph) != list(range(n)):
        raise ValueError(f"Noncompact node IDs in {graph_path}")
    edges = sorted(graph.edges())
    if len(edges) != len(set(edges)):
        raise ValueError(f"Parallel links need port-level routes in {graph_path}")
    if not graph.is_directed():
        edges = sorted(edges + [(dst, src) for src, dst in edges])
    edge_indices = {edge: i for i, edge in enumerate(edges)}
    routes = _read_route_file(route_path, n)
    lengths = np.zeros(n * n, dtype=np.int16)
    padded = np.full((n * n, max(len(route) - 1 for route in routes.values())), len(edges), dtype=np.int32)
    for (src, dst), route in routes.items():
        position = src * n + dst
        hops = [edge_indices[edge] for edge in zip(route, route[1:])]
        lengths[position] = len(hops)
        padded[position, :len(hops)] = hops
    real = padded < len(edges)
    capacity = _bandwidths(graph, edges)
    topology_id = sha256(json.dumps([n, graph.is_directed(), edges]).encode()).hexdigest()
    route_id = sha256(json.dumps(sorted(routes.items())).encode()).hexdigest()
    return (edges, lengths, padded, np.nonzero(real)[0], padded[real], capacity,
            topology_id, route_id)


def _bandwidths(graph, edges):
    capacities = np.asarray([
        (next(iter(graph[src][dst].values())) if graph.is_multigraph() else graph[src][dst])["bandwidth"]
        for src, dst in edges
    ], dtype=float)
    if np.any(~np.isfinite(capacities) | (capacities <= 0)):
        raise ValueError("Nonpositive or nonfinite bandwidth")
    return capacities


def _matrix(line, width, npaths):
    _, separator, body = line.partition("|")
    body = body.rstrip(";")
    entries = body.split(";")
    if not separator or len(entries) != npaths or any(row.count(",") != width - 1 for row in entries):
        raise ValueError(f"Expected {npaths} entries with {width} numeric fields")
    # The official single-flow format has fixed-width numeric rows here.
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        try:
            value = np.fromstring(body.replace(";", ","), sep=",")
        except DeprecationWarning as exc:
            raise ValueError("Invalid numeric matrix") from exc
    if value.size != width * npaths:
        raise ValueError(f"Expected {width} numeric fields per matrix entry")
    return value.reshape(npaths, width)


def directed_port_matrix(raw, node_count, edges):
    entries = raw.rstrip(";").split(";")
    indices = [int(source) * node_count + int(target) for source, target in edges]
    if len(entries) != node_count**2 or set(indices) != {i for i, cell in enumerate(entries) if cell != "-1"}:
        raise ValueError("Directed port measurements do not match the configured links.")
    return _matrix("|" + ";".join(entries[index] for index in indices), 8, len(indices))


def _traffic_audit(line, npaths):
    # Poisson/binomial rows have nine fields. Match the exact inactive marker
    # with delimiter guards before padding it for fixed-width parsing.
    prefix, separator, body = line.partition("|")
    inactive = "-1,0,-1,0,0"
    padded = (";" + body.rstrip(";") + ";").replace(f";{inactive};", f";{inactive},0,0,0,0;")
    # Adjacent inactive markers share a delimiter.
    padded = padded.replace(f";{inactive};", f";{inactive},0,0,0,0;")
    try:
        values = _matrix(prefix + separator + padded.strip(";"), 9, npaths)
        kinds = values[:, 0].astype(int)
        if np.any(~np.isin(values[:, 0], [-1, 0])) or np.any(values[kinds == 0, 4] != 2):
            raise ValueError("Traffic matrix uses another distribution")
        sizes = values[:, 4].astype(int)
        sizes[kinds == -1] = -1
        rate, packet = values[:, 1], values[:, 5]
        if np.any(~np.isfinite(rate) | ~np.isfinite(packet) | (rate < 0) | (packet < 0)
                  | ((rate > 0) & (packet == 0))):
            raise ValueError("Invalid rate or packet size")
    except ValueError:
        rate, packet = np.asarray(_traffic_values(line, npaths)).T
        from .gnnet import _TIME_DIST_LENGTHS
        kinds = np.empty(npaths, dtype=int)
        sizes = np.empty(npaths, dtype=int)
        for index, entry in enumerate(body.rstrip(";").split(";")):
            fields = entry.split(",")
            kinds[index] = int(float(fields[0]))
            sizes[index] = -1 if kinds[index] == -1 else int(float(fields[_TIME_DIST_LENGTHS[kinds[index]]]))
    return float(prefix), rate, packet, kinds, sizes


def iter_archive(archive, root, selected=None, *, training_inputs=False):
    """Yield one scenario at a time. No path feature matrix or graph is serialized."""
    rows = _archive_members(archive)
    for index, (reference, status, traffic, results) in enumerate(zip(*(rows[key] for key in MEMBERS), strict=True)):
        if selected is not None and index not in selected:
            continue
        parts = reference.split(";")
        status_fields = status.split(";")
        if len(parts) not in (3, 4) or len(status_fields) < 3:
            raise ValueError(f"Malformed scenario at {archive}:{index}")
        sim_id, graph_name, route_name, *override = parts
        state = status_fields[2].strip()
        scenario_id = f"{archive.relative_to(root).as_posix()}:{index}:{sim_id}"
        if state != "OK":
            yield {"id": scenario_id, "status": state}, None
            continue
        graph_path = archive.parent / "graphs" / graph_name
        route_path = archive.parent / "routings" / route_name
        edges, hops, route_edges, pair_ids, edge_ids, capacity, structure, routing = _routing_layout(graph_path, route_path)
        if override:
            graph = _with_bandwidth_overrides(_topology(graph_path), archive.parent / "links_bw" / override[0])
            capacity = _bandwidths(graph, edges)
        n = len(_topology(graph_path))
        intensity, rate, packet, time_kind, size_kind = _traffic_audit(traffic, n * n)
        if not np.isfinite(intensity) or intensity < 0:
            raise ValueError(f"Invalid intensity in {scenario_id}")
        labels = _matrix(results, 11, n * n)
        active = (rate > 0) & (packet > 0)
        active[::n + 1] = False
        if np.any(active & (hops == 0)):
            raise ValueError(f"Missing active route in {scenario_id}")
        eligible = active & np.isfinite(labels[:, 1]) & (labels[:, 1] > 0) & np.isfinite(labels[:, 3]) & (labels[:, 3] >= 0)
        indices = np.flatnonzero(eligible)
        loads = np.bincount(edge_ids, weights=np.where(active, rate, 0)[pair_ids], minlength=len(edges)) / capacity
        route_indices = route_edges[indices]
        paths = {"index": indices, "rate": rate[indices], "packet_size": packet[indices], "delay": labels[indices, 3],
                 "hops": hops[indices], "bottleneck": np.r_[capacity, np.inf][route_indices].min(axis=1),
                 "load_ratio": np.r_[loads, 0][route_indices].max(axis=1),
                 "time_distribution": time_kind[indices], "size_distribution": size_kind[indices]}
        metadata = {"id": scenario_id, "status": state, "n": n, "graph": graph_name, "route": route_name,
                    "structure": structure, "routing": routing, "intensity": intensity,
                    "active": int(active.sum()), "eligible": len(indices), "override": bool(override),
                    "mean_hops": float(paths["hops"].mean()) if len(indices) else None,
                    "min_capacity": float(capacity.min()), "max_load_ratio": float(loads.max())}
        values = {**paths, "capacity": capacity, "link_load_ratio": loads}
        if training_inputs:
            values.update(graph_path=graph_path, route_path=route_path,
                          override_path=archive.parent / "links_bw" / override[0] if override else None,
                          traffic_rows=np.column_stack((rate, packet)), target_rows=labels[indices])
        yield metadata, values


class Summary:
    def __init__(self):
        self.counts = Counter()
        self.statuses = Counter()
        self.size_counts = Counter()
        self.structures = set()
        self.routes = set()
        self.graph_files = set()
        self.routing_files = set()
        self.graph_routing_pairs = set()
        self.distributions = {"time": Counter(), "size": Counter()}
        self.histograms = {name: np.zeros(len(edges) + 1, dtype=np.int64) for name, edges in HISTOGRAM_EDGES.items()}
        self.extrema = {}
        self.joint = Counter()

    def add(self, scenario, paths):
        self.statuses[scenario["status"]] += 1
        if paths is None:
            return
        self.counts["active_paths"] += scenario["active"]
        self.counts["eligible_paths"] += scenario["eligible"]
        self.counts["active_without_eligible_label"] += scenario["active"] - scenario["eligible"]
        self.counts["eligible_scenarios"] += bool(scenario["eligible"])
        self.counts["bandwidth_overrides"] += scenario["override"]
        if scenario["eligible"]:
            self.size_counts[scenario["n"]] += 1
            self.structures.add(scenario["structure"])
            self.routes.add(scenario["routing"])
            self.graph_files.add((scenario["n"], scenario["graph"]))
            self.routing_files.add((scenario["n"], scenario["route"]))
            self.graph_routing_pairs.add((scenario["structure"], scenario["routing"]))
        for field, key in (("time_distribution", "time"), ("size_distribution", "size")):
            values, counts = np.unique(paths[field], return_counts=True)
            self.distributions[key].update({int(i): int(j) for i, j in zip(values, counts, strict=True)})
        for field, edges in HISTOGRAM_EDGES.items():
            values = np.asarray([scenario["intensity"]]) if field == "intensity" else paths[field]
            self.histograms[field] += np.bincount(np.searchsorted(edges, values, side="right"),
                                                 minlength=len(edges) + 1)
            if values.size:
                lo, hi = self.extrema.get(field, (float("inf"), float("-inf")))
                self.extrema[field] = (min(lo, float(values.min())), max(hi, float(values.max())))
        load_band = np.searchsorted(LOAD_BANDS, paths["load_ratio"], side="right")
        self.counts["paths_load_ge_0_8"] += int(np.count_nonzero(load_band >= 2))
        self.counts["paths_load_ge_1"] += int(np.count_nonzero(load_band >= 3))
        self.counts["links_load_ge_1"] += int(np.count_nonzero(paths["link_load_ratio"] >= 1))
        self.counts["scenarios_link_load_ge_1"] += scenario["max_load_ratio"] >= 1
        bins, counts = np.unique(paths["hops"] * 4 + load_band, return_counts=True)
        self.joint.update({f"{scenario['n']}:{int(code)//4}:{int(code)%4}": int(count)
                           for code, count in zip(bins, counts, strict=True)})

    def report(self):
        return {"counts": dict(self.counts), "statuses": dict(self.statuses), "eligible_scenarios_by_size": dict(self.size_counts),
                "diversity": {"structures": len(self.structures), "route_fingerprints": len(self.routes),
                              "graph_files": len(self.graph_files), "routing_files": len(self.routing_files),
                              "graph_routing_pairs": len(self.graph_routing_pairs)},
                "distributions": self.distributions, "extrema": self.extrema,
                "histograms": {name: {"edges": HISTOGRAM_EDGES[name].tolist(), "counts": counts.tolist()}
                               for name, counts in self.histograms.items()},
                "joint_node_count_hops_load_band": dict(self.joint)}

    def merge(self, other):
        for field in ("counts", "statuses", "size_counts", "structures", "routes", "graph_files",
                      "routing_files", "graph_routing_pairs", "joint"):
            getattr(self, field).update(getattr(other, field))
        for field, histogram in other.histograms.items():
            self.histograms[field] += histogram
        for field, counts in other.distributions.items():
            self.distributions[field].update(counts)
        for field, (minimum, maximum) in other.extrema.items():
            low, high = self.extrema.get(field, (minimum, maximum))
            self.extrema[field] = min(low, minimum), max(high, maximum)

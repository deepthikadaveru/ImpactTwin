"""Streaming parser for the official GNNet challenge dataset archives.

Each emitted JSONL record represents one active source-destination path on a
network graph. The target is mean per-packet delay from simulationResults.txt.
The archive is read in-place; result archives are not extracted to disk.
"""
from __future__ import annotations
import argparse, json, tarfile
from hashlib import sha256
from math import isfinite
from pathlib import Path
from random import Random
from collections import defaultdict
from typing import Iterator
import networkx as nx
import numpy as np

SPLITS = {
    "train": "gnnet-ch21-dataset-train",
    "validation": "gnnet-ch21-dataset-validation",
    "test": "gnnet-ch21-dataset-test",
    "test-with-labels": "gnnet-ch21-dataset-test-with-labels",
}

def _read_member(tf: tarfile.TarFile, suffix: str) -> list[str]:
    matches = [m for m in tf.getmembers() if m.isfile() and Path(m.name).name == suffix]
    if not matches:
        raise ValueError(f"Archive {tf.name} has no {suffix}")
    f = tf.extractfile(matches[0])
    if f is None:
        raise ValueError(f"Cannot read {suffix} from {tf.name}")
    with f:
        return f.read().decode("utf-8", errors="replace").splitlines()

def _parse_gml(path) -> nx.Graph:
    # Dataset topology files are GML content, despite some releases using .txt.
    try:
        g = nx.read_gml(path, destringizer=int)
    except Exception:
        # Try the standard GML parser with string node IDs; normalize below.
        if hasattr(path, "seek"):
            path.seek(0)
        g = nx.read_gml(path)
    mapping = {}
    for i, node in enumerate(g.nodes()):
        try: mapping[node] = int(node)
        except (TypeError, ValueError): mapping[node] = i
    g = nx.relabel_nodes(g, mapping, copy=True)
    return g


def _with_bandwidth_overrides(graph: nx.Graph, path: Path) -> nx.Graph:
    return _apply_bandwidth_overrides(graph, path.read_text(encoding="utf-8").splitlines(), path)


def _apply_bandwidth_overrides(graph, lines, origin):
    scenario_graph = graph.copy()
    for line_number, line in enumerate(lines, 1):
        try:
            source, destination, bandwidth = map(int, line.split(";"))
            if bandwidth <= 0:
                raise ValueError("bandwidth must be positive")
            if scenario_graph.number_of_edges(source, destination) != 1:
                raise ValueError(f"expected one link for {(source, destination)}")
        except ValueError as exc:
            raise ValueError(f"Invalid bandwidth override in {origin}:{line_number}: {exc}") from exc
        edge = scenario_graph[source][destination]
        attributes = next(iter(edge.values())) if scenario_graph.is_multigraph() else edge
        attributes["bandwidth"] = bandwidth
    return scenario_graph

def _read_route_file(path: Path, n: int) -> dict[tuple[int, int], list[int]]:
    return _parse_route_lines(path.read_text(encoding="utf-8", errors="replace").splitlines(), n, path)


def _parse_route_lines(lines, n, origin):
    routes={}
    for line in lines:
        line=line.strip()
        if not line:
            continue
        # Official routing lines are node sequences; tolerate common delimiters.
        for sep in (";", ",", " ", "-"):
            if sep in line:
                tokens=[x.strip() for x in line.split(sep) if x.strip()]
                break
        else: tokens=[line]
        try: route=[int(x) for x in tokens]
        except ValueError as exc: raise ValueError(f"Invalid route in {origin}: {line}") from exc
        if not route or not all(0 <= x < n for x in route):
            raise ValueError(f"Invalid node ID in {origin}: {line}")
        pair=(route[0],route[-1])
        if pair in routes: raise ValueError(f"Duplicate route {pair} in {origin}")
        routes[pair]=route
    return routes

_TIME_DIST_LENGTHS = {0: 4, 1: 3, 2: 4, 3: 4, 4: 6, 5: 8}


def _traffic_values(line: str, npaths: int) -> list[tuple[float,float]]:
    """Return per-path (equivalent_lambda, avg_packet_size) for single flows."""
    rhs=line.split("|",1)[1] if "|" in line else ""
    items=rhs.rstrip(";").split(";") if rhs else []
    if len(items)!=npaths: raise ValueError(f"Expected {npaths} matrix entries, found {len(items)}")
    out=[]
    for index, item in enumerate(items):
        if item == "-1,0,-1,0,0":
            out.append((0.0, 0.0))
            continue
        try:
            if ":" in item:
                raise ValueError("multiple flows per path are unsupported")
            vals = item.split(",")
            offset = _TIME_DIST_LENGTHS.get(float(vals[0]))
            if offset is None or float(vals[offset]) not in (0, 1, 2, 3):
                raise ValueError("unsupported time or packet-size distribution")
            lam = float(vals[1])
            size = float(vals[offset + 1])
            if not isfinite(lam) or not isfinite(size) or lam < 0 or size < 0 or (lam > 0 and size == 0):
                raise ValueError("invalid equivalent lambda or average packet size")
        except (IndexError, ValueError) as exc:
            raise ValueError(f"Invalid traffic matrix entry {index}: {exc}") from exc
        out.append((lam, size))
    return out

def _result_metrics(line: str, npaths: int) -> list[list[float]]:
    rhs=line.split("|",1)[1] if "|" in line else ""
    items=rhs.rstrip(";").split(";") if rhs else []
    if len(items)!=npaths: raise ValueError(f"Expected {npaths} matrix entries, found {len(items)}")
    out=[]
    for item in items[:npaths]:
        try: vals=[float(v) for v in item.split(",")]
        except ValueError: vals=[]
        out.append(vals)
    out.extend([[] for _ in range(npaths-len(out))])
    return out

def _graph_features(g: nx.Graph, source: int, target: int, route: list[int], lam: float, pkt: float) -> np.ndarray:
    nodes=list(range(g.number_of_nodes()))
    # Ensure all node ids are compact 0..n-1; topology docs enumerate them this way.
    degree=dict(g.degree())
    max_degree=max(degree.values(), default=1) or 1
    route_nodes=set(route)
    x=[]
    for node in nodes:
        x.append([
            float(degree.get(node,0)), float(degree.get(node,0))/max_degree,
            float(node==source), float(node==target), float(node in route_nodes),
            float(lam), float(pkt), float(len(route)),
        ])
    return np.asarray(x,dtype=np.float32)


CAPACITY_FEATURE_NAMES = (
    "incoming_degree", "outgoing_degree", "incoming_capacity",
    "outgoing_capacity", "incoming_offered_load", "outgoing_offered_load",
    "max_outgoing_load_ratio", "path_bottleneck_capacity",
    "path_max_load_ratio", "route_position",
)

def _scenario_load(g, routes, traffic_rows):
    """Aggregate configured offered traffic, never measured link usage."""
    n=g.number_of_nodes()
    capacity={}
    for u,v,attrs in g.edges(data=True):
        cap=float(attrs["bandwidth"])
        if not np.isfinite(cap) or cap<=0:
            raise ValueError(f"Invalid bandwidth on link {(u,v)}")
        for edge in ([(u,v)] if g.is_directed() else [(u,v),(v,u)]):
            if edge in capacity:
                raise ValueError(f"Ambiguous parallel link {edge} in node-only routing")
            capacity[edge]=cap
    load=dict.fromkeys(capacity,0.0)
    for src in range(n):
        for dst in range(n):
            lam,pkt=traffic_rows[src*n+dst]
            if src==dst or lam<=0 or pkt<=0: continue
            route=routes.get((src,dst))
            if not route: raise ValueError(f"Missing active route {(src,dst)}")
            for edge in zip(route,route[1:]):
                if edge not in load: raise ValueError(f"Invalid route hop {edge}")
                load[edge]+=lam
    node=np.zeros((n,7),dtype=np.float32)
    for (u,v),cap in capacity.items():
        demand=load[u,v]
        node[u,1]+=1
        node[v,0]+=1
        node[u,3]+=cap
        node[v,2]+=cap
        node[u,5]+=demand
        node[v,4]+=demand
        node[u,6]=max(node[u,6],demand/cap)
    return capacity,load,node

def _capacity_features(route, scenario):
    capacity,load,node=scenario
    hops=list(zip(route,route[1:]))
    extra=np.zeros((len(node),3),dtype=np.float32)
    extra[:,0]=min(capacity[e] for e in hops)
    extra[:,1]=max(load[e]/capacity[e] for e in hops)
    extra[:,2]=-1
    for i,v in enumerate(route):
        extra[v,2]=i/(len(route)-1)
    return np.concatenate((node,extra),axis=1)

def _sample_archives(size_dirs, split_dir, seed, archives_per_stratum):
    strata = defaultdict(list)
    for size_dir in size_dirs:
        size = int(size_dir.name)
        setting = size_dir.relative_to(split_dir).parent.as_posix()
        band = size if setting == "." else (0 if size < 100 else 1 if size < 200 else 2)
        strata[setting, band].extend(sorted(size_dir.glob("results_*.tar.gz")))
    selected = defaultdict(list)
    for key in sorted(strata):
        candidates = strata[key]
        if len(candidates) < archives_per_stratum:
            raise ValueError(f"GNNet stratum {key} has only {len(candidates)} archives.")
        ranked = sorted(candidates, key=lambda path: sha256(
            f"{seed}:{path.relative_to(split_dir).as_posix()}".encode()
        ).digest())
        for archive in ranked[:archives_per_stratum]:
            selected[archive.parent].append(archive)
    return selected


def iter_gnnet_records(root: str|Path, split: str="train", max_records: int|None=None, capacity_features: bool=False, *,
                       sample_seed: int|None=None, paths_per_scenario: int|None=None,
                       archives_per_stratum: int=1, path_manifest=None) -> Iterator[dict]:
    """Yield path-level samples from one GNNet split directory."""
    root=Path(root)
    if split not in SPLITS: raise ValueError(f"Unknown split: {split}")
    split_dir=root if root.name == SPLITS[split] else root / SPLITS[split]
    if not split_dir.is_dir(): raise FileNotFoundError(f"GNNet split directory not found: {split_dir}")
    emitted=0
    size_dirs=sorted(p for p in split_dir.rglob("*") if p.is_dir() and p.name.isdigit() and (p/"graphs").is_dir() and (p/"routings").is_dir())
    if not size_dirs: raise ValueError(f"No topology directories found in {split_dir}")
    if sample_seed is not None and (paths_per_scenario is None or paths_per_scenario < 1):
        raise ValueError("Seeded GNNet sampling requires a positive paths_per_scenario.")
    if archives_per_stratum < 1 or (sample_seed is None and archives_per_stratum != 1):
        raise ValueError("Multiple archives per stratum require seeded sampling and a positive archive count.")
    expected = None
    if path_manifest is not None:
        if split not in ("train", "validation") or sample_seed is not None:
            raise ValueError("GNNet path manifests select train or development validation independently of archive sampling.")
        expected = sum(len(indices) for scenarios in path_manifest.values() for _, indices in scenarios.values())
        if not expected or (max_records is not None and expected > max_records):
            raise ValueError("GNNet path manifest is empty or exceeds max_records.")
    selections = None if sample_seed is None else _sample_archives(size_dirs, split_dir, sample_seed, archives_per_stratum)
    if selections is not None and max_records is not None:
        quota = sum(map(len, selections.values())) * paths_per_scenario
        if quota > max_records:
            raise ValueError(f"{split} needs --max-records of at least {quota} to cover all sampled strata.")
    for size_dir in size_dirs:
        n=int(size_dir.name); graphs_dir=size_dir/"graphs"; routes_dir=size_dir/"routings"
        if not graphs_dir.is_dir() or not routes_dir.is_dir(): continue
        graph_cache={}
        archives = sorted(size_dir.glob("results_*.tar.gz")) if selections is None else selections.get(size_dir, ())
        if path_manifest is not None:
            archives = [path for path in archives if path.relative_to(split_dir).as_posix() in path_manifest]
        for archive in archives:
            try:
                if path_manifest is None:
                    with tarfile.open(archive,"r:gz") as tf:
                        names=_read_member(tf,"input_files.txt")
                        traffic=_read_member(tf,"traffic.txt")
                        statuses=_read_member(tf,"stability.txt")
                        results=None if split=="test" else _read_member(tf,"simulationResults.txt")
                else:
                    from .gnnet_audit import _archive_members
                    members = _archive_members(archive)
                    names, statuses, traffic, results = (members[key] for key in (
                        "input_files.txt", "stability.txt", "traffic.txt", "simulationResults.txt"
                    ))
            except (tarfile.TarError, OSError, ValueError) as exc:
                raise ValueError(f"Failed reading GNNet archive {archive}: {exc}") from exc
            count=len(names)
            if len(traffic)!=count or len(statuses)!=count or (results is not None and len(results)!=count):
                raise ValueError(f"Scenario count mismatch in {archive}")
            rng = None
            if path_manifest is not None:
                selected_rows = path_manifest[archive.relative_to(split_dir).as_posix()]
                if any(not 0 <= index < count for index in selected_rows):
                    raise ValueError(f"GNNet manifest scenario index outside {archive}")
                scenario_indices = sorted(selected_rows)
            elif selections is None:
                scenario_indices = range(count)
            else:
                rng = Random(f"{sample_seed}:{split}:{archive.relative_to(split_dir).as_posix()}")
                stable_indices = [i for i, status in enumerate(statuses) if status.split(";")[2:3] == ["OK"]]
                if not stable_indices:
                    raise ValueError(f"No stable scenarios in sampled archive {archive}")
                scenario_indices = (rng.choice(stable_indices),)
            for row_i in scenario_indices:
                parts=names[row_i].strip().split(";")
                if len(parts) not in (3, 4): raise ValueError(f"Invalid scenario reference in {archive}: {names[row_i]}")
                sim_id, graph_name, route_name=(p.strip() for p in parts[:3])
                if path_manifest is not None and sim_id != selected_rows[row_i][0]:
                    raise ValueError(f"GNNet manifest scenario ID changed in {archive}, row {row_i}")
                status_fields = statuses[row_i].split(";")
                if len(status_fields) < 3 or not status_fields[2].strip():
                    raise ValueError(f"Invalid stability record in {archive}, scenario {sim_id}")
                if status_fields[2].strip() != "OK":
                    continue
                graph_path=graphs_dir/graph_name; route_path=routes_dir/route_name
                if not graph_path.is_file() or not route_path.is_file(): raise FileNotFoundError(f"Missing graph or route: {graph_path}, {route_path}")
                if graph_name not in graph_cache: graph_cache[graph_name]=_parse_gml(graph_path)
                g=graph_cache[graph_name]
                if len(parts) == 4:
                    g = _with_bandwidth_overrides(g, size_dir / "links_bw" / parts[3].strip())
                nodes=sorted(g.nodes())
                if nodes != list(range(len(nodes))):
                    # Node indices in result arrays follow the official 0..n-1 convention.
                    raise ValueError(f"Noncompact node IDs in {graph_path}")
                n_actual=len(nodes); npaths=n_actual*n_actual
                routes=_read_route_file(route_path,n_actual)
                try:
                    traffic_rows=_traffic_values(traffic[row_i],npaths)
                except ValueError as exc:
                    raise ValueError(f"{archive}, scenario {sim_id}: {exc}") from exc
                scenario=_scenario_load(g,routes,traffic_rows) if capacity_features else None
                metric_rows=_result_metrics(results[row_i],npaths) if results is not None else None
                edges=[]
                for u,v in g.edges():
                    if 0<=int(u)<n_actual and 0<=int(v)<n_actual:
                        edges.append([int(u),int(v)])
                        if not g.is_directed(): edges.append([int(v),int(u)])
                edge_index=np.asarray(edges,dtype=np.int64).T.tolist() if edges else [[],[]]
                indices = range(npaths)
                if path_manifest is not None:
                    indices = selected_rows[row_i][1]
                    if len(set(indices)) != len(indices) or any(not 0 <= index < npaths for index in indices):
                        raise ValueError(f"Invalid GNNet manifest indices in {archive}, scenario {sim_id}")
                elif rng is not None:
                    indices = rng.sample(indices, len(indices))
                scenario_emitted = 0
                for idx in indices:
                    src, dst = divmod(idx, n_actual)
                    if src==dst: continue
                    lam,pkt=traffic_rows[idx]
                    if lam<=0 or pkt<=0: continue
                    route=routes.get((src,dst))
                    if not route or any(not g.has_edge(u,v) for u,v in zip(route,route[1:])):
                        raise ValueError(f"Missing or invalid active route {(src,dst)} in {route_path}")
                    delay=None
                    if metric_rows is not None:
                        m=metric_rows[idx]
                        if len(m)<4: raise ValueError(f"Invalid metrics for {(src,dst)} in {archive}")
                        if m[1]<=0 or not np.isfinite(m[3]) or m[3]<0: continue
                        delay=float(m[3])
                    x=_graph_features(g,src,dst,route,lam,pkt)
                    if scenario is not None:
                        x=np.concatenate((x,_capacity_features(route,scenario)),axis=1)
                    yield {
                        "sample_id":f"{split}:{size_dir.relative_to(split_dir).as_posix()}:{archive.stem}:{sim_id}:{src}:{dst}",
                        "topology_id":f"{size_dir.relative_to(split_dir).as_posix()}:{graph_name}",
                        "source":src,"destination":dst,"route":route,
                        "x":x.tolist(),"edge_index":edge_index,"target":delay,
                        "target_name":"mean_path_delay","target_unit":"GNNet simulator time units",
                        "data_origin":"gnnet_omnetpp_simulation","split":split,
                    }
                    emitted+=1
                    scenario_emitted += 1
                    if path_manifest is None and max_records is not None and emitted>=max_records: return
                    if rng is not None and scenario_emitted >= paths_per_scenario:
                        break
                if rng is not None and scenario_emitted < paths_per_scenario:
                    raise ValueError(f"{archive}, scenario {sim_id}: only {scenario_emitted} eligible paths")
                if path_manifest is not None and scenario_emitted != len(indices):
                    raise ValueError(f"Ineligible GNNet manifest path in {archive}, scenario {sim_id}")
    if expected is not None and emitted != expected:
        raise ValueError(f"GNNet manifest requested {expected} paths but found {emitted}")

def convert_to_jsonl(root: str|Path, split: str, output: str|Path, max_records: int|None=None, capacity_features: bool=False) -> int:
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True); count=0
    with output.open("w",encoding="utf-8") as f:
        for record in iter_gnnet_records(root,split,max_records,capacity_features):
            f.write(json.dumps(record,separators=(",",":"))+"\n"); count+=1
    return count

def main():
    p=argparse.ArgumentParser(description="Convert official GNNet .tar.gz archives into ImpactTwin path-level graph JSONL.")
    p.add_argument("--root",required=True,help="D:\\ImpactTwin\\data (folder containing gnnet-ch21-dataset-train etc.)")
    p.add_argument("--split",choices=list(SPLITS),default="train")
    p.add_argument("--out",required=True,help="Output JSONL path")
    p.add_argument("--max-records",type=int,default=None,help="Optional smoke-test cap; omit for full conversion")
    p.add_argument("--capacity-features",action="store_true",help="Add ten configuration-derived capacity and load features")
    a=p.parse_args(); count=convert_to_jsonl(a.root,a.split,a.out,a.max_records,a.capacity_features)
    print(json.dumps({"split":a.split,"records_written":count,"output":str(Path(a.out).resolve()),"note":"Targets are GNNet simulator delay units, not measured real-world network-change deltas."},indent=2))
if __name__=="__main__": main()

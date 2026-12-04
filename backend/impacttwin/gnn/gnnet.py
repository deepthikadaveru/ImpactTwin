"""Streaming parser for the official GNNet challenge dataset archives.

Each emitted JSONL record represents one active source-destination path on a
network graph. The target is mean per-packet delay from simulationResults.txt.
The archive is read in-place; result archives are not extracted to disk.
"""
from __future__ import annotations
import argparse, gzip, json, tarfile
from pathlib import Path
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

def _parse_gml(path: Path) -> nx.Graph:
    # Dataset topology files are GML content, despite some releases using .txt.
    try:
        g = nx.read_gml(path, destringizer=int)
    except Exception:
        # Try the standard GML parser with string node IDs; normalize below.
        g = nx.read_gml(path)
    mapping = {}
    for i, node in enumerate(g.nodes()):
        try: mapping[node] = int(node)
        except (TypeError, ValueError): mapping[node] = i
    g = nx.relabel_nodes(g, mapping, copy=True)
    return nx.Graph(g)

def _read_route_file(path: Path, n: int) -> list[list[int]]:
    routes=[]
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line=line.strip()
        if not line:
            routes.append([]); continue
        # Official routing lines are node sequences; tolerate common delimiters.
        for sep in (";", ",", " ", "-"):
            if sep in line:
                tokens=[x.strip() for x in line.split(sep) if x.strip()]
                break
        else: tokens=[line]
        try: route=[int(x) for x in tokens]
        except ValueError: route=[]
        routes.append(route if all(0 <= x < n for x in route) else [])
    return routes

def _traffic_values(line: str, npaths: int) -> list[tuple[float,float]]:
    """Return per-path (equivalent_lambda, avg_packet_size); -1 sentinels -> 0."""
    rhs=line.split("|",1)[1] if "|" in line else ""
    items=rhs.split(";") if rhs else []
    out=[]
    for item in items[:npaths]:
        vals=item.split(",")
        try: lam=float(vals[1])
        except (IndexError,ValueError): lam=0.0
        try: size=float(vals[5])
        except (IndexError,ValueError): size=0.0
        out.append((lam if lam>0 else 0.0, size if size>0 else 0.0))
    out.extend([(0.0,0.0)]*(npaths-len(out)))
    return out

def _result_metrics(line: str, npaths: int) -> list[list[float]]:
    rhs=line.split("|",1)[1] if "|" in line else ""
    items=rhs.split(";") if rhs else []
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

def iter_gnnet_records(root: str|Path, split: str="train", max_records: int|None=None) -> Iterator[dict]:
    """Yield path-level samples from one GNNet split directory."""
    root=Path(root)
    split_dir=root / SPLITS.get(split, split)
    if not split_dir.is_dir():
        # Allow caller to pass the split directory directly.
        split_dir=root
    if not split_dir.is_dir(): raise FileNotFoundError(f"GNNet split directory not found: {split_dir}")
    emitted=0
    for size_dir in sorted((p for p in split_dir.iterdir() if p.is_dir() and p.name.isdigit()), key=lambda p:int(p.name)):
        n=int(size_dir.name); graphs_dir=size_dir/"graphs"; routes_dir=size_dir/"routings"
        if not graphs_dir.is_dir() or not routes_dir.is_dir(): continue
        graph_cache={}
        for archive in sorted(size_dir.glob("results_*.tar.gz")):
            try:
                with tarfile.open(archive,"r:gz") as tf:
                    names=_read_member(tf,"input_files.txt")
                    traffic=_read_member(tf,"traffic.txt")
                    results=_read_member(tf,"simulationResults.txt")
            except (tarfile.TarError, OSError, ValueError) as exc:
                raise ValueError(f"Failed reading GNNet archive {archive}: {exc}") from exc
            count=min(len(names),len(traffic),len(results))
            for row_i in range(count):
                parts=names[row_i].strip().split(";")
                if len(parts)<3: continue
                sim_id, graph_name, route_name=(p.strip() for p in parts[:3])
                graph_path=graphs_dir/graph_name; route_path=routes_dir/route_name
                if not graph_path.is_file() or not route_path.is_file(): continue
                if graph_name not in graph_cache: graph_cache[graph_name]=_parse_gml(graph_path)
                g=graph_cache[graph_name]
                nodes=sorted(g.nodes())
                if nodes != list(range(len(nodes))):
                    # Node indices in result arrays follow the official 0..n-1 convention.
                    continue
                n_actual=len(nodes); npaths=n_actual*n_actual
                routes=_read_route_file(route_path,npaths)
                traffic_rows=_traffic_values(traffic[row_i],npaths)
                metric_rows=_result_metrics(results[row_i],npaths)
                edges=[]
                for u,v in g.edges():
                    if 0<=int(u)<n_actual and 0<=int(v)<n_actual:
                        edges.extend([[int(u),int(v)],[int(v),int(u)]])
                edge_index=np.asarray(edges,dtype=np.int64).T.tolist() if edges else [[],[]]
                for src in range(n_actual):
                    for dst in range(n_actual):
                        if src==dst: continue
                        idx=src*n_actual+dst
                        m=metric_rows[idx] if idx<len(metric_rows) else []
                        # Metrics: bandwidth, tx packets, drops, mean delay, mean log delay, p10,p20,p50,p80,p90,jitter.
                        if len(m)<4: continue
                        packets=m[1]
                        delay=m[3]
                        route=routes[idx] if idx<len(routes) else []
                        lam,pkt=traffic_rows[idx]
                        if packets<=0 or not np.isfinite(delay) or delay<0 or not route: continue
                        x=_graph_features(g,src,dst,route,lam,pkt)
                        yield {
                            "sample_id":f"{size_dir.name}:{archive.stem}:{sim_id}:{src}:{dst}",
                            "topology_id":f"{size_dir.name}:{graph_name}",
                            "source":src,"destination":dst,"route":route,
                            "x":x.tolist(),"edge_index":edge_index,"target":float(delay),
                            "target_name":"mean_path_delay","target_unit":"GNNet simulator time units",
                            "data_origin":"gnnet_omnetpp_simulation","split":split,
                        }
                        emitted+=1
                        if max_records is not None and emitted>=max_records: return

def convert_to_jsonl(root: str|Path, split: str, output: str|Path, max_records: int|None=None) -> int:
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True); count=0
    with output.open("w",encoding="utf-8") as f:
        for record in iter_gnnet_records(root,split,max_records):
            f.write(json.dumps(record,separators=(",",":"))+"\n"); count+=1
    return count

def main():
    p=argparse.ArgumentParser(description="Convert official GNNet .tar.gz archives into ImpactTwin path-level graph JSONL.")
    p.add_argument("--root",required=True,help="D:\\ImpactTwin\\data (folder containing gnnet-ch21-dataset-train etc.)")
    p.add_argument("--split",choices=list(SPLITS),default="train")
    p.add_argument("--out",required=True,help="Output JSONL path")
    p.add_argument("--max-records",type=int,default=None,help="Optional smoke-test cap; omit for full conversion")
    a=p.parse_args(); count=convert_to_jsonl(a.root,a.split,a.out,a.max_records)
    print(json.dumps({"split":a.split,"records_written":count,"output":str(Path(a.out).resolve()),"note":"Targets are GNNet simulator delay units, not measured real-world network-change deltas."},indent=2))
if __name__=="__main__": main()

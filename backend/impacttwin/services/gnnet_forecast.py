"""Bounded provisional inference using completed, immutable campaign snapshots."""
import ctypes
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from threading import Lock

import networkx as nx

from ..config import settings
from ..gnn.gnnet import _scenario_load
from .gnnet_examples import EXAMPLES, RESERVATION, load_example, source_root

ARCHITECTURES = ("GraphSAGE", "ChebNet", "ResGatedGCN", "GraphTransformer")
RUN = "gnnet-final-comparison/seed-20261212"
INFERENCE = Lock()
BATCH_SIZE = 24
MAX_FITTED_HOPS = 6
MAX_FITTED_LOAD = 2.267106
PROVISIONAL_DOMAIN = {"nodes": [25, 50], "maximum_hops": MAX_FITTED_HOPS,
                      "maximum_directed_offered_load_ratio": MAX_FITTED_LOAD,
                      "proposal_capacity_range": [10_000, 100_000],
                      "configuration": "curated_gnnet_explicit_routes", "paired_capacity_accuracy": "unverified",
                      "uncertainty": "unqualified"}


class InferenceUnavailable(RuntimeError):
    """A local resource limit prevented inference."""


def safe_headroom():
    if os.name != "nt":
        return True
    status = (ctypes.c_uint64 * 8)()
    status[0] = ctypes.sizeof(status)
    return bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) and status[2] >= 1536 * 2**20)


@lru_cache(maxsize=1)
def registry(root, imported=None):
    import torch
    from ..gnn.campaign_quality import build_candidate

    torch.set_num_threads(1)
    protocol = sha256(RESERVATION.read_bytes()).hexdigest()
    manifest = None
    if imported:
        manifest = json.loads((imported / "registry.json").read_text(encoding="utf-8"))
        if (manifest.get("schema") != 1 or manifest.get("protocol_sha256") != protocol
                or set(manifest.get("models", {})) != set(ARCHITECTURES)):
            raise ValueError("The imported registry does not match the pinned research protocol.")
    models = []
    for name in ARCHITECTURES:
        path = root / RUN / f"stage-0-{name}.pt"
        if manifest is not None:
            entry = manifest["models"][name]
            expected = f"stage-{entry['stage']}-{name}.pt"
            if entry["file"] != expected or not (imported / expected).resolve().is_relative_to(imported):
                raise ValueError("The imported checkpoint filename is invalid.")
            path = imported / expected
        payload = path.read_bytes()
        digest = sha256(payload).hexdigest()
        if manifest is not None and digest != entry["sha256"]:
            raise ValueError("The imported checkpoint checksum changed.")
        artifact = torch.load(BytesIO(payload), map_location="cpu", weights_only=True)
        config = artifact["config"]
        if artifact["name"] != name or config.get("comparison_plan") != protocol:
            raise ValueError("The local checkpoint does not match the pinned research protocol.")
        if manifest is not None and config.get("initialization_seed") != manifest["seed"]:
            raise ValueError("The imported checkpoint seed differs from the registry.")
        calibration = artifact["calibration"]
        model = build_candidate(name, config["hidden"], calibration)
        model.load_state_dict(artifact["model"])
        models.append((model.eval(), calibration, {"architecture": name, "checkpoint_sha256": digest,
                       "initialization_seed": config.get("initialization_seed"), "protocol_sha256": protocol,
                       "tier": entry["stage"] + 1 if manifest else 1, "epoch": entry["epoch"] if manifest else None}))
    return models


def forecast(document, proposal, *, network=False):
    if not INFERENCE.acquire(blocking=False):
        raise InferenceUnavailable("Another local GNNet review is running.")
    try:
        return _forecast(document, proposal, network)
    finally:
        INFERENCE.release()


def configured_graph(document):
    graph = nx.DiGraph()
    graph.add_nodes_from(int(node.id) for node in document.nodes)
    for link in document.links:
        a, b = int(link.source), int(link.target)
        graph.add_edge(a, b, bandwidth=link.forward.bandwidth)
        if link.reverse:
            graph.add_edge(b, a, bandwidth=link.reverse.bandwidth)
    routes = {(int(row.route[0]), int(row.route[-1])): list(map(int, row.route)) for row in document.flows}
    traffic = [(0., 0.)] * (len(graph) ** 2)
    for row in document.flows:
        a, b = int(row.route[0]), int(row.route[-1])
        traffic[a * len(graph) + b] = (row.offered_rate, row.packet_size)
    return graph, routes, traffic


def configured_models():
    imported = Path(settings.gnnet_research_model_dir).resolve() if settings.gnnet_research_model_dir else None
    return registry(Path(settings.data_dir).resolve() / "processed", imported)


def predict_configuration(document):
    """Predict an unchanged catalog baseline using configuration fields alone."""
    import torch
    from ..gnn.campaign import TARGETS, configuration_batch
    from ..gnn.campaign_quality import decode, standardized

    if not safe_headroom() or not INFERENCE.acquire(blocking=False):
        raise InferenceUnavailable("GNNet CPU inference requires 1.5 GiB available and an idle inference worker.")
    try:
        graph, routes, traffic = configured_graph(document)
        shared = _scenario_load(graph, routes, traffic)
        if not 25 <= len(graph) <= 50 or not shared[0] or any(
            shared[1][edge] / capacity > MAX_FITTED_LOAD for edge, capacity in shared[0].items()
        ):
            raise ValueError("The network size or configured link load falls outside the fitted GNNet envelope.")
        active = [flow for flow in document.flows if flow.offered_rate > 0]
        supported = [flow for flow in active if len(flow.route) - 1 <= MAX_FITTED_HOPS]
        if not supported:
            raise ValueError("No active flow has a route in the fitted GNNet envelope.")
        pairs = [(int(flow.route[0]), int(flow.route[-1]), flow.offered_rate, flow.packet_size)
                 for flow in supported]
        models = configured_models()
        outputs = [metadata | {"flows": []} for _, _, metadata in models]
        with torch.inference_mode():
            for start in range(0, len(pairs), BATCH_SIZE):
                if not safe_headroom():
                    raise InferenceUnavailable("Network inference paused on the available-memory safeguard.")
                chunk = pairs[start:start + BATCH_SIZE]
                features, edges = configuration_batch(graph, routes, shared, chunk)
                for (model, calibration, _), result in zip(models, outputs, strict=True):
                    estimates = decode(model(standardized(features, calibration), edges), calibration)
                    if not torch.isfinite(estimates).all():
                        raise RuntimeError("The checkpoint produced a nonfinite research estimate.")
                    result["flows"].extend(
                        {"source": str(src), "target": str(dst), "targets": dict(zip(TARGETS, values, strict=True))}
                        for (src, dst, _, _), values in zip(chunk, estimates.tolist(), strict=True)
                    )
        return {"status": "provisional", "uncertainty": "unqualified", "active_flows": len(active),
                "estimated_flows": len(supported), "outputs": outputs,
                "abstentions": [{"source": flow.route[0], "target": flow.route[-1], "reason": "route_exceeds_six_hops"}
                                for flow in active if len(flow.route) - 1 > MAX_FITTED_HOPS]}
    finally:
        INFERENCE.release()


def _forecast(document, proposal, network):
    if not safe_headroom():
        raise InferenceUnavailable("Provisional inference requires at least 1.5 GiB of available laptop memory.")
    curated = next((key for key, (_, _, row, scenario) in EXAMPLES.items()
                    if document.provenance.row == row and document.provenance.scenario == scenario), None)
    if curated is None or document != load_example(source_root(), curated):
        raise ValueError("Provisional inference requires an unchanged curated configuration or exact copy.")
    active = [flow for flow in document.flows if flow.offered_rate > 0]
    if network:
        candidates = active
    else:
        candidates = [flow for flow in active if (flow.route[0], flow.route[-1])
                      == (proposal.flow_source, proposal.flow_target)]
        if not candidates:
            raise ValueError("Select an active archived flow.")
    supported = [flow for flow in candidates if len(flow.route) - 1 <= MAX_FITTED_HOPS]
    if not supported or not 10_000 <= proposal.bandwidth <= 100_000:
        raise ValueError("The requested routes or proposed capacity fall outside the fitted GNNet envelope.")
    graph, routes, traffic = configured_graph(document)
    link = int(proposal.source), int(proposal.target)
    if not graph.has_edge(*link):
        raise ValueError("Select an existing directed connection.")
    proposed = graph.copy()
    proposed.edges[link]["bandwidth"] = proposal.bandwidth
    pairs = [(int(flow.route[0]), int(flow.route[-1]), flow.offered_rate, flow.packet_size) for flow in supported]

    import torch
    from ..gnn.campaign import TARGETS, configuration_batch
    from ..gnn.campaign_quality import decode, standardized

    states = []
    for state in (graph, proposed):
        shared = _scenario_load(state, routes, traffic)
        # Shared per-node summaries can change even for a flow on a different link.
        if max(shared[1][edge] / cap for edge, cap in shared[0].items()) > MAX_FITTED_LOAD:
            raise ValueError("At least one directed link exceeds the observed fitted load envelope.")
        states.append((state, shared))
    models = configured_models()
    results = [metadata | {"flows": []} for _, _, metadata in models]
    with torch.inference_mode():
        for start in range(0, len(pairs), BATCH_SIZE):
            if network and not safe_headroom():
                raise InferenceUnavailable("Network inference paused on the 1.5 GiB available-memory safeguard.")
            chunk = pairs[start:start + BATCH_SIZE]
            batches = [configuration_batch(state, routes, shared, chunk) for state, shared in states]
            for (model, calibration, _), result in zip(models, results, strict=True):
                before, after = [decode(model(standardized(x, calibration), edges), calibration) for x, edges in batches]
                if not (torch.isfinite(before).all() and torch.isfinite(after).all()):
                    raise RuntimeError("The checkpoint produced a nonfinite research estimate.")
                for (src, dst, _, _), baseline, proposal_values in zip(chunk, before.tolist(), after.tolist(), strict=True):
                    result["flows"].append({"source": str(src), "target": str(dst), "targets": {
                        target: {"baseline": a, "proposed": b, "delta": b - a, "relative_delta": (b - a) / a if a else None}
                        for target, a, b in zip(TARGETS, baseline, proposal_values, strict=True)
                    }})
    if network:
        return {"active_flows": len(active), "estimated_flows": len(supported),
                "abstentions": [{"source": flow.route[0], "target": flow.route[-1], "hops": len(flow.route) - 1}
                                for flow in candidates if len(flow.route) - 1 > MAX_FITTED_HOPS], "outputs": results}
    return [metadata | {"targets": result["flows"][0]["targets"]}
            for (_, _, metadata), result in zip(models, results, strict=True)]


def forecast_edits(document, edits):
    """Paired configuration-only estimates on a permitted catalog baseline.

    Preserve intact routes and repair disrupted routes by deterministic minimum
    hops. Keep original node indices (disabled routers become isolated).
    Intervention accuracy is unverified; never read outcome labels here.
    """
    import torch
    from ..gnn.campaign import TARGETS, configuration_batch
    from ..gnn.campaign_quality import decode, standardized

    if not safe_headroom() or not INFERENCE.acquire(blocking=False):
        raise InferenceUnavailable("GNNet inference requires 1.5 GiB available memory and an idle worker.")
    try:
        graph, routes, traffic = configured_graph(document)
        n = len(graph)
        if not 25 <= n <= 50 or set(graph) != set(range(n)):
            raise ValueError("Unsupported node indexing or network size.")
        proposed = graph.copy()
        next_traffic = list(traffic)
        def pair(key):
            raw = json.loads(key)
            if not isinstance(raw, list) or len(raw) != 2 or not all(isinstance(v, str) for v in raw):
                raise ValueError("Invalid directed pair.")
            a, b = map(int, raw)
            if str(a) != raw[0] or str(b) != raw[1] or a not in graph or b not in graph or a == b:
                raise ValueError("Invalid directed pair.")
            return a, b
        for key, capacity in edits.capacities.items():
            edge = pair(key)
            if not graph.has_edge(*edge):
                raise ValueError("Capacity edits require an existing direction.")
            proposed.edges[edge]["bandwidth"] = capacity
        for key, rate in edits.rates.items():
            a, b = pair(key)
            if (a, b) not in routes or traffic[a*n+b][1] <= 0:
                raise ValueError("Traffic edits require an archived flow with positive packet size.")
            next_traffic[a*n+b] = (rate, traffic[a*n+b][1])
        for key in edits.failed:
            edge = pair(key)
            if not graph.has_edge(*edge):
                raise ValueError("Failure edits require an existing direction.")
            proposed.remove_edges_from([edge])
        offline = set()
        for key in edits.routers:
            node = int(key)
            if node not in graph or str(node) != key:
                raise ValueError("Unknown router.")
            offline.add(node)
        proposed.remove_edges_from([(a,b) for a,b in proposed.edges if a in offline or b in offline])
        # Match browser repair: lexicographic neighbor order, BFS from each source.
        trees = {}
        next_routes = {}
        blocked = []
        for (a,b), route in routes.items():
            if next_traffic[a*n+b][0] <= 0:
                continue
            if all(v not in offline for v in route) and all(proposed.has_edge(u,v) for u,v in zip(route,route[1:])):
                next_routes[a,b] = route
                continue
            if a not in trees:
                paths = {a:[a]}
                queue = [a]
                for u in queue:
                    for v in sorted(proposed.successors(u), key=str):
                        if v not in paths:
                            paths[v] = paths[u]+[v]
                            queue.append(v)
                trees[a] = paths
            if a not in offline and b not in offline and b in trees[a]:
                next_routes[a,b] = trees[a][b]
            else:
                blocked.append({"source":str(a),"target":str(b),"offered_rate":next_traffic[a*n+b][0]})
                next_traffic[a*n+b] = (0.,next_traffic[a*n+b][1])
        states = [(graph,routes,traffic),(proposed,next_routes,next_traffic)]
        shared = [_scenario_load(g,r,t) for g,r,t in states]
        for capacity, load, _ in shared:
            if not capacity or any(load[e]/cap > MAX_FITTED_LOAD for e,cap in capacity.items()):
                raise ValueError("A configuration exceeds the fitted directed load envelope.")
        active = {(a,b) for a,b in routes if traffic[a*n+b][0] > 0}
        proposed_active = set(next_routes) | {(int(row["source"]), int(row["target"])) for row in blocked}
        supported = [(a,b) for a,b in sorted(active) if (a,b) in next_routes and next_traffic[a*n+b][0]>0
                     and len(routes[a,b])-1<=MAX_FITTED_HOPS and len(next_routes[a,b])-1<=MAX_FITTED_HOPS]
        if not supported:
            raise ValueError("No common active reachable flow is within the six-hop envelope.")
        models = configured_models()
        results = [metadata | {"flows":[]} for _,_,metadata in models]
        with torch.inference_mode():
            for start in range(0,len(supported),BATCH_SIZE):
                if not safe_headroom():
                    raise InferenceUnavailable("Inference paused on available-memory safeguard.")
                chunk = supported[start:start+BATCH_SIZE]
                batches = [configuration_batch(g,r,sh,[(a,b,*t[a*n+b]) for a,b in chunk])
                           for (g,r,t),sh in zip(states,shared,strict=True)]
                for (model,calibration,_), result in zip(models,results,strict=True):
                    before, after = [decode(model(standardized(x,calibration),edges),calibration) for x,edges in batches]
                    if not (torch.isfinite(before).all() and torch.isfinite(after).all()):
                        raise RuntimeError("Nonfinite research estimate.")
                    for (a,b),old,new in zip(chunk,before.tolist(),after.tolist(),strict=True):
                        result["flows"].append({"source":str(a),"target":str(b),"targets":{
                            target:{"baseline":x,"proposed":y,"delta":y-x}
                            for target,x,y in zip(TARGETS,old,new,strict=True)}})
        return {"status":"provisional","uncertainty":"unqualified","intervention_accuracy":"unverified",
                "routing_policy":"preserve intact routes; minimum-hop repair; lexicographic ties",
                "active_flows":len(active),"proposed_active_flows":len(proposed_active),
                "estimated_flows":len(supported),"blocked":blocked,
                "abstentions":[{"source":str(a),"target":str(b),
                                "reason":("not_active_in_both_states" if (a,b) not in active & proposed_active
                                          else "unreachable_in_proposal" if (a,b) not in next_routes
                                          else "route_exceeds_six_hops")}
                               for a,b in sorted((active | proposed_active) - set(supported))],
                "outputs":results}
    finally:
        INFERENCE.release()


def forecast_custom(baseline, proposal):
    """Exploratory transfer only: no native time conversion is assumed,
    bandwidth/rate numeric inputs in kbit/s and packet size in bytes.
    These are explicit feature mapping assumptions, not calibrated GNNet units.
    """
    import torch
    from .packet_twin import prepare
    from ..gnn.campaign import TARGETS, configuration_batch
    from ..gnn.campaign_quality import decode, standardized
    if not safe_headroom() or not INFERENCE.acquire(blocking=False):
        raise InferenceUnavailable("GNNet inference requires 1.5 GiB available and an idle worker.")
    try:
        ids=sorted({node.id for doc in (baseline,proposal) for node in doc.nodes})
        n=len(ids)
        if not 25<=n<=50 or any(not 25<=len(doc.nodes)<=50 for doc in (baseline,proposal)):
            raise ValueError("Exploratory model transfer requires 25–50 routers in each state and their union.")
        if any(node.kind!="router" for doc in (baseline,proposal) for node in doc.nodes):
            raise ValueError("Only router-only designs are supported by these checkpoints.")
        mapping={node:i for i,node in enumerate(ids)}
        states=[]
        active_sets=[]
        for doc in (baseline,proposal):
            raw,flows=prepare(doc)
            graph=nx.DiGraph()
            graph.add_nodes_from(range(n))
            for a,b,attrs in raw.edges(data=True):
                capacity=attrs["capacity"]*1000
                if not 10000<=capacity<=100000:
                    raise ValueError("Exploratory capacity mapping requires 10–100 Mb/s per direction.")
                graph.add_edge(mapping[a],mapping[b],bandwidth=capacity)
            routes={}
            traffic=[(0.,0.)]*(n*n)
            active=set()
            for flow,paths in flows:
                a,b=mapping[flow.source],mapping[flow.target]
                active.add((a,b))
                if len(paths)>1:
                    raise ValueError("The explicit-route GNN does not support custom ECMP traffic splitting.")
                if paths:
                    routes[a,b]=[mapping[v] for v in paths[0]]
                    traffic[a*n+b]=(flow.mbps*1000,flow.packet_bytes)
            shared=_scenario_load(graph,routes,traffic)
            if not shared[0] or any(shared[1][e]/c>MAX_FITTED_LOAD for e,c in shared[0].items()):
                raise ValueError("Mapped configuration exceeds the fitted link load envelope.")
            states.append((graph,routes,traffic,shared))
            active_sets.append(active)
        common=sorted(set(states[0][1])&set(states[1][1]))
        supported=[(a,b) for a,b in common if all(len(state[1][a,b])-1<=MAX_FITTED_HOPS for state in states)]
        if not supported:
            raise ValueError("No common active reachable flow within six hops.")
        models=configured_models()
        results=[metadata|{"flows":[]} for _,_,metadata in models]
        with torch.inference_mode():
            for start in range(0,len(supported),BATCH_SIZE):
                if not safe_headroom():
                    raise InferenceUnavailable("Available-memory safeguard reached.")
                chunk=supported[start:start+BATCH_SIZE]
                batches=[configuration_batch(g,r,shared,[(a,b,*t[a*n+b]) for a,b in chunk]) for g,r,t,shared in states]
                for (model,calibration,_),out in zip(models,results,strict=True):
                    old,new=[decode(model(standardized(x,calibration),edges),calibration) for x,edges in batches]
                    if not(torch.isfinite(old).all() and torch.isfinite(new).all()):
                        raise RuntimeError("Nonfinite estimate.")
                    for (a,b),before,after in zip(chunk,old.tolist(),new.tolist(),strict=True):
                        out["flows"].append({"source":ids[a],"target":ids[b],"targets":{
                            target:{"baseline":x,"proposed":y,"delta":y-x} for target,x,y in zip(TARGETS,before,after,strict=True)}})
        return {"status":"exploratory_transfer","intervention_accuracy":"unverified",
                "unit_mapping":"Mbps x 1000; packet bytes unchanged; native simulator delay units not calibrated",
                "estimated_flows":len(supported),"active_flows":len(active_sets[0]),
                "proposed_active_flows":len(active_sets[1]),"outputs":results,
                "abstentions":[{"source":ids[a],"target":ids[b],
                                "reason":("not_active_in_both_states" if (a,b) not in active_sets[0]&active_sets[1]
                                          else "unreachable_in_one_state" if (a,b) not in common
                                          else "route_exceeds_six_hops")}
                               for a,b in sorted((active_sets[0]|active_sets[1])-set(supported))]}
    finally:
        INFERENCE.release()

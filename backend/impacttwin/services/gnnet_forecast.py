"""Bounded provisional inference using completed, immutable campaign snapshots."""
import ctypes
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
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


def safe_headroom():
    if os.name != "nt":
        return True
    status = (ctypes.c_uint64 * 8)()
    status[0] = ctypes.sizeof(status)
    return bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) and status[2] >= 1536 * 2**20)


@lru_cache(maxsize=1)
def registry(root):
    import torch
    from ..gnn.campaign_quality import build_candidate

    torch.set_num_threads(1)
    protocol = sha256(RESERVATION.read_bytes()).hexdigest()
    models = []
    for name in ARCHITECTURES:
        path = root / RUN / f"stage-0-{name}.pt"
        payload = path.read_bytes()
        artifact = torch.load(BytesIO(payload), map_location="cpu", weights_only=True)
        if artifact["name"] != name or artifact["config"].get("comparison_plan") != protocol:
            raise ValueError("The local checkpoint does not match the pinned research protocol.")
        calibration = artifact["calibration"]
        model = build_candidate(name, artifact["config"]["hidden"], calibration)
        model.load_state_dict(artifact["model"])
        models.append((name, model.eval(), calibration, sha256(payload).hexdigest()))
    return models


def forecast(document, proposal):
    if not INFERENCE.acquire(blocking=False):
        raise RuntimeError("Another local GNNet review is running.")
    try:
        return _forecast(document, proposal)
    finally:
        INFERENCE.release()


def _forecast(document, proposal):
    if not safe_headroom():
        raise RuntimeError("Provisional inference is paused because laptop memory headroom is low.")
    curated = next((key for key, (_, _, row, scenario) in EXAMPLES.items()
                    if document.provenance.row == row and document.provenance.scenario == scenario), None)
    if curated is None or document != load_example(source_root(), curated):
        raise ValueError("Provisional inference requires an unchanged curated configuration or exact copy.")
    flow = next((row for row in document.flows if row.route[0] == proposal.flow_source
                 and row.route[-1] == proposal.flow_target and row.offered_rate > 0), None)
    if flow is None:
        raise ValueError("Select an active archived flow.")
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
    link = int(proposal.source), int(proposal.target)
    if not graph.has_edge(*link):
        raise ValueError("Select an existing directed connection.")
    proposed = graph.copy()
    proposed.edges[link]["bandwidth"] = proposal.bandwidth
    pairs = [(int(flow.route[0]), int(flow.route[-1]), flow.offered_rate, flow.packet_size)]
    hops = list(zip(map(int, flow.route), map(int, flow.route[1:])))
    if len(hops) > 6 or not 10_000 <= proposal.bandwidth <= 100_000:
        raise ValueError("The selected path or proposed capacity falls outside the fitted GNNet envelope.")

    import torch
    from ..gnn.campaign import TARGETS, configuration_batch
    from ..gnn.campaign_quality import decode, standardized

    batches = []
    for state in (graph, proposed):
        shared = _scenario_load(state, routes, traffic)
        # Shared per-node summaries can change even for a flow on a different link.
        if max(shared[1][edge] / cap for edge, cap in shared[0].items()) > 2.267106:
            raise ValueError("At least one directed link exceeds the observed fitted load envelope.")
        batches.append(configuration_batch(state, routes, shared, pairs))
    results = []
    with torch.inference_mode():
        for name, model, calibration, digest in registry(Path(settings.data_dir).resolve() / "processed"):
            before, after = [decode(model(standardized(x, calibration), edges), calibration)[0].tolist()
                             for x, edges in batches]
            if not torch.isfinite(torch.tensor(before + after)).all():
                raise RuntimeError("The checkpoint produced a nonfinite research estimate.")
            results.append({"architecture": name, "checkpoint_sha256": digest, "targets": {
                target: {"baseline": a, "proposed": b, "delta": b - a, "relative_delta": (b - a) / a if a else None}
                for target, a, b in zip(TARGETS, before, after, strict=True)
            }})
    return results

"""Curated, configuration-only GNNet examples for Studio."""
from collections import Counter
from functools import lru_cache
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import networkx as nx

from ..config import settings
from ..gnn.gnnet import _apply_bandwidth_overrides, _parse_gml, _parse_route_lines, _traffic_values
from ..gnn.gnnet_audit import _archive_members
from ..gnnet_document import GnnetDocument

EXAMPLES = {
    "gnnet-25-quiet": ("25-node · Explore a route", 25, 11, "11"),
    "gnnet-25-busy": ("25-node · Find a bottleneck", 25, 15, "15"),
    "gnnet-35": ("35-node · Follow shared traffic", 35, 18, "18"),
    "gnnet-50": ("50-node · Inspect a larger network", 50, 5, "5"),
}
DEMO_ARCHIVES = tuple(f"{size}/results_{size}_400-2000_0_24.tar.gz" for size in range(25, 51, 5))
DESCRIPTION = "GNNet simulator configuration with archived routes and traffic."
RESERVATION = Path(__file__).resolve().parents[3] / "docs/experiments/gnnet-campaign/final-protocol.json.gz"


@lru_cache(maxsize=1)
def reserved_archives():
    with gzip.open(RESERVATION, "rt", encoding="utf-8") as source:
        return frozenset(path for paths in json.load(source)["archives"].values() for path in paths)


def child_file(directory, name):
    path = (directory / name).resolve()
    if path.parent != directory:
        raise ValueError("GNNet configuration references a file outside its expected directory.")
    return path


@lru_cache(maxsize=len(EXAMPLES))
def load_example(root, example_id):
    _, size, row, expected_id = EXAMPLES[example_id]
    key = f"{size}/results_{size}_400-2000_0_24.tar.gz"
    return load_configuration(root, key, row, expected_id)


def approved_archive_key(key):
    return key in DEMO_ARCHIVES and key not in reserved_archives()


def demonstration_archive(root, key):
    root = root.resolve()
    if not approved_archive_key(key) or root.name != "gnnet-ch21-dataset-train":
        raise ValueError("Archive is outside the approved GNNet demonstration scope.")
    archive = (root / key).resolve()
    if archive != root / key:
        raise ValueError("GNNet demonstration archive must use its original training path.")
    return archive


def load_configuration(root, key, row, expected_id=None, *, members=None):
    archive = demonstration_archive(root, key)
    if members is None:
        members = _archive_members(archive, ("input_files.txt", "traffic.txt"))
    reference = members["input_files.txt"][row]
    workload = members["traffic.txt"][row]
    return configuration_document(
        key, row, reference, workload, lambda directory, name: child_file(archive.parent / directory, name).read_bytes(),
        expected_id=expected_id,
    )


@lru_cache(maxsize=16)
def graph_layout(graph_bytes):
    graph = _parse_gml(BytesIO(graph_bytes))
    return graph, nx.spring_layout(graph.to_undirected(), seed=41, iterations=60, scale=520)


@lru_cache(maxsize=64)
def archived_routes(route_bytes, size):
    return _parse_route_lines(route_bytes.decode("utf-8", errors="replace").splitlines(), size, "GNNet route file")


def configuration_document(key, row, reference, workload, read_asset, *, expected_id=None):
    size = int(key.split("/")[0])
    identity, graph_name, routing_name, *override = reference.split(";")
    if (expected_id is not None and identity != expected_id) or len(override) > 1:
        raise ValueError("The catalogued GNNet scenario identity changed.")
    graph_bytes = read_asset("graphs", graph_name)
    route_bytes = read_asset("routings", routing_name)
    graph, layout = graph_layout(graph_bytes)
    fingerprint = sha256()
    for value in (reference.encode(), workload.encode(), graph_bytes, route_bytes):
        fingerprint.update(len(value).to_bytes(8, "big"))
        fingerprint.update(value)
    if override:
        override_bytes = read_asset("links_bw", override[0])
        fingerprint.update(override_bytes)
        graph = _apply_bandwidth_overrides(graph, override_bytes.decode("utf-8").splitlines(), override[0])
    if not graph.is_directed() or sorted(graph) != list(range(size)):
        raise ValueError("The catalogue expects compact identities on a directed GNNet graph.")
    arcs = {}
    for source, target, attrs in graph.edges(data=True):
        if (source, target) in arcs:
            raise ValueError("Parallel directed links require explicit port-level routes.")
        attrs = dict(attrs)
        arcs[source, target] = {"bandwidth": attrs.pop("bandwidth"), "port": attrs.pop("port", None),
                                "attributes": attrs}
    links = []
    for (source, target), forward in sorted(arcs.items()):
        reverse = arcs.get((target, source))
        if reverse and source > target:
            continue
        links.append({"id": f"link-{source}-{target}", "source": str(source), "target": str(target),
                      "forward": forward, "reverse": reverse})
    rates = _traffic_values(workload, size * size)
    fields = workload.partition("|")[2].rstrip(";").split(";")
    routes = archived_routes(route_bytes, size)
    if any(rate > 0 and pair[0] != pair[1] and pair not in routes
           for index, (rate, _) in enumerate(rates) for pair in (divmod(index, size),)):
        raise ValueError("A configured GNNet demand has no explicit route.")
    flows = [{"route": list(map(str, route)), "offered_rate": rates[a * size + b][0],
              "packet_size": rates[a * size + b][1], "workload": fields[a * size + b]}
             for (a, b), route in sorted(routes.items()) if a != b]
    return GnnetDocument(
        format="impacttwin.gnnet.v1",
        provenance={"archive": key, "row": row, "scenario": identity, "graph": graph_name,
                    "routing": routing_name, "workload_intensity": float(workload.partition("|")[0]),
                    "configuration_sha256": fingerprint.hexdigest()},
        nodes=[{"id": str(node), "name": str(node), "x": float(layout[node][0]), "y": float(layout[node][1]),
                "attributes": graph.nodes[node]} for node in sorted(graph)],
        links=links, flows=flows,
    )


def source_root():
    return Path(settings.data_dir).resolve() / "gnnet-ch21-dataset-train"


def directed_capacities(document):
    capacities = {(link.source, link.target): link.forward.bandwidth for link in document.links}
    capacities.update({(link.target, link.source): link.reverse.bandwidth
                       for link in document.links if link.reverse is not None})
    return capacities


def analyze_gnnet(document):
    capacities = directed_capacities(document)
    demand, counts = Counter(), Counter()
    for flow in document.flows:
        if flow.offered_rate > 0:
            for edge in zip(flow.route, flow.route[1:]):
                demand[edge] += flow.offered_rate
                counts[edge] += 1
    graph = nx.DiGraph()
    graph.add_nodes_from(node.id for node in document.nodes)
    graph.add_edges_from(capacities)
    physical = graph.to_undirected()
    return {
        "active_flows": sum(flow.offered_rate > 0 for flow in document.flows),
        "links": [{"source": a, "destination": b, "capacity": capacity, "offered_rate": demand[a, b],
                   "offered_load_ratio": demand[a, b] / capacity, "flow_traversals": counts[a, b]}
                  for (a, b), capacity in capacities.items()],
        "strong_components": sorted(sorted(group) for group in nx.strongly_connected_components(graph)),
        "physical_bridges": sorted(sorted(edge) for edge in nx.bridges(physical)),
        "physical_articulations": sorted(nx.articulation_points(physical)),
    }

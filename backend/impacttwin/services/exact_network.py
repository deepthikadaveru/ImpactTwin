"""Read-only single-area directed shortest-path analysis."""
from collections import defaultdict
from math import isfinite

import networkx as nx


def analyze(state):
    if len(set(state.nodes)) != len(state.nodes) or any(not node.strip() for node in state.nodes):
        raise ValueError("Node identifiers must be nonempty and unique.")
    graph = nx.DiGraph()
    graph.add_nodes_from(state.nodes)
    for link in state.links:
        u, v = link.source, link.destination
        if u not in graph or v not in graph or u == v or graph.has_edge(u, v):
            raise ValueError("Links must connect declared, distinct nodes with no parallel directed links.")
        graph.add_edge(u, v, weight=link.cost, capacity=link.capacity)
    reverse = graph.reverse(copy=False)
    distances = {}
    loads = defaultdict(float)
    ambiguous = set()
    routes = {}
    for flow in state.flows:
        src, dst = flow.source, flow.destination
        if src not in graph or dst not in graph or src == dst or (src, dst) in routes:
            raise ValueError("Flows must have unique pairs of declared, distinct endpoints.")
        if dst not in distances:
            distances[dst] = nx.single_source_dijkstra_path_length(reverse, dst)
        remaining = distances[dst]
        route_edges = set()
        ecmp = False
        if src in remaining:
            pending = [src]
            expanded = set()
            while pending:
                u = pending.pop()
                if u in expanded:
                    continue
                expanded.add(u)
                next_hops = [v for v in graph.successors(u)
                             if v in remaining and remaining[u] == graph[u][v]["weight"] + remaining[v]]
                ecmp |= len(next_hops) > 1
                for v in next_hops:
                    route_edges.add((u, v))
                    pending.append(v)
            if ecmp and flow.demand > 0:
                ambiguous.update(route_edges)
            elif not ecmp:
                for edge in route_edges:
                    loads[edge] += flow.demand
        capacities = [graph[u][v]["capacity"] for u, v in route_edges]
        routes[src, dst] = {"source": src, "destination": dst, "cost": remaining.get(src),
                            "reachable": src in remaining, "ecmp": ecmp, "edges": sorted(route_edges),
                            "configured_demand": flow.demand,
                            "bottleneck_capacity": min(capacities) if capacities and not ecmp
                            and all(capacity is not None for capacity in capacities) else None}
    edges = {(u, v): {"source": u, "destination": v, "capacity": attrs["capacity"], "cost": attrs["weight"],
                      "offered_load_ratio": None if (u, v) in ambiguous or attrs["capacity"] is None
                      else loads[u, v] / attrs["capacity"]}
             for u, v, attrs in graph.edges(data=True)}
    if any(row["offered_load_ratio"] is not None and not isfinite(row["offered_load_ratio"]) for row in edges.values()):
        raise ValueError("Configured load exceeds the supported numeric range.")
    return routes, edges, sorted(sorted(component) for component in nx.strongly_connected_components(graph))


def compare_networks(baseline, proposed):
    before, before_edges, before_components = analyze(baseline)
    after, after_edges, after_components = analyze(proposed)
    return {
        "provenance": "deterministic configured single-area positive-cost directed shortest paths",
        "baseline": {"flows": list(before.values()), "links": list(before_edges.values()),
                     "strong_components": before_components},
        "proposed": {"flows": list(after.values()), "links": list(after_edges.values()),
                     "strong_components": after_components},
        "affected_flow_pairs": [pair for pair in sorted(before.keys() | after.keys())
                                if before.get(pair) != after.get(pair)],
        "affected_links": [edge for edge in sorted(before_edges.keys() | after_edges.keys())
                           if before_edges.get(edge) != after_edges.get(edge)],
    }

"""Read-only changes against the checked-in FRR startup baseline."""

from hashlib import sha256
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from ..schemas import NetworkState
from .exact_network import compare_networks
from .prediction_support import lab_prediction_support
from .topology import PATH, load_topology


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baseline_id: str
    kind: Literal["cost", "failure", "bandwidth"]
    link_id: str
    source: str
    cost: int | None = Field(default=None, strict=True, ge=1, le=65535)
    cap_mbps: FiniteFloat | None = Field(default=None, gt=0, le=100_000)
    offered_mbps: FiniteFloat | None = Field(default=None, gt=0, le=100_000)


def baseline():
    topology = load_topology()["topology"]
    configs = {}
    nodes = list(topology["nodes"])
    for node in nodes:
        if not re.fullmatch(r"r[1-5]", node):
            raise ValueError("The planner supports the checked-in five-router FRR lab.")
        config = (PATH.parent / "frr" / "configs" / f"{node}.conf").read_text(encoding="utf-8")
        configs[node] = dict(re.findall(r"^interface (eth\d+)\n((?: [^\n]+\n)+)", config, re.M))
    links = []
    for link in topology["links"]:
        (a, ap), (b, bp) = (endpoint.split(":") for endpoint in link["endpoints"])
        for src, port, dst in ((a, ap, b), (b, bp, a)):
            block = configs[src].get(port, "")
            costs = re.findall(r"^ ip ospf cost (\d+)$", block, re.M)
            if len(costs) != 1 or " ip ospf area 0.0.0.0\n" not in block or " shutdown\n" in block:
                raise ValueError(f"Unsupported startup configuration on {src}:{port}.")
            links.append({"source": src, "destination": dst, "cost": int(costs[0]), "capacity": None,
                          "port": port, "link_id": link["vars"]["link_id"]})
    digest = sha256(json.dumps([nodes, links], sort_keys=True).encode()).hexdigest()
    return {"baseline_id": digest, "source": "Saved FRR startup configuration", "nodes": nodes, "links": links}


def network_state(nodes, links, directed=None, demand=0):
    flows = [{"source": src, "destination": dst, "demand": demand if (src, dst) == directed else 0}
             for src in nodes for dst in nodes if src != dst]
    return NetworkState(nodes=nodes, links=[{key: link[key] for key in ("source", "destination", "cost", "capacity")}
                                            for link in links], flows=flows)


def review(draft):
    current = baseline()
    if draft.baseline_id != current["baseline_id"]:
        raise ValueError("Saved configuration changed. Refresh the network before comparing.")
    selected = next((link for link in current["links"] if link["link_id"] == draft.link_id
                     and link["source"] == draft.source), None)
    if selected is None:
        raise ValueError("Choose a configured link and its outgoing router.")
    if draft.kind == "cost" and draft.cost is None:
        raise ValueError("Enter a positive whole-number OSPF cost.")
    if draft.kind == "bandwidth" and (draft.cap_mbps is None or draft.offered_mbps is None):
        raise ValueError("Enter both a directional bandwidth cap and offered traffic.")
    pair = selected["source"], selected["destination"]
    demand = (draft.offered_mbps or 0) * 1_000_000 if draft.kind == "bandwidth" else 0
    nodes, links = current["nodes"], current["links"]
    original = network_state(nodes, links, pair, demand)

    def simulate(kind, value=None):
        proposed = []
        for link in links:
            if kind == "failure" and link["link_id"] == draft.link_id:
                continue
            if link is selected:
                if kind == "cost":
                    link = link | {"cost": value}
                elif kind == "bandwidth":
                    link = link | {"capacity": value * 1_000_000}
            proposed.append(link)
        data = compare_networks(original, network_state(nodes, proposed, pair, demand))
        for phase in ("baseline", "proposed"):
            for row in data[phase]["flows"]:
                row["next_hops"] = sorted(dst for src, dst in row["edges"] if src == row["source"])
        return data

    comparison = simulate(draft.kind, draft.cost if draft.kind == "cost" else draft.cap_mbps)
    before = {(row["source"], row["destination"]): row for row in comparison["baseline"]["flows"]}
    after = {(row["source"], row["destination"]): row for row in comparison["proposed"]["flows"]}
    lost = [pair for pair in before if before[pair]["reachable"] and not after[pair]["reachable"]]
    fewer = [pair for pair in before if 0 < len(after[pair]["next_hops"]) < len(before[pair]["next_hops"])]
    changed = [pair for pair in before if (before[pair]["edges"], before[pair]["cost"]) !=
               (after[pair]["edges"], after[pair]["cost"])]
    link = next((row for row in comparison["proposed"]["links"] if (row["source"], row["destination"]) == pair), None)
    ratio = link["offered_load_ratio"] if link and draft.kind == "bandwidth" else None
    alternatives = [{"label": "Keep current settings", "kind": draft.kind,
                     "value": selected["cost"] if draft.kind == "cost" else None,
                     "comparison": simulate("unchanged")}]
    if draft.kind == "failure":
        value = min(65535, selected["cost"] + 40)
        if value != selected["cost"]:
            alternatives.append({"label": f"Keep the link up and raise outgoing cost to {value}",
                                 "kind": "cost", "value": value, "comparison": simulate("cost", value)})
    if draft.kind == "cost":
        midpoint = (selected["cost"] + draft.cost) // 2
        if midpoint not in (selected["cost"], draft.cost):
            alternatives.append({"label": f"Try outgoing cost {midpoint}", "kind": "cost", "value": midpoint,
                                 "comparison": simulate("cost", midpoint)})
    if draft.kind == "bandwidth" and ratio is not None and ratio > 1:
        alternatives.append({"label": f"Set cap to the declared offer ({draft.offered_mbps:g} Mb/s)",
                             "kind": "bandwidth", "value": draft.offered_mbps,
                             "comparison": simulate("bandwidth", draft.offered_mbps)})
    return {"comparison": comparison, "route_pairs_changed": changed, "unreachable_pairs": lost,
            "fewer_next_hops": fewer, "selected_link_load_ratio": ratio, "alternatives": alternatives,
            "prediction": lab_prediction_support(len(nodes))}

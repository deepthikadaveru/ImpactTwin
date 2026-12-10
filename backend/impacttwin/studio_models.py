"""Portable Network Studio state. This schema represents analysis inputs."""

from ipaddress import IPv4Interface
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Port = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,14}$")]
Cost = Annotated[int, Field(strict=True, ge=1, le=65_535)]
Capacity = Annotated[FiniteFloat, Field(gt=0, le=100_000_000)]
Template = Literal["blank", "star", "ring", "mesh", "tree", "line", "hierarchical"]
MAX_NODES, MAX_LINKS = 120, 400


class StudioModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Device(StudioModel):
    id: Id
    name: Name
    kind: Literal["router", "endpoint"] = "router"
    x: FiniteFloat = Field(ge=-100_000, le=100_000)
    y: FiniteFloat = Field(ge=-100_000, le=100_000)


class Connection(StudioModel):
    id: Id
    source: Id
    target: Id
    source_port: Port
    target_port: Port
    cost: Cost = 10
    reverse_cost: Cost | None = 10
    capacity_mbps: Capacity | None = None
    reverse_capacity_mbps: Capacity | None = None
    source_ip: IPv4Interface | None = None
    target_ip: IPv4Interface | None = None


class Demand(StudioModel):
    source: Id
    target: Id
    mbps: Annotated[FiniteFloat, Field(ge=0, le=100_000_000)]
    packet_bytes: Annotated[int, Field(strict=True, ge=1, le=9000)] = 1200
    protocol: Literal["UDP", "TCP", "ICMP"] = "UDP"


class TopologyDocument(StudioModel):
    format: Literal["impacttwin.network.v1"] = "impacttwin.network.v1"
    nodes: list[Device] = Field(default_factory=list, max_length=MAX_NODES)
    links: list[Connection] = Field(default_factory=list, max_length=MAX_LINKS)
    demands: list[Demand] = Field(default_factory=list, max_length=400)

    @model_validator(mode="after")
    def validate_topology(self):
        nodes = {node.id: node for node in self.nodes}
        if len(nodes) != len(self.nodes) or len({n.name.casefold() for n in self.nodes}) != len(nodes):
            raise ValueError("Device identifiers and names must be unique.")
        if len({link.id for link in self.links}) != len(self.links):
            raise ValueError("Connection identifiers must be unique.")
        pairs, ports, addresses, attached_endpoints = set(), set(), set(), set()
        networks = []
        for link in self.links:
            pair = frozenset((link.source, link.target))
            if len(pair) != 2 or not pair <= nodes.keys() or pair in pairs:
                raise ValueError(f"Connection {link.id} requires two distinct devices; parallel links are unsupported.")
            pairs.add(pair)
            for node, port in ((link.source, link.source_port), (link.target, link.target_port)):
                if (node, port) in ports:
                    raise ValueError(f"Interface {node}:{port} is already connected.")
                ports.add((node, port))
                if nodes[node].kind == "endpoint":
                    if node in attached_endpoints:
                        raise ValueError(f"Traffic endpoint {nodes[node].name} must be single-homed.")
                    attached_endpoints.add(node)
            if link.reverse_cost is None and link.reverse_capacity_mbps is not None:
                raise ValueError(f"Connection {link.id} has reverse capacity with no reverse direction.")
            a, b = link.source_ip, link.target_ip
            if a is None and b is None:
                continue
            if a is None or b is None or a.network != b.network or a.ip == b.ip or a.network.prefixlen == 32:
                raise ValueError(f"Connection {link.id} needs two distinct IPv4 hosts in the same subnet.")
            if a.network.prefixlen < 31 and {a.ip, b.ip} & {a.network.network_address, a.network.broadcast_address}:
                raise ValueError(f"Connection {link.id} uses a network or broadcast address.")
            if {a.ip, b.ip} & addresses or any(a.network.overlaps(other) for other in networks):
                raise ValueError(f"Connection {link.id} overlaps another link subnet.")
            addresses.update((a.ip, b.ip))
            networks.append(a.network)
        demands = set()
        for demand in self.demands:
            pair = (demand.source, demand.target)
            if not set(pair) <= nodes.keys() or demand.source == demand.target or pair in demands:
                raise ValueError("Demands require unique directed pairs of distinct, declared devices.")
            demands.add(pair)
        return self


class ProjectCreate(StudioModel):
    name: Name
    description: str = Field(default="", max_length=1000)
    template: Template = "blank"
    size: int = Field(default=5, ge=2, le=MAX_NODES)
    document: TopologyDocument | None = None


class ProjectSave(StudioModel):
    revision: int = Field(ge=1)
    name: Name
    description: str = Field(default="", max_length=1000)
    document: TopologyDocument


class StudioReview(StudioModel):
    baseline_revision: int = Field(ge=1)
    proposed: TopologyDocument
    source: Id
    target: Id

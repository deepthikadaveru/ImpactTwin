"""Canonical configuration for explicit-route simulator scenarios."""
from typing import Annotated, Literal

from pydantic import Field, FiniteFloat, JsonValue, model_validator

from .studio_models_base import Device, Id, StudioModel


class GnnetSource(StudioModel):
    dataset: Literal["GNNet 2021"] = "GNNet 2021"
    partition: Literal["train"] = "train"
    archive: str = Field(max_length=120)
    scenario: str = Field(max_length=60)
    row: int = Field(ge=0, lt=25)
    graph: str = Field(max_length=100)
    routing: str = Field(max_length=100)
    workload_intensity: FiniteFloat
    configuration_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class GnnetDevice(Device):
    attributes: dict[str, JsonValue]


class GnnetArc(StudioModel):
    bandwidth: FiniteFloat = Field(ge=0.000001, le=100_000_000)
    port: int | str | None = None
    attributes: dict[str, JsonValue]


class GnnetLink(StudioModel):
    id: Id
    source: Id
    target: Id
    forward: GnnetArc
    reverse: GnnetArc | None = None


class GnnetFlow(StudioModel):
    route: list[Id] = Field(min_length=2, max_length=120)
    offered_rate: FiniteFloat = Field(ge=0, le=100_000_000)
    packet_size: FiniteFloat = Field(ge=0)
    workload: str = Field(max_length=240)


class GnnetDocument(StudioModel):
    format: Literal["impacttwin.gnnet.v1"]
    routing: Literal["explicit"] = "explicit"
    provenance: GnnetSource
    nodes: list[GnnetDevice] = Field(min_length=2, max_length=50)
    links: list[GnnetLink] = Field(max_length=400)
    flows: list[GnnetFlow] = Field(max_length=2450)

    @model_validator(mode="after")
    def validate_paths(self):
        nodes = {n.id for n in self.nodes}
        if len(nodes) != len(self.nodes) or len({l.id for l in self.links}) != len(self.links):
            raise ValueError("GNNet device and connection identities must be unique.")
        arcs, pairs = set(), set()
        for link in self.links:
            pair = frozenset((link.source, link.target))
            if len(pair) != 2 or not pair <= nodes or pair in pairs:
                raise ValueError("GNNet links must connect distinct devices without parallel connections.")
            pairs.add(pair)
            arcs.add((link.source, link.target))
            if link.reverse is not None:
                arcs.add((link.target, link.source))
        endpoints = set()
        for flow in self.flows:
            route = flow.route
            pair = route[0], route[-1]
            if pair[0] == pair[1] or pair in endpoints or not set(zip(route, route[1:])) <= arcs:
                raise ValueError("An explicit flow needs unique endpoints and valid directed route arcs.")
            if flow.offered_rate and not flow.packet_size:
                raise ValueError("An active GNNet flow needs a positive packet size.")
            endpoints.add(pair)
        return self


class GnnetProposal(StudioModel):
    revision: int = Field(ge=1)
    source: Id
    target: Id
    bandwidth: Annotated[FiniteFloat, Field(ge=0.000001, le=100_000_000)]


class GnnetForecast(GnnetProposal):
    flow_source: Id
    flow_target: Id


class GnnetAlternative(GnnetProposal):
    name: str = Field(min_length=1, max_length=60, pattern=r"^\S(?:.*\S)?$")

"""Versioned graph workspaces using the same deterministic routing engine as the lab planner."""

from datetime import datetime, timezone
from hashlib import sha256
from ipaddress import IPv4Network
import json
from math import cos, pi, sin
import re
from uuid import uuid4
from xml.etree import ElementTree

from fastapi import APIRouter, Depends, HTTPException, Response
import networkx as nx
from pydantic import Field, ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import GnnetCapacityAlternative, NetworkProject, NetworkRevision
from ..schemas import NetworkState
from ..gnnet_document import GnnetAlternative, GnnetDocument, GnnetForecast, GnnetProposal
from ..studio_models import (
    MAX_LINKS, MAX_NODES, Connection, Device, Name, ProjectCreate, ProjectSave,
    StudioModel, StudioReview, TopologyDocument, document_adapter,
)
from .exact_network import compare_networks
from .gnnet_examples import DESCRIPTION, EXAMPLES, analyze_gnnet, directed_capacities, load_example, source_root
from .gnnet_forecast import PROVISIONAL_DOMAIN, InferenceUnavailable, forecast
from .planner import baseline as lab_baseline
from .studio_lab import bundle_zip, plan_bundle
from .topology import PATH

router = APIRouter(prefix="/api/studio/projects", tags=["Network Studio"])
EXAMPLE = "verified-frr"
EXAMPLE_NAME = "Five-router FRR lab"
EXAMPLE_DESCRIPTION = "Verified laboratory example with recorded OSPF and traffic interventions."


def position(index, count):
    radius = max(170, count * 14)
    angle = 2 * pi * index / count - pi / 2
    return {"x": round(radius * cos(angle)), "y": round(radius * sin(angle))}


def connection(index, a, b, cost=10, reverse=10):
    return Connection(id=f"link-{index}", source=a, target=b, source_port=f"eth{index}",
                      target_port=f"eth{index}", cost=cost, reverse_cost=reverse)


def template(name, size):
    if name == "blank":
        return TopologyDocument()
    if name == "mesh" and size * (size - 1) // 2 > MAX_LINKS:
        raise ValueError("This mesh exceeds the 400-connection Studio limit. Use 28 devices or fewer.")
    nodes = [Device(id=f"r{i+1}", name=f"Router {i+1}", **position(i, size)) for i in range(size)]
    if name == "star":
        nodes[0] = nodes[0].model_copy(update={"x": 0, "y": 0})
        pairs = [(0, i) for i in range(1, size)]
    elif name in ("tree", "hierarchical"):
        pairs = [((i-1)//(2 if name == "tree" else 3), i) for i in range(1, size)]
    elif name == "mesh":
        pairs = [(i, j) for i in range(size) for j in range(i+1, size)]
    else:
        pairs = [(i, i+1) for i in range(size-1)]
        if name == "ring" and size > 2:
            pairs.append((size-1, 0))
    return TopologyDocument(nodes=nodes, links=[connection(i, nodes[a].id, nodes[b].id)
                                              for i, (a, b) in enumerate(pairs, 1)])


def lab_document():
    saved = lab_baseline()
    positions = [(0, 90), (190, 0), (190, 180), (380, 90), (560, 90)]
    nodes = [Device(id=node, name=node.upper(), x=x, y=y)
             for node, (x, y) in zip(saved["nodes"], positions, strict=True)]
    by_pair = {(link["source"], link["destination"]): link for link in saved["links"]}

    def address(node, port):
        text = (PATH.parent / "frr" / "configs" / f"{node}.conf").read_text(encoding="utf-8")
        match = re.search(rf"^interface {re.escape(port)}\n(?: [^\n]+\n)*? ip address (\S+)", text, re.M)
        return match[1] if match else None

    links = []
    for (a, b), edge in by_pair.items():
        if a < b:
            reverse = by_pair[b, a]
            links.append(Connection(id=edge["link_id"], source=a, target=b, source_port=edge["port"],
                                    target_port=reverse["port"], cost=edge["cost"], reverse_cost=reverse["cost"],
                                    source_ip=address(a, edge["port"]), target_ip=address(b, reverse["port"])))
    return TopologyDocument(nodes=nodes, links=links)


def metadata(project):
    return {"id": project.id, "name": project.name, "description": project.description,
            "revision": project.revision, "archived": project.archived_at is not None, "example": False}


def example():
    return {"id": EXAMPLE, "name": EXAMPLE_NAME, "description": EXAMPLE_DESCRIPTION,
            "revision": 1, "archived": False, "example": True}


def gnnet_example(project_id):
    return {"id": project_id, "name": EXAMPLES[project_id][0], "description": DESCRIPTION,
            "revision": 1, "archived": False, "example": True}


def get_project(db, project_id):
    project = db.get(NetworkProject, project_id)
    if project is None:
        raise HTTPException(404, "Network project not found.")
    return project


def snapshot(db, project_id, version=None):
    if project_id in EXAMPLES:
        if version not in (None, 1):
            raise HTTPException(404, "The example has one configuration.")
        try:
            document = load_example(source_root(), project_id)
        except (OSError, ValueError, IndexError, nx.NetworkXException) as exc:
            raise HTTPException(503, "The local GNNet example configuration is unavailable.") from exc
        return gnnet_example(project_id) | {"loaded_revision": 1, "document": document}
    if project_id == EXAMPLE:
        if version not in (None, 1):
            raise HTTPException(404, "The example has one saved configuration.")
        return example() | {"loaded_revision": 1, "document": lab_document()}
    project = get_project(db, project_id)
    version = project.revision if version is None else version
    row = db.get(NetworkRevision, (project_id, version))
    if row is None:
        raise HTTPException(404, "Saved version not found.")
    return metadata(project) | {"loaded_revision": version, "document": document_adapter.validate_json(row.document_json)}


def insert(db, name, description, document):
    project = NetworkProject(id=str(uuid4()), name=name, description=description, revision=1)
    db.add(project)
    db.flush()
    db.add(NetworkRevision(project_id=project.id, revision=1, document_json=document.model_dump_json()))
    db.commit()
    return metadata(project) | {"loaded_revision": 1, "document": document}


@router.get("")
def projects(db: Session = Depends(get_db)):
    rows = db.scalars(select(NetworkProject).order_by(NetworkProject.created_at.desc())).all()
    return [example(), *(metadata(row) for row in rows)]


@router.get("/examples")
def examples():
    rows = []
    for project_id in EXAMPLES:
        row = gnnet_example(project_id)
        try:
            doc = load_example(source_root(), project_id)
        except (OSError, ValueError, IndexError, nx.NetworkXException):
            rows.append(row | {"available": False})
            continue
        analysis = analyze_gnnet(doc)
        rows.append(row | {"available": True, "nodes": len(doc.nodes), "connections": len(doc.links),
                           "active_flows": analysis["active_flows"], "workload": doc.provenance.workload_intensity,
                           "peak_load": max(arc["offered_load_ratio"] for arc in analysis["links"]),
                           "provenance": doc.provenance, "preview": {
                               "nodes": [{"id": n.id, "x": n.x, "y": n.y} for n in doc.nodes],
                               "links": [[link.source, link.target] for link in doc.links],
                           }})
    return rows


@router.post("", status_code=201)
def create(payload: ProjectCreate, db: Session = Depends(get_db)):
    try:
        document = payload.document if payload.document is not None else template(payload.template, payload.size)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return insert(db, payload.name, payload.description, document)


class GraphMLImport(StudioModel):
    name: Name
    xml: str = Field(min_length=1, max_length=500_000)


@router.post("/import-graphml", status_code=201)
def import_graphml(payload: GraphMLImport, db: Session = Depends(get_db)):
    try:
        if re.search(r"<!\s*(DOCTYPE|ENTITY)", payload.xml, re.I):
            raise ValueError("GraphML DTDs and entities are unsupported.")
        xml = ElementTree.fromstring(payload.xml)
        tags = [node.tag.rsplit("}", 1)[-1] for node in xml.iter()]
        if tags.count("graph") != 1 or {"port", "hyperedge", "locator"}.intersection(tags):
            raise ValueError("Import one flat point-to-point GraphML graph.")
        graph = nx.parse_graphml(payload.xml)
        if graph.is_multigraph() or len(graph) > MAX_NODES or graph.number_of_edges() > 2 * MAX_LINKS:
            raise ValueError("GraphML has parallel links or exceeds Studio limits.")
        ids = {old: f"r{i+1}" for i, old in enumerate(graph)}
        nodes = [Device(id=ids[old], name=str(props.get("label") or old), **position(i, len(graph)))
                 for i, (old, props) in enumerate(graph.nodes(data=True))]
        pairs, links = set(), []
        for a, b, props in graph.edges(data=True):
            key = frozenset((a, b))
            if key in pairs:
                continue
            pairs.add(key)
            reverse = graph.get_edge_data(b, a) if graph.is_directed() else props
            links.append(connection(len(links)+1, ids[a], ids[b], props.get("cost", 10),
                                    reverse.get("cost", 10) if reverse is not None else None))
        document = TopologyDocument(nodes=nodes, links=links)
    except (ValueError, TypeError, KeyError, ElementTree.ParseError, nx.NetworkXException) as exc:
        raise HTTPException(422, f"Cannot import GraphML: {exc}") from exc
    return insert(db, payload.name, "Imported GraphML topology. Interfaces and positions were assigned for analysis.", document)


@router.get("/{project_id}")
def load(project_id: str, revision: int | None = None, db: Session = Depends(get_db)):
    return snapshot(db, project_id, revision)


@router.get("/{project_id}/versions")
def versions(project_id: str, db: Session = Depends(get_db)):
    if project_id == EXAMPLE or project_id in EXAMPLES:
        return [{"revision": 1, "saved_at": None}]
    get_project(db, project_id)
    rows = db.scalars(select(NetworkRevision).where(NetworkRevision.project_id == project_id)
                     .order_by(NetworkRevision.revision.desc())).all()
    return [{"revision": row.revision, "saved_at": row.saved_at} for row in rows]


@router.put("/{project_id}")
def save(project_id: str, payload: ProjectSave, db: Session = Depends(get_db)):
    if project_id == EXAMPLE or project_id in EXAMPLES:
        raise HTTPException(409, "Duplicate the example before saving changes.")
    original = snapshot(db, project_id)["document"]
    if original.format != payload.document.format:
        raise HTTPException(422, "A revision must preserve the project's routing format.")
    updated = db.execute(update(NetworkProject).where(NetworkProject.id == project_id,
                         NetworkProject.archived_at.is_(None), NetworkProject.revision == payload.revision)
                         .values(name=payload.name, description=payload.description, revision=payload.revision+1))
    if updated.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "The saved revision changed or this project is archived. Reload before saving.")
    db.add(NetworkRevision(project_id=project_id, revision=payload.revision+1, document_json=payload.document.model_dump_json()))
    db.commit()
    return snapshot(db, project_id)


@router.post("/{project_id}/duplicate", status_code=201)
def duplicate(project_id: str, revision: int | None = None, db: Session = Depends(get_db)):
    original = snapshot(db, project_id, revision)
    return insert(db, original["name"][:115] + " copy", original["description"], original["document"])


class ArchiveRequest(StudioModel):
    name: Name
    revision: int = Field(ge=1)


@router.post("/{project_id}/archive", status_code=204)
def archive(project_id: str, payload: ArchiveRequest, db: Session = Depends(get_db)):
    if project_id == EXAMPLE or project_id in EXAMPLES:
        raise HTTPException(409, "Built-in examples are read-only.")
    project = get_project(db, project_id)
    updated = db.execute(update(NetworkProject).where(NetworkProject.id == project.id,
                         NetworkProject.archived_at.is_(None), NetworkProject.revision == payload.revision,
                         NetworkProject.name == payload.name).values(archived_at=datetime.now(timezone.utc)))
    if updated.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Project name or revision changed. Reload before archiving.")
    db.commit()
    return Response(status_code=204)


@router.post("/{project_id}/restore", status_code=204)
def restore(project_id: str, db: Session = Depends(get_db)):
    project = get_project(db, project_id)
    project.archived_at = None
    db.commit()
    return Response(status_code=204)


@router.get("/{project_id}/lab-plan")
def lab_plan(project_id: str, revision: int, download: bool = False, db: Session = Depends(get_db)):
    saved = snapshot(db, project_id, revision)
    if isinstance(saved["document"], GnnetDocument):
        raise HTTPException(422, "GNNet explicit-route designs require separately verified FRR translation.")
    if saved["example"] or saved["archived"]:
        raise HTTPException(409, "Open an active custom project to prepare a lab bundle.")
    plan, files = plan_bundle(project_id, revision, saved["document"])
    if not download:
        return plan
    if not files:
        raise HTTPException(422, " ".join(plan["blockers"]))
    return Response(bundle_zip(files), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{plan["lab_name"]}.zip"'})


def routing_state(document, inspected_pairs):
    ids = {node.id for node in document.nodes}
    arcs = []
    for link in document.links:
        for source, target, cost, capacity in ((link.source, link.target, link.cost, link.capacity_mbps),
                                                (link.target, link.source, link.reverse_cost, link.reverse_capacity_mbps)):
            if cost is not None:
                arcs.append({"source": source, "destination": target, "cost": cost,
                             "capacity": capacity * 1e6 if capacity is not None else None})
    flows = {(d.source, d.target): d.mbps * 1e6 for d in document.demands}
    for pair in inspected_pairs:
        if pair[0] in ids and pair[1] in ids:
            flows.setdefault(pair, 0)
    if not ids:
        # The public NetworkState schema requires one node. An empty workspace
        # has no graph elements to validate and is supported by the solver.
        return NetworkState.model_construct(nodes=[], links=[], flows=[])
    return NetworkState(nodes=sorted(ids), links=arcs, flows=[
        {"source": a, "destination": b, "demand": value} for (a, b), value in flows.items()])


@router.post("/{project_id}/review")
def review(project_id: str, payload: StudioReview, db: Session = Depends(get_db)):
    original = snapshot(db, project_id, payload.baseline_revision)["document"]
    if isinstance(original, GnnetDocument):
        raise HTTPException(422, "Use explicit-route analysis for GNNet designs.")
    pair = (payload.source, payload.target)
    ids = {node.id for doc in (original, payload.proposed) for node in doc.nodes}
    if payload.source == payload.target or not set(pair) <= ids:
        raise HTTPException(422, "Choose two distinct devices from the saved or proposed graph.")
    inspected = sorted({pair} | {(d.source, d.target) for doc in (original, payload.proposed) for d in doc.demands})
    result = compare_networks(routing_state(original, inspected), routing_state(payload.proposed, inspected))
    nodes = len(payload.proposed.nodes)
    support = {"status": "abstained", "reasons": ["This design has no validated performance model or linked lab measurement."],
               "lab_prediction": None, "lab_interval": None}
    if not 25 <= nodes <= 50:
        support["reasons"].append(f"This design has {nodes} devices. The GNNet training domain contains 25–50 nodes.")
    return result | {"project_id": project_id, "baseline_revision": payload.baseline_revision, "prediction": support}


def gnnet_snapshot(db, project_id, revision):
    document = snapshot(db, project_id, revision)["document"]
    if not isinstance(document, GnnetDocument):
        raise HTTPException(422, "This operation requires an explicit-route GNNet project.")
    return document


@router.get("/{project_id}/gnnet-analysis")
def gnnet_analysis(project_id: str, revision: int, db: Session = Depends(get_db)):
    return analyze_gnnet(gnnet_snapshot(db, project_id, revision))


@router.post("/{project_id}/gnnet-capacity-review")
def gnnet_capacity_review(project_id: str, payload: GnnetProposal, db: Session = Depends(get_db)):
    return calculate_gnnet_capacity(gnnet_snapshot(db, project_id, payload.revision), project_id, payload)


def calculate_gnnet_capacity(document, project_id, payload):
    pair = (payload.source, payload.target)
    before = next((row for row in analyze_gnnet(document)["links"]
                   if pair == (row["source"], row["destination"])), None)
    if before is None:
        raise HTTPException(422, "Select an existing directed connection.")
    capacities = directed_capacities(document)
    affected = []
    for flow in document.flows:
        hops = list(zip(flow.route, flow.route[1:]))
        if flow.offered_rate > 0 and pair in hops:
            affected.append({"source": flow.route[0], "target": flow.route[-1],
                             "before_bottleneck": min(capacities[hop] for hop in hops),
                             "proposed_bottleneck": min(payload.bandwidth if hop == pair else capacities[hop] for hop in hops)})
    return {"project_id": project_id, "revision": payload.revision, "baseline": before,
            "proposed": before | {"capacity": payload.bandwidth,
                                  "offered_load_ratio": before["offered_rate"] / payload.bandwidth},
            "affected_flows": affected, "routing": "explicit_routes_preserved"}


def alternative_record(row):
    return {"name": row.name, "baseline_sha256": row.baseline_sha256, "review": json.loads(row.review_json)}


@router.get("/{project_id}/gnnet-alternatives")
def gnnet_alternatives(project_id: str, revision: int, db: Session = Depends(get_db)):
    document = gnnet_snapshot(db, project_id, revision)
    fingerprint = sha256(document.model_dump_json().encode()).hexdigest()
    rows = db.scalars(select(GnnetCapacityAlternative).filter_by(
        project_id=project_id, revision=revision, baseline_sha256=fingerprint).order_by(GnnetCapacityAlternative.name))
    return [alternative_record(row) for row in rows]


@router.post("/{project_id}/gnnet-alternatives", status_code=201)
def save_gnnet_alternative(project_id: str, payload: GnnetAlternative, db: Session = Depends(get_db)):
    saved = snapshot(db, project_id, payload.revision)
    document = saved["document"]
    if not isinstance(document, GnnetDocument):
        raise HTTPException(422, "This operation requires an explicit-route GNNet project.")
    if saved["archived"]:
        raise HTTPException(409, "Restore this project before saving comparisons.")
    result = calculate_gnnet_capacity(document, project_id, payload)
    entry = GnnetCapacityAlternative(project_id=project_id, revision=payload.revision, name=payload.name,
                                     baseline_sha256=sha256(document.model_dump_json().encode()).hexdigest(),
                                     review_json=json.dumps(result, allow_nan=False))
    db.add(entry)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "This revision already has an alternative with that name.") from exc
    return alternative_record(entry)


def gnnet_prediction(document, project_id, payload, *, network=False):
    try:
        outputs = forecast(document, payload, network=network)
    except InferenceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(503, "Provisional model snapshots or local inference capacity are unavailable.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"status": "provisional_research", "project_id": project_id, "eligibility": PROVISIONAL_DOMAIN,
            "source_configuration_sha256": document.provenance.configuration_sha256,
            "proposal": payload} | (outputs if network else {"outputs": outputs})


@router.post("/{project_id}/gnnet-forecast")
def gnnet_forecast(project_id: str, payload: GnnetForecast, db: Session = Depends(get_db)):
    return gnnet_prediction(gnnet_snapshot(db, project_id, payload.revision), project_id, payload)


@router.post("/{project_id}/gnnet-network-forecast")
def gnnet_network_forecast(project_id: str, payload: GnnetProposal, db: Session = Depends(get_db)):
    return gnnet_prediction(gnnet_snapshot(db, project_id, payload.revision), project_id, payload, network=True)


@router.post("/tools/address")
def suggest_addresses(document: TopologyDocument):
    used = [link.source_ip.network for link in document.links if link.source_ip]
    candidates = iter(IPv4Network("10.64.0.0/16").subnets(new_prefix=30))
    raw = document.model_dump(mode="json")
    try:
        for link in raw["links"]:
            if link["source_ip"] is not None:
                continue
            subnet = next(subnet for subnet in candidates if not any(subnet.overlaps(other) for other in used))
            used.append(subnet)
            a, b = subnet.hosts()
            link["source_ip"], link["target_ip"] = f"{a}/30", f"{b}/30"
        return TopologyDocument.model_validate(raw)
    except (StopIteration, ValidationError) as exc:
        raise HTTPException(422, "Automatic addressing has no suitable space in its isolated /16 pool.") from exc


class TwinExperiment(StudioModel):
    baseline: TopologyDocument
    proposed: TopologyDocument
    duration_seconds: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    buffer_packets: int = Field(default=32, ge=0, le=1024)
    propagation_ms: float = Field(default=1, ge=0, le=1000, allow_inf_nan=False)


@router.post("/tools/packet-twin")
def packet_twin(payload: TwinExperiment):
    from .packet_twin import paired_twin
    try:
        return paired_twin(payload.baseline, payload.proposed, payload.duration_seconds,
                           payload.buffer_packets, payload.propagation_ms)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class CustomForecastRequest(StudioModel):
    baseline: TopologyDocument
    proposed: TopologyDocument
    accept_exploratory_mapping: bool = False


@router.post("/tools/custom-forecast")
def custom_forecast(payload: CustomForecastRequest):
    from .gnnet_forecast import forecast_custom
    if not payload.accept_exploratory_mapping:
        raise HTTPException(422, "Explicitly accept the unvalidated feature-unit mapping.")
    try:
        return forecast_custom(payload.baseline, payload.proposed)
    except InferenceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OSError, RuntimeError, KeyError) as exc:
        raise HTTPException(503, "Verified provisional checkpoints unavailable.") from exc


@router.post("/tools/paired-frr-bundle")
def paired_frr_bundle(payload: TwinExperiment):
    from .paired_lab import prepare_pair
    try:
        files = prepare_pair(payload.baseline, payload.proposed, payload.duration_seconds)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(bundle_zip(files), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="impacttwin-paired-frr.zip"'})


class FrrReceiptReview(StudioModel):
    baseline: TopologyDocument
    proposed: TopologyDocument
    receipt: dict


@router.post("/tools/paired-frr-receipt")
def paired_frr_receipt(payload: FrrReceiptReview):
    from .paired_lab import review_receipt
    try:
        return review_receipt(payload.baseline, payload.proposed, payload.receipt)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

"""Bounded, split-aware GNNet catalog and configuration reconstruction."""
from collections import defaultdict
from hashlib import file_digest, sha256
import json
from math import isfinite

from sqlalchemy import select

from ..dataset_models import (
    DatasetArchive, DatasetCollection, DatasetCollectionScenario, DatasetFlow, DatasetOutcome,
    DatasetPortOutcome, DatasetRouting, DatasetScenario, DatasetSource, DatasetSplit, DatasetTopology,
)
from ..gnn.gnnet_audit import _archive_members, _matrix, directed_port_matrix
from ..gnnet_document import GnnetDocument
from ..config import settings
from .gnnet_examples import (
    DEMO_ARCHIVES, EXAMPLES, approved_archive_key, demonstration_archive, directed_capacities,
    load_configuration, reserved_archives,
)

SOURCE = "gnnet-2021"
COLLECTION = "gnnet-train-size-intensity-v1"
WAREHOUSE_COLLECTION = "gnnet-warehouse-train-v1"
POLICY = {
    "train": "approved_subset", "validation": "not_indexed",
    "test": "protected", "test-with-labels": "protected",
}
UNITS = {"delay": "simulator time unit", "delay_variance": "simulator time unit squared",
         "drop_fraction": "fraction", "offered_rate": "GNNet traffic rate unit",
         "capacity": "GNNet capacity unit", "packet_size": "GNNet packet size unit",
         "generated_packet_rate": "packets per simulator time unit",
         "dropped_packet_rate": "packets per simulator time unit",
         "simulator_bandwidth_raw": "kbits per simulator time unit",
         "port_utilization": "fraction", "port_loss": "fraction", "queue_utilization": "fraction",
         "queue_loss": "fraction", "queue_average_occupancy": "recorded simulator occupancy unit",
         "queue_maximum_occupancy": "recorded simulator occupancy unit",
         "port_mean_packet_size": "recorded simulator packet size unit",
         "queue_mean_packet_size": "recorded simulator packet size unit"}
PORT_FIELDS = ("port_utilization", "port_loss", "port_mean_packet_size", "queue_utilization", "queue_loss",
               "queue_average_occupancy", "queue_maximum_occupancy", "queue_mean_packet_size")
CACHE_LIMIT = 2 * 1024**3


def canonical_sha(value):
    content = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(content.encode()).hexdigest()


def digest_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def scenario_id(provenance):
    return canonical_sha([SOURCE, provenance["partition"], provenance["archive"],
                          provenance["row"], provenance["scenario"]])


def configuration_parts(document):
    data = document.model_dump(mode="json")
    capacities = [[arc.pop("bandwidth") if arc is not None else None
                   for arc in (link["forward"], link["reverse"])] for link in data["links"]]
    routes = [flow.pop("route") for flow in data["flows"]]
    topology_id = canonical_sha([[{k: v for k, v in node.items() if k not in {"x", "y"}}
                                  for node in data["nodes"]], data["links"]])
    routing_id = canonical_sha([topology_id, routes])
    return {"id": scenario_id(data["provenance"]), "topology_id": topology_id,
            "routing_id": routing_id, "nodes": data["nodes"], "links": data["links"], "routes": routes,
            "capacities": capacities, "provenance": data["provenance"], "flows": data["flows"]}


def reconstruct(*, nodes, links, routes, capacities, provenance, flows):
    links = [
        link | {"forward": link["forward"] | {"bandwidth": forward},
                "reverse": link["reverse"] | {"bandwidth": reverse} if link["reverse"] is not None else None}
        for link, (forward, reverse) in zip(links, capacities, strict=True)
    ]
    return GnnetDocument(
        format="impacttwin.gnnet.v1", provenance=provenance, nodes=nodes, links=links,
        flows=[values | {"route": route} for route, values in zip(routes, flows, strict=True)],
    )


def configuration_metrics(document):
    offered = defaultdict(float)
    lengths = []
    for flow in document.flows:
        if flow.offered_rate:
            lengths.append(len(flow.route) - 1)
            for arc in zip(flow.route, flow.route[1:]):
                offered[arc] += flow.offered_rate
    return {
        "node_count": len(document.nodes), "intensity": document.provenance.workload_intensity,
        "max_load": max((offered[arc] / capacity for arc, capacity in directed_capacities(document).items()),
                        default=0.0),
        "max_hops": max(lengths, default=0), "active_flows": len(lengths),
    }


def demonstration_rows(root):
    """Select low, middle and high configured intensity from successful scenarios per size."""
    for key in DEMO_ARCHIVES:
        if not approved_archive_key(key):
            continue
        archive = demonstration_archive(root, key)
        if not archive.is_file():
            continue
        members = _archive_members(archive, ("input_files.txt", "traffic.txt", "stability.txt"))
        eligible = sorted((float(traffic.partition("|")[0]), row)
                          for row, (traffic, status) in enumerate(zip(
                              members["traffic.txt"], members["stability.txt"], strict=True))
                          if status.split(";")[2].strip() == "OK")
        if not eligible:
            continue
        selected = {eligible[index][1] for index in (0, len(eligible) // 2, -1)}
        eligible_rows = {row for _, row in eligible}
        selected.update(row for _, size, row, _ in EXAMPLES.values()
                        if size == int(key.split("/")[0]) and row in eligible_rows)
        yield key, archive, members, sorted(selected)


def load_outcomes(document, results):
    size = len(document.nodes)
    matrix = _matrix(results, 11, size * size)
    for flow in document.flows:
        if not flow.offered_rate:
            continue
        source, target = flow.route[0], flow.route[-1]
        values = matrix[int(source) * size + int(target)]
        generated, dropped, delay, variance = map(float, values[[1, 2, 3, 10]])
        generated = generated if isfinite(generated) and generated >= 0 else None
        dropped = dropped if isfinite(dropped) and generated is not None and 0 <= dropped <= generated else None
        received = dropped is not None and generated > dropped
        yield {"source": source, "target": target, "generated": generated, "dropped": dropped,
               "delay": delay if received and isfinite(delay) and delay >= 0 else None,
               "delay_variance": variance if received and isfinite(variance) and variance >= 0 else None,
               "drop_fraction": dropped / generated if dropped is not None and generated > 0 else None,
               "supplemental": {
                   "simulator_bandwidth_raw": finite_range(float(values[0])),
                   "log_delay": float(values[4]) if received and isfinite(values[4]) else None,
                   **{f"delay_p{p}": finite_range(float(value)) if received else None
                      for p, value in zip((10, 20, 50, 80, 90), values[5:10], strict=True)},
               }}


def finite_range(value, upper=float("inf")):
    return value if isfinite(value) and 0 <= value <= upper else None


def load_port_outcomes(document, results):
    edges = list(directed_capacities(document))
    matrix = directed_port_matrix(results, len(document.nodes), edges)
    for (source, target), values in zip(edges, matrix, strict=True):
        yield {"source": source, "target": target, "measurements": {
            field: finite_range(float(value), 1 if i in (0, 1, 3, 4) else float("inf"))
            for i, (field, value) in enumerate(zip(PORT_FIELDS, values, strict=True))
        }}


def initialize_catalog(db):
    if db.get(DatasetSource, SOURCE) is None:
        db.add(DatasetSource(id=SOURCE, name="GNNet 2021",
                             documentation="https://bnn.upc.edu/challenge/gnnet2021/dataset/"))
        db.flush()
        db.add_all(DatasetSplit(id=split, source_id=SOURCE, access=access) for split, access in POLICY.items())
        db.flush()
    for collection, description in (
        (COLLECTION, "Successful training scenarios by node count and configured intensity"),
        (WAREHOUSE_COLLECTION, "Successful scenarios with a verified training warehouse source"),
    ):
        if db.get(DatasetCollection, collection) is None:
            db.add(DatasetCollection(id=collection, description=description))
    db.flush()


def register_scenario(db, parts, metrics, key, row, collection):
    topology_id, routing_id = parts["topology_id"], parts["routing_id"]
    scenario = db.get(DatasetScenario, parts["id"])
    if scenario is None:
        if db.get(DatasetTopology, topology_id) is None:
            db.add(DatasetTopology(sha256=topology_id, nodes=parts["nodes"], links=parts["links"]))
            db.flush()
        if db.get(DatasetRouting, routing_id) is None:
            db.add(DatasetRouting(sha256=routing_id, topology_id=topology_id, routes=parts["routes"]))
            db.flush()
        db.add(DatasetScenario(id=parts["id"], archive_key=key, archive_row=row,
                               topology_id=topology_id, routing_id=routing_id,
                               provenance=parts["provenance"], capacities=parts["capacities"], **metrics))
        db.flush()
    elif scenario.provenance != parts["provenance"]:
        raise ValueError(f"Catalog configuration provenance changed for {parts['id']}")
    if db.get(DatasetCollectionScenario, (collection, parts["id"])) is not None:
        return False
    db.add(DatasetCollectionScenario(collection_id=collection, scenario_id=parts["id"]))
    db.flush()
    return True


def register_archive(db, key, checksum, size):
    saved_archive = db.get(DatasetArchive, key)
    if saved_archive is not None and (saved_archive.sha256 != checksum or saved_archive.split_id != "train"):
        raise ValueError(f"Catalog archive provenance changed for {key}")
    if saved_archive is None:
        db.add(DatasetArchive(key=key, split_id="train", sha256=checksum, bytes=size))
        db.flush()


def ingest(db, root):
    initialize_catalog(db)
    counts = {"archives": 0, "selected": 0, "inserted": 0, "active_flows": 0, "inserted_port_observations": 0}
    for key, archive, members, rows in demonstration_rows(root):
        verified_archive = digest_file(archive)
        register_archive(db, key, verified_archive, archive.stat().st_size)
        counts["archives"] += 1
        outcomes = None
        for row in rows:
            document = load_configuration(root, key, row, members=members)
            parts = configuration_parts(document)
            metrics = configuration_metrics(document)
            counts["selected"] += 1
            counts["active_flows"] += metrics["active_flows"]
            if not register_scenario(db, parts, metrics, key, row, COLLECTION):
                continue
            db.add_all(DatasetFlow(scenario_id=parts["id"], position=i, **flow)
                       for i, flow in enumerate(parts["flows"]))
            if outcomes is None:
                outcomes = _archive_members(archive, ("input_files.txt", "simulationResults.txt", "linkUsage.txt"))
            if outcomes["input_files.txt"][row] != members["input_files.txt"][row]:
                raise ValueError(f"Outcome row does not match the catalog configuration in {key}:{row}")
            db.add_all(DatasetOutcome(scenario_id=parts["id"], **outcome)
                       for outcome in load_outcomes(document, outcomes["simulationResults.txt"][row]))
            port_observations = list(load_port_outcomes(document, outcomes["linkUsage.txt"][row]))
            db.add_all(DatasetPortOutcome(scenario_id=parts["id"], **outcome) for outcome in port_observations)
            counts["inserted_port_observations"] += len(port_observations)
            db.flush()
            counts["inserted"] += 1
        if digest_file(archive) != verified_archive:
            raise ValueError(f"Source archive changed during ingestion for {key}")
    return counts


def permitted_scenarios():
    keys = [key for key in DEMO_ARCHIVES if approved_archive_key(key)]
    memberships = select(DatasetCollectionScenario.scenario_id).where(
        DatasetCollectionScenario.scenario_id == DatasetScenario.id)
    legacy = memberships.where(DatasetCollectionScenario.collection_id == COLLECTION).exists()
    access = DatasetScenario.archive_key.in_(keys) & legacy
    if settings.gnnet_warehouse_dir:
        warehouse = memberships.where(DatasetCollectionScenario.collection_id == WAREHOUSE_COLLECTION).exists()
        access = access | (DatasetScenario.archive_key.not_in(reserved_archives()) & warehouse)
    return select(DatasetScenario).join(DatasetArchive).where(DatasetArchive.split_id == "train", access)


def catalog_configuration(db, scenario):
    topology = db.get(DatasetTopology, scenario.topology_id)
    routing = db.get(DatasetRouting, scenario.routing_id)
    flows = db.scalars(select(DatasetFlow).where(DatasetFlow.scenario_id == scenario.id)
                       .order_by(DatasetFlow.position))
    return reconstruct(nodes=topology.nodes, links=topology.links, routes=routing.routes,
                       capacities=scenario.capacities, provenance=scenario.provenance,
                       flows=({"offered_rate": flow.offered_rate, "packet_size": flow.packet_size,
                               "workload": flow.workload} for flow in flows))

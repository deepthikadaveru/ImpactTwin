"""Search and blind predictions over the permitted demonstration catalog."""
from datetime import datetime, timezone
from hashlib import sha256
from math import fsum, sqrt
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field, FiniteFloat
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..dataset_models import (
    DatasetArchive, DatasetCheckpoint, DatasetOutcome, DatasetPortOutcome, DatasetReveal, DatasetRun, DatasetRunModel,
    DatasetScenario,
)
from ..db import get_db
from ..studio_models_base import Name, StudioModel
from . import gnnet_forecast, studio
from .dataset_catalog import (
    COLLECTION, POLICY, SOURCE, UNITS, WAREHOUSE_COLLECTION, catalog_configuration, digest_file,
    load_outcomes, load_port_outcomes, permitted_scenarios, scenario_id,
)
from .gnnet_warehouse import line, permitted_key
from .warehouse_catalog import scenario_warehouse

router = APIRouter(prefix="/api/dataset-explorer", tags=["Dataset Explorer"])
TARGETS = ("delay", "delay_variance", "drop_fraction")
BLIND_PROTOCOL = "gnnet-config-only-v1"


class CatalogProject(StudioModel):
    name: Name
    description: str = Field(default="", max_length=1000)


class InterventionEdits(StudioModel):
    capacities: dict[str, Annotated[FiniteFloat, Field(ge=10_000, le=100_000)]] = Field(default_factory=dict, max_length=2500)
    rates: dict[str, Annotated[FiniteFloat, Field(ge=0, le=1e9)]] = Field(default_factory=dict, max_length=2500)
    failed: list[Annotated[str, Field(max_length=100)]] = Field(default_factory=list, max_length=2500)
    routers: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=50)


@router.post("/scenarios/{scenario_key}/intervention-forecast")
def intervention_forecast(scenario_key: str, edits: InterventionEdits, db: Session = Depends(get_db)):
    row = get_scenario(db, scenario_key)
    document, _ = read_configuration(db, row)
    try:
        result = gnnet_forecast.forecast_edits(document, edits)
    except gnnet_forecast.InferenceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OSError, RuntimeError, KeyError) as exc:
        raise HTTPException(503, "Verified provisional model output is unavailable.") from exc
    return result | {"scenario_id": row.id, "configuration_sha256": document.provenance.configuration_sha256,
                     "edits": edits.model_dump(mode="json"), "units": UNITS}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def summary(row):
    return {"id": row.id, "provenance": row.provenance, "topology_id": row.topology_id,
            "routing_id": row.routing_id, "node_count": row.node_count,
            "workload_intensity": row.intensity, "max_directed_offered_load_ratio": row.max_load,
            "max_active_route_hops": row.max_hops, "active_flows": row.active_flows,
            "configured_congestion_band": "overloaded" if row.max_load >= 1 else
            "high" if row.max_load >= 0.8 else "below_high"}


def get_scenario(db, key):
    row = db.scalar(permitted_scenarios().where(DatasetScenario.id == key))
    if (row is None or scenario_id(row.provenance) != key or row.provenance["archive"] != row.archive_key
            or row.provenance["partition"] != "train"
            or settings.gnnet_warehouse_dir and not permitted_key(row.archive_key)):
        raise HTTPException(404, "Permitted catalog scenario not found.")
    return row


def warehouse_document(warehouse, row):
    document = warehouse.configuration(row.archive_key, row.archive_row, expected_id=row.provenance["scenario"])
    if document.provenance.model_dump(mode="json") != row.provenance:
        raise HTTPException(503, "The warehouse configuration does not match the indexed fingerprint.")
    return document


def read_configuration(db, row):
    with scenario_warehouse(db, row) as warehouse:
        if warehouse is not None:
            return warehouse_document(warehouse, row), "warehouse"
        return catalog_configuration(db, row), "catalog"


def get_run(db, run_id):
    run = db.get(DatasetRun, run_id)
    if run is None:
        raise HTTPException(404, "Prediction run not found.")
    scenario = get_scenario(db, run.scenario_id)
    if run.configuration_sha256 != scenario.provenance["configuration_sha256"] or run.protocol != BLIND_PROTOCOL:
        raise HTTPException(409, "The saved run does not match the current verified scenario configuration.")
    return run


def run_response(run, reveal=None):
    return {"id": run.id, "scenario_id": run.scenario_id, "created_at": run.created_at,
            "protocol": run.protocol, "configuration_sha256": run.configuration_sha256,
            "predictions": run.predictions, "revealed_at": reveal.revealed_at if reveal else None,
            "comparison": reveal.comparison if reveal else None}


@router.get("/inventory")
def inventory(db: Session = Depends(get_db)):
    permitted = permitted_scenarios().subquery()
    archives, scenarios, topologies, routings, flows = db.execute(select(
        func.count(func.distinct(permitted.c.archive_key)), func.count(permitted.c.id),
        func.count(func.distinct(permitted.c.topology_id)), func.count(func.distinct(permitted.c.routing_id)),
        func.coalesce(func.sum(permitted.c.active_flows), 0),
    )).one()
    return {"source": SOURCE, "collection": WAREHOUSE_COLLECTION if settings.gnnet_warehouse_dir else COLLECTION,
            "units": UNITS,
            "splits": [{"id": split, "access": access,
                        "catalogued_scenarios": scenarios if split == "train" else 0}
                       for split, access in POLICY.items()],
            "catalogued_archives": archives, "catalogued_topologies": topologies,
            "catalogued_routing_configurations": routings, "catalogued_active_flows": flows,
            "model_architectures": gnnet_forecast.ARCHITECTURES,
            "model_status": "provisional_checkpoints_verified_on_inference"}


@router.get("/scenarios")
def scenarios(
    db: Annotated[Session, Depends(get_db)],
    split: Literal["train", "validation", "test", "test-with-labels"] | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    node_count: Annotated[int | None, Query(ge=25, le=50)] = None,
    topology: Annotated[str | None, Query(pattern="^[a-f0-9]{64}$")] = None,
    min_intensity: Annotated[float | None, Query(ge=0, le=1e9)] = None,
    max_intensity: Annotated[float | None, Query(ge=0, le=1e9)] = None,
    min_load: Annotated[float | None, Query(ge=0, le=1e9)] = None,
    max_load: Annotated[float | None, Query(ge=0, le=1e9)] = None,
    congestion: Literal["below_high", "high", "overloaded"] | None = None,
    min_hops: Annotated[int | None, Query(ge=0, le=119)] = None,
    max_hops: Annotated[int | None, Query(ge=0, le=119)] = None,
    seed: Annotated[int | None, Query(ge=0, le=2**32 - 1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    if split not in (None, "train"):
        return {"total": 0, "items": [], "limit": limit, "offset": offset}
    query = permitted_scenarios()
    if q:
        query = query.where(or_(DatasetScenario.id.startswith(q, autoescape=True),
                                DatasetScenario.archive_key.contains(q, autoescape=True),
                                DatasetScenario.provenance["graph"].as_string().contains(q, autoescape=True),
                                DatasetScenario.provenance["routing"].as_string().contains(q, autoescape=True)))
    if node_count is not None:
        query = query.where(DatasetScenario.node_count == node_count)
    if topology is not None:
        query = query.where(DatasetScenario.topology_id == topology)
    for column, lower, upper in ((DatasetScenario.intensity, min_intensity, max_intensity),
                                 (DatasetScenario.max_load, min_load, max_load),
                                 (DatasetScenario.max_hops, min_hops, max_hops)):
        if lower is not None and upper is not None and lower > upper:
            raise HTTPException(422, "A minimum filter must be less than or equal to its maximum.")
        if lower is not None:
            query = query.where(column >= lower)
        if upper is not None:
            query = query.where(column <= upper)
    if congestion == "below_high":
        query = query.where(DatasetScenario.max_load < 0.8)
    if congestion == "high":
        query = query.where(DatasetScenario.max_load >= 0.8, DatasetScenario.max_load < 1)
    if congestion == "overloaded":
        query = query.where(DatasetScenario.max_load >= 1)
    if seed is not None:
        ids = db.scalars(query.with_only_columns(DatasetScenario.id)).all()
        ids.sort(key=lambda identity: sha256(f"{seed}:{identity}".encode()).digest())
        page = ids[offset:offset + limit]
        rows = {row.id: row for row in db.scalars(query.where(DatasetScenario.id.in_(page)))}
        return {"total": len(ids), "items": [summary(rows[key]) for key in page], "limit": limit, "offset": offset}
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(DatasetScenario.node_count, DatasetScenario.archive_key,
                                     DatasetScenario.archive_row, DatasetScenario.id).offset(offset).limit(limit))
    return {"total": total, "items": [summary(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/scenarios/{scenario_key}")
def configuration(scenario_key: str, db: Session = Depends(get_db)):
    row = get_scenario(db, scenario_key)
    archive = db.get(DatasetArchive, row.archive_key)
    document, storage = read_configuration(db, row)
    return summary(row) | {"document": document, "archive_sha256": archive.sha256, "units": UNITS, "storage": storage}


@router.get("/scenarios/{scenario_key}/preview")
def preview(scenario_key: str, db: Session = Depends(get_db)):
    row = get_scenario(db, scenario_key)
    document, storage = read_configuration(db, row)
    return summary(row) | {"nodes": document.nodes, "links": document.links, "storage": storage}


@router.post("/scenarios/{scenario_key}/projects", status_code=201)
def save_project(scenario_key: str, payload: CatalogProject, db: Session = Depends(get_db)):
    row = get_scenario(db, scenario_key)
    document, _ = read_configuration(db, row)
    return studio.insert(db, payload.name, payload.description, document)


@router.post("/scenarios/{scenario_key}/predictions", status_code=201)
def predict(scenario_key: str, db: Session = Depends(get_db)):
    row = get_scenario(db, scenario_key)
    document, _ = read_configuration(db, row)
    try:
        predictions = gnnet_forecast.predict_configuration(document)
    except gnnet_forecast.InferenceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        if str(exc) in {
            "The network size or configured link load falls outside the fitted GNNet envelope.",
            "No active flow has a route in the fitted GNNet envelope.",
        }:
            raise HTTPException(422, str(exc)) from exc
        raise HTTPException(503, "The provisional model registry failed verification.") from exc
    except (OSError, RuntimeError, KeyError) as exc:
        raise HTTPException(503, "Verified provisional model output is unavailable.") from exc
    run = DatasetRun(id=str(uuid4()), scenario_id=row.id, configuration_sha256=document.provenance.configuration_sha256,
                     created_at=utc_now(), protocol=BLIND_PROTOCOL, predictions=predictions)
    db.add(run)
    db.flush()
    for model in predictions["outputs"]:
        digest = model["checkpoint_sha256"]
        if db.get(DatasetCheckpoint, digest) is None:
            checkpoint = DatasetCheckpoint(sha256=digest, architecture=model["architecture"],
                                           provenance={key: value for key, value in model.items() if key != "flows"})
            try:
                with db.begin_nested():
                    db.add(checkpoint)
                    db.flush()
            except IntegrityError:
                if db.get(DatasetCheckpoint, digest) is None:
                    raise
        db.add(DatasetRunModel(run_id=run.id, checkpoint_id=digest))
    db.commit()
    return run_response(run)


@router.get("/runs")
def history(db: Annotated[Session, Depends(get_db)], scenario_id: str | None = None,
            limit: Annotated[int, Query(ge=1, le=100)] = 20, offset: Annotated[int, Query(ge=0)] = 0):
    permitted = permitted_scenarios().subquery()
    query = (select(DatasetRun, DatasetReveal)
             .join(permitted, permitted.c.id == DatasetRun.scenario_id)
             .outerjoin(DatasetReveal, DatasetReveal.run_id == DatasetRun.id))
    if scenario_id is not None:
        query = query.where(DatasetRun.scenario_id == scenario_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(DatasetRun.created_at.desc(), DatasetRun.id).offset(offset).limit(limit))
    return {"total": total, "items": [{"id": run.id, "scenario_id": run.scenario_id,
                                      "created_at": run.created_at, "revealed_at": reveal.revealed_at if reveal else None}
                                     for run, reveal in rows], "limit": limit, "offset": offset}


@router.get("/runs/{run_id}")
def saved_run(run_id: str, db: Session = Depends(get_db)):
    run = get_run(db, run_id)
    return run_response(run, db.get(DatasetReveal, run.id))


def calculate_comparison(actuals, outputs):
    by_pair = {(row["source"], row["target"]): row for row in actuals}
    comparisons = []
    for model in outputs:
        errors = {target: [] for target in TARGETS}
        for flow in model["flows"]:
            truth = by_pair.get((flow["source"], flow["target"]), {})
            for target in TARGETS:
                if truth.get(target) is not None:
                    errors[target].append(flow["targets"][target] - truth[target])
        metrics = {}
        for target, values in errors.items():
            metrics[target] = {
                "scored": len(values),
                "mae": fsum(map(abs, values)) / len(values) if values else None,
                "rmse": sqrt(fsum(value**2 for value in values) / len(values)) if values else None,
                "mean_signed_error": fsum(values) / len(values) if values else None,
            }
        comparisons.append({"architecture": model["architecture"], "checkpoint_sha256": model["checkpoint_sha256"],
                            "metrics": metrics})
    return comparisons


def reveal_measurements(db, scenario):
    with scenario_warehouse(db, scenario) as warehouse:
        if warehouse is not None:
            key = scenario.archive_key
            manifest = warehouse.manifest(key)
            if digest_file(warehouse.shard(key, manifest[0])) != manifest[2]:
                raise HTTPException(503, "Warehouse measurement shard failed its checksum.")
            document = warehouse_document(warehouse, scenario)
            labels = warehouse.members(key, scenario.archive_row, columns=("path_outcomes", "ports_queues"))
            paths = list(load_outcomes(document, line(labels["path_outcomes"])))
            ports = list(load_port_outcomes(document, line(labels["ports_queues"])))
        else:
            paths = [{"source": row.source, "target": row.target, "generated": row.generated, "dropped": row.dropped,
                      "supplemental": row.supplemental, **{target: getattr(row, target) for target in TARGETS}}
                     for row in db.scalars(select(DatasetOutcome).where(DatasetOutcome.scenario_id == scenario.id))]
            ports = [{"source": row.source, "target": row.target, "measurements": row.measurements}
                     for row in db.scalars(select(DatasetPortOutcome).where(DatasetPortOutcome.scenario_id == scenario.id))]
    actuals = [{"source": row["source"], "target": row["target"],
                "generated_packet_rate": row["generated"], "dropped_packet_rate": row["dropped"],
                "supplemental": row["supplemental"], **{target: row[target] for target in TARGETS}}
               for row in sorted(paths, key=lambda item: (item["source"], item["target"]))]
    directed = [{"source": port["source"], "target": port["target"], **port["measurements"]}
                for port in sorted(ports, key=lambda item: (item["source"], item["target"]))]
    return actuals, directed


@router.post("/runs/{run_id}/reveal")
def reveal_outcomes(run_id: str, db: Session = Depends(get_db)):
    run = get_run(db, run_id)
    reveal = db.get(DatasetReveal, run.id)
    if reveal is None:
        actuals, directed = reveal_measurements(db, get_scenario(db, run.scenario_id))
        if not actuals:
            raise HTTPException(404, "No permitted simulator outcomes are available for this scenario.")
        comparison = {"evidence": "gnnet_training_simulation", "units": UNITS, "actuals": actuals,
                      "directed_port_actuals": directed,
                      "models": calculate_comparison(actuals, run.predictions["outputs"])}
        reveal = DatasetReveal(run_id=run.id, revealed_at=utc_now(), comparison=comparison)
        db.add(reveal)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            reveal = db.get(DatasetReveal, run.id)
            if reveal is None:
                raise
    return run_response(run, reveal)


@router.get("/scenarios/{scenario_key}/baseline-evidence")
def baseline_evidence(scenario_key: str, db: Session = Depends(get_db)):
    scenario = get_scenario(db, scenario_key)
    actuals, _ = reveal_measurements(db, scenario)
    if not actuals:
        raise HTTPException(404, "No recorded outcomes for this baseline.")
    return {"scenario_id": scenario.id, "configuration_sha256": scenario.provenance["configuration_sha256"],
            "evidence": "gnnet_training_simulation", "units": UNITS, "actuals": actuals}

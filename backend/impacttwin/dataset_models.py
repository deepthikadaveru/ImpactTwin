"""Additive application tables for the bounded GNNet demonstration catalog."""
from sqlalchemy import Float, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class DatasetSource(Base):
    __tablename__ = "dataset_source"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    documentation: Mapped[str] = mapped_column(String(240))


class DatasetSplit(Base):
    __tablename__ = "dataset_split"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("dataset_source.id"))
    access: Mapped[str] = mapped_column(String(40))


class DatasetArchive(Base):
    __tablename__ = "dataset_archive"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    split_id: Mapped[str] = mapped_column(ForeignKey("dataset_split.id"), index=True)
    sha256: Mapped[str] = mapped_column(String(64))
    bytes: Mapped[int] = mapped_column(Integer)


class DatasetTopology(Base):
    __tablename__ = "dataset_topology"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    nodes: Mapped[list] = mapped_column(JSON)
    links: Mapped[list] = mapped_column(JSON)


class DatasetRouting(Base):
    __tablename__ = "dataset_routing"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    topology_id: Mapped[str] = mapped_column(ForeignKey("dataset_topology.sha256"), index=True)
    routes: Mapped[list] = mapped_column(JSON)


class DatasetScenario(Base):
    __tablename__ = "dataset_scenario"
    __table_args__ = (UniqueConstraint("archive_key", "archive_row"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    archive_key: Mapped[str] = mapped_column(ForeignKey("dataset_archive.key"))
    archive_row: Mapped[int] = mapped_column(Integer)
    topology_id: Mapped[str] = mapped_column(ForeignKey("dataset_topology.sha256"), index=True)
    routing_id: Mapped[str] = mapped_column(ForeignKey("dataset_routing.sha256"))
    provenance: Mapped[dict] = mapped_column(JSON)
    capacities: Mapped[list] = mapped_column(JSON)
    node_count: Mapped[int] = mapped_column(Integer, index=True)
    intensity: Mapped[float] = mapped_column(Float, index=True)
    max_load: Mapped[float] = mapped_column(Float, index=True)
    max_hops: Mapped[int] = mapped_column(Integer, index=True)
    active_flows: Mapped[int] = mapped_column(Integer)


class DatasetFlow(Base):
    __tablename__ = "dataset_flow"
    scenario_id: Mapped[str] = mapped_column(ForeignKey("dataset_scenario.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    offered_rate: Mapped[float] = mapped_column(Float)
    packet_size: Mapped[float] = mapped_column(Float)
    workload: Mapped[str] = mapped_column(String(240))


class DatasetOutcome(Base):
    __tablename__ = "dataset_outcome"
    scenario_id: Mapped[str] = mapped_column(ForeignKey("dataset_scenario.id"), primary_key=True)
    source: Mapped[str] = mapped_column(String(8), primary_key=True)
    target: Mapped[str] = mapped_column(String(8), primary_key=True)
    generated: Mapped[float | None] = mapped_column(Float)
    dropped: Mapped[float | None] = mapped_column(Float)
    delay: Mapped[float | None] = mapped_column(Float)
    delay_variance: Mapped[float | None] = mapped_column(Float)
    drop_fraction: Mapped[float | None] = mapped_column(Float)
    supplemental: Mapped[dict] = mapped_column(JSON)


class DatasetPortOutcome(Base):
    __tablename__ = "dataset_port_outcome"
    scenario_id: Mapped[str] = mapped_column(ForeignKey("dataset_scenario.id"), primary_key=True)
    source: Mapped[str] = mapped_column(String(8), primary_key=True)
    target: Mapped[str] = mapped_column(String(8), primary_key=True)
    measurements: Mapped[dict] = mapped_column(JSON)


class DatasetCollection(Base):
    __tablename__ = "dataset_collection"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    description: Mapped[str] = mapped_column(String(240))


class DatasetCollectionScenario(Base):
    __tablename__ = "dataset_collection_scenario"
    collection_id: Mapped[str] = mapped_column(ForeignKey("dataset_collection.id"), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("dataset_scenario.id"), primary_key=True)


class DatasetCheckpoint(Base):
    __tablename__ = "dataset_checkpoint"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    architecture: Mapped[str] = mapped_column(String(40))
    provenance: Mapped[dict] = mapped_column(JSON)


class DatasetRun(Base):
    __tablename__ = "dataset_run"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("dataset_scenario.id"), index=True)
    configuration_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    protocol: Mapped[str] = mapped_column(String(40))
    predictions: Mapped[dict] = mapped_column(JSON)


class DatasetRunModel(Base):
    __tablename__ = "dataset_run_model"
    run_id: Mapped[str] = mapped_column(ForeignKey("dataset_run.id"), primary_key=True)
    checkpoint_id: Mapped[str] = mapped_column(ForeignKey("dataset_checkpoint.sha256"), primary_key=True)


class DatasetReveal(Base):
    __tablename__ = "dataset_reveal"
    run_id: Mapped[str] = mapped_column(ForeignKey("dataset_run.id"), primary_key=True)
    revealed_at: Mapped[str] = mapped_column(String(40))
    comparison: Mapped[dict] = mapped_column(JSON)

from datetime import datetime,timezone
from sqlalchemy import DateTime,ForeignKey,Integer,String,Text
from sqlalchemy.orm import Mapped,mapped_column
from .db import Base
def now(): return datetime.now(timezone.utc)
class Campaign(Base):
    __tablename__="campaigns"
    id:Mapped[str]=mapped_column(String(40),primary_key=True)
    name:Mapped[str]=mapped_column(String(160))
    status:Mapped[str]=mapped_column(String(32),default="queued",index=True)
    config_json:Mapped[str]=mapped_column(Text)
    total_scenarios:Mapped[int]=mapped_column(Integer,default=0)
    completed:Mapped[int]=mapped_column(Integer,default=0)
    failed:Mapped[int]=mapped_column(Integer,default=0)
    valid_records:Mapped[int]=mapped_column(Integer,default=0)
    message:Mapped[str]=mapped_column(Text,default="")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class Experiment(Base):
    __tablename__="experiments"
    id:Mapped[str]=mapped_column(String(40),primary_key=True)
    campaign_id:Mapped[str]=mapped_column(String(40),index=True)
    status:Mapped[str]=mapped_column(String(32),index=True)
    action:Mapped[str]=mapped_column(String(48))
    target_link:Mapped[str]=mapped_column(String(80))
    record_json:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)


class NetworkProject(Base):
    __tablename__ = "network_projects"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class NetworkRevision(Base):
    __tablename__ = "network_revisions"
    project_id: Mapped[str] = mapped_column(ForeignKey("network_projects.id"), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_json: Mapped[str] = mapped_column(Text)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class GnnetCapacityAlternative(Base):
    __tablename__ = "gnnet_capacity_alternatives"
    project_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    baseline_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    review_json: Mapped[str] = mapped_column(Text)

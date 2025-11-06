from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from acce_backend.db.base import Base

UUID_PK = Annotated[UUID, mapped_column(primary_key=True, default=uuid4)]


class Creator(Base):
    __tablename__ = "creators"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    name: Mapped[str] = mapped_column(String, nullable=False)
    niche: Mapped[str | None]
    channel_url: Mapped[str | None]
    profile_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    projects: Mapped[list["Project"]] = relationship(back_populates="creator")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    creator_id: Mapped[UUID] = mapped_column(ForeignKey("creators.id"), nullable=False)
    topic: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    verification_level: Mapped[str | None]
    project_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    outputs: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at: Mapped[datetime | None]

    creator: Mapped["Creator"] = relationship(back_populates="projects")
    performance_metrics: Mapped[list["PerformanceMetric"]] = relationship(back_populates="project")
    script_edits: Mapped[list["ScriptEdit"]] = relationship(back_populates="project")


class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    video_id: Mapped[str | None] = mapped_column(String)
    ctr: Mapped[float | None]
    avg_watch_time: Mapped[int | None]
    retention_curve: Mapped[list[float] | None] = mapped_column(JSON)
    likes: Mapped[int | None]
    dislikes: Mapped[int | None]
    views: Mapped[int | None]
    source: Mapped[str] = mapped_column(String, default="youtube_api")
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    submitted_by: Mapped[str | None]
    submitted_at: Mapped[datetime | None]

    project: Mapped["Project"] = relationship(back_populates="performance_metrics")


class ScriptEdit(Base):
    __tablename__ = "script_edits"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    stage: Mapped[str] = mapped_column(String, nullable=False)
    version_number: Mapped[int] = mapped_column()
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    edit_type: Mapped[str] = mapped_column(String, nullable=False)
    section: Mapped[str | None]
    diff_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project: Mapped["Project"] = relationship(back_populates="script_edits")


class LearningLog(Base):
    __tablename__ = "learning_log"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    creator_id: Mapped[UUID] = mapped_column(ForeignKey("creators.id"), nullable=False)
    change_type: Mapped[str] = mapped_column(String, nullable=False)
    change_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ResearchCache(Base):
    __tablename__ = "research_cache"

    id: Mapped[UUID] = mapped_column(UUID_PK)
    topic_hash: Mapped[str] = mapped_column(String, index=True)
    summary: Mapped[str] = mapped_column(String)
    source_url: Mapped[str | None]
    source_type: Mapped[str | None]
    verification_level: Mapped[str | None]
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    seeded: Mapped[bool] = mapped_column(default=False)
    metadata: Mapped[dict | None] = mapped_column(JSONB)

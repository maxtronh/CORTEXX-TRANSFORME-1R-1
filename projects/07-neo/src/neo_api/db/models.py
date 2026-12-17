"""Normalized persistence models with source provenance and raw payload retention."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    documentation_url: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    ingestion_runs: Mapped[list["IngestionRun"]] = relationship(back_populates="source")


class NEOObject(Base):
    __tablename__ = "neo_objects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spkid: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    primary_designation: Mapped[str | None] = mapped_column(String(80), index=True)
    name: Mapped[str | None] = mapped_column(String(200), index=True)
    is_neo: Mapped[bool | None] = mapped_column(Boolean)
    is_pha: Mapped[bool | None] = mapped_column(Boolean)
    object_type: Mapped[str | None] = mapped_column(String(40))
    absolute_magnitude_h: Mapped[float | None] = mapped_column(Float)
    diameter_km: Mapped[float | None] = mapped_column(Float)
    diameter_uncertainty_km: Mapped[float | None] = mapped_column(Float)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    source_version: Mapped[str | None] = mapped_column(String(40))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    orbital_solutions: Mapped[list["OrbitalSolution"]] = relationship(back_populates="object")
    close_approaches: Mapped[list["CloseApproach"]] = relationship(back_populates="object")


class OrbitalSolution(Base):
    __tablename__ = "orbital_solutions"
    __table_args__ = (
        UniqueConstraint("object_id", "source_version", "epoch_jd", name="uq_orbit_object_source_epoch"),
        Index("ix_orbit_object_epoch", "object_id", "epoch_jd"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    object_id: Mapped[int] = mapped_column(ForeignKey("neo_objects.id", ondelete="CASCADE"), nullable=False)
    epoch_jd: Mapped[float | None] = mapped_column(Float)
    semi_major_axis_au: Mapped[float | None] = mapped_column(Float)
    eccentricity: Mapped[float | None] = mapped_column(Float)
    inclination_deg: Mapped[float | None] = mapped_column(Float)
    longitude_ascending_node_deg: Mapped[float | None] = mapped_column(Float)
    argument_perihelion_deg: Mapped[float | None] = mapped_column(Float)
    mean_anomaly_deg: Mapped[float | None] = mapped_column(Float)
    perihelion_distance_au: Mapped[float | None] = mapped_column(Float)
    orbital_period_days: Mapped[float | None] = mapped_column(Float)
    moid_au: Mapped[float | None] = mapped_column(Float)
    orbit_class: Mapped[str | None] = mapped_column(String(40))
    source_version: Mapped[str | None] = mapped_column(String(40))
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    object: Mapped["NEOObject"] = relationship(back_populates="orbital_solutions")


class CloseApproach(Base):
    __tablename__ = "close_approaches"
    __table_args__ = (
        UniqueConstraint("object_id", "approach_date", "body", "orbit_id", name="uq_approach_object_date_body_orbit"),
        Index("ix_approach_date_body", "approach_date", "body"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    object_id: Mapped[int] = mapped_column(ForeignKey("neo_objects.id", ondelete="CASCADE"), nullable=False)
    approach_date: Mapped[str] = mapped_column(String(40), nullable=False)
    body: Mapped[str] = mapped_column(String(40), nullable=False, default="Earth")
    distance_au: Mapped[float | None] = mapped_column(Float)
    distance_min_au: Mapped[float | None] = mapped_column(Float)
    distance_max_au: Mapped[float | None] = mapped_column(Float)
    relative_velocity_km_s: Mapped[float | None] = mapped_column(Float)
    v_infinity_km_s: Mapped[float | None] = mapped_column(Float)
    time_uncertainty_text: Mapped[str | None] = mapped_column(String(80))
    orbit_id: Mapped[str | None] = mapped_column(String(40))
    source_version: Mapped[str | None] = mapped_column(String(40))
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    object: Mapped["NEOObject"] = relationship(back_populates="close_approaches")


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="running")
    records_seen: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_written: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text)
    request_params: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    source: Mapped["DataSource"] = relationship(back_populates="ingestion_runs")
    validations: Mapped[list["ValidationResult"]] = relationship(back_populates="ingestion_run")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingestion_run_id: Mapped[int] = mapped_column(ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_key: Mapped[str] = mapped_column(String(100), nullable=False)
    check_name: Mapped[str] = mapped_column(String(100), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    message: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    ingestion_run: Mapped["IngestionRun"] = relationship(back_populates="validations")

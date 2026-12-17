"""Transactional persistence for typed NASA/JPL SBDB and CAD responses."""
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import (
    CloseApproach,
    DataSource,
    IngestionRun,
    NEOObject,
    OrbitalSolution,
    ValidationResult,
)
from ..models.cad import CADResponse
from ..models.sbdb import SBDBResponse

_SOURCES = {
    "sbdb": ("jpl-sbdb", "NASA/JPL Small-Body Database API", "https://ssd-api.jpl.nasa.gov/doc/sbdb.html"),
    "cad": ("jpl-cad", "NASA/JPL Close Approach Data API", "https://ssd-api.jpl.nasa.gov/doc/cad.html"),
}

def _start_run(session: Session, kind: str, params: dict[str, Any]) -> IngestionRun:
    key, name, url = _SOURCES[kind]
    source = session.scalar(select(DataSource).where(DataSource.source_key == key))
    if source is None:
        source = DataSource(source_key=key, name=name, documentation_url=url)
        session.add(source)
        session.flush()
    run = IngestionRun(source_id=source.id, started_at=datetime.now(UTC), status="running", request_params=params)
    session.add(run)
    session.flush()
    return run

def _record_failure(session: Session, kind: str, params: dict[str, Any], error: Exception) -> None:
    failed = _start_run(session, kind, params)
    failed.status = "failed"
    failed.error_summary = str(error)[:1000]
    failed.finished_at = datetime.now(UTC)
    session.commit()


def _save_approach(session: Session, obj: NEOObject, raw: dict[str, Any], date: str | None,
                   body: str, version: str, fetched_at: datetime) -> None:
    if not date:
        return
    orbit_id = raw.get("orbit_id")
    row = session.scalar(select(CloseApproach).where(
        CloseApproach.object_id == obj.id, CloseApproach.approach_date == date,
        CloseApproach.body == body, CloseApproach.orbit_id == orbit_id))
    if row is None:
        row = CloseApproach(object_id=obj.id, approach_date=date, body=body,
                            orbit_id=orbit_id, fetched_at=fetched_at, raw_payload=raw)
        session.add(row)
    row.distance_au = raw.get("dist")
    row.distance_min_au = raw.get("dist_min")
    row.distance_max_au = raw.get("dist_max")
    row.relative_velocity_km_s = raw.get("v_rel")
    row.v_infinity_km_s = raw.get("v_inf")
    row.time_uncertainty_text = raw.get("sigma_tf") or raw.get("t_sigma_f")
    row.source_version = version
    row.raw_payload = raw
    row.fetched_at = fetched_at

def ingest_sbdb_response(session: Session, response: SBDBResponse) -> IngestionRun:
    """Upsert one SBDB object by SPK-ID, including orbit and embedded CA rows."""
    run = _start_run(session, "sbdb", response.request_params)
    try:
        obj = response.object
        if obj is None or not obj.spkid:
            raise ValueError("SBDB response has no object with a stable SPK-ID")
        now = response.request_timestamp or datetime.now(UTC)
        record = session.scalar(select(NEOObject).where(NEOObject.spkid == str(obj.spkid)))
        if record is None:
            record = NEOObject(spkid=str(obj.spkid), fetched_at=now, raw_payload={})
            session.add(record)
            session.flush()
        physical = obj.phys_par
        record.primary_designation = obj.pdes
        record.name = obj.name or obj.fullname
        record.is_neo, record.is_pha, record.object_type = obj.neo, obj.pha, obj.dtype
        record.absolute_magnitude_h = physical.h if physical else None
        record.diameter_km = physical.diam if physical else None
        record.diameter_uncertainty_km = physical.diam_sigma if physical else None
        record.raw_payload = response.model_dump(mode="json")
        record.source_version, record.fetched_at = response.api_version, now
        orbit = obj.orbit
        if orbit is not None:
            existing = session.scalar(select(OrbitalSolution).where(
                OrbitalSolution.object_id == record.id,
                OrbitalSolution.source_version == response.api_version,
                OrbitalSolution.epoch_jd == orbit.epoch))
            if existing is None:
                existing = OrbitalSolution(object_id=record.id, source_version=response.api_version,
                    epoch_jd=orbit.epoch, fetched_at=now, raw_payload={})
                session.add(existing)
            existing.semi_major_axis_au, existing.eccentricity = orbit.a, orbit.e
            existing.inclination_deg = orbit.i
            existing.longitude_ascending_node_deg = orbit.om
            existing.argument_perihelion_deg, existing.mean_anomaly_deg = orbit.w, orbit.ma
            existing.perihelion_distance_au, existing.orbital_period_days = orbit.q, orbit.per
            existing.moid_au, existing.orbit_class = orbit.moid, orbit.class_
            existing.raw_payload, existing.fetched_at = orbit.model_dump(mode="json"), now
        for ca in obj.close_approach:
            _save_approach(session, record, ca.model_dump(mode="json"), ca.cd,
                           ca.body or "Earth", response.api_version, now)
        run.records_seen = run.records_written = 1
        run.status, run.finished_at = "succeeded", datetime.now(UTC)
        session.commit()
        return run
    except Exception as exc:
        session.rollback()
        _record_failure(session, "sbdb", response.request_params, exc)
        raise

def ingest_cad_response(session: Session, response: CADResponse) -> IngestionRun:
    """Upsert CAD rows linked to known SBDB designations; warn on unmatched rows."""
    run = _start_run(session, "cad", response.request_params)
    try:
        written = 0
        for ca in response.close_approaches:
            run.records_seen += 1
            if not ca.des or not ca.cd:
                session.add(ValidationResult(ingestion_run_id=run.id, entity_type="close_approach",
                    entity_key=ca.des or "unknown", check_name="required_identity", passed=False,
                    severity="warning", message="CAD row is missing designation or date"))
                continue
            obj = session.scalar(select(NEOObject).where(NEOObject.primary_designation == ca.des))
            if obj is None:
                session.add(ValidationResult(ingestion_run_id=run.id, entity_type="close_approach",
                    entity_key=ca.des, check_name="known_object", passed=False, severity="warning",
                    message="No matching SBDB object; row was not linked"))
                continue
            _save_approach(session, obj, ca.model_dump(mode="json"), ca.cd,
                           ca.body or "Earth", response.api_version, response.request_timestamp)
            written += 1
        run.records_written = written
        run.status, run.finished_at = "succeeded", datetime.now(UTC)
        session.commit()
        return run
    except Exception as exc:
        session.rollback()
        _record_failure(session, "cad", response.request_params, exc)
        raise

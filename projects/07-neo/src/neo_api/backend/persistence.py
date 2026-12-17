"""Database-backed read and explicitly authorized ingestion endpoints."""
import hmac
import os
from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from ..client import CADClient, NEOAPIError, SBDBClient
from ..db.models import CloseApproach, IngestionRun, NEOObject, OrbitalSolution
from ..db.session import build_session_factory
from ..ingestion.service import ingest_cad_response, ingest_sbdb_response
from ..models.cad import CADRequest
from ..models.sbdb import SBDBRequest

router = APIRouter(prefix="/api/v1", tags=["database"])


@lru_cache(maxsize=4)
def _session_factory(database_url: str):
    return build_session_factory(database_url)


def get_db() -> Iterator[Session]:
    database_url = os.getenv("NEO_DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    session = _session_factory(database_url)()
    try:
        yield session
    finally:
        session.close()


def require_ingest_token(x_ingest_token: str | None = Header(default=None)) -> None:
    expected = os.getenv("NEO_INGEST_TOKEN")
    if not expected:
        raise HTTPException(status_code=503, detail="Ingestion is disabled: NEO_INGEST_TOKEN is not configured")
    if not x_ingest_token or not hmac.compare_digest(x_ingest_token, expected):
        raise HTTPException(status_code=401, detail="Invalid ingestion authorization")


def _run_payload(run: IngestionRun) -> dict[str, Any]:
    return {
        "id": run.id, "source_id": run.source_id, "status": run.status,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "records_seen": run.records_seen, "records_written": run.records_written,
        "error_summary": run.error_summary, "request_params": run.request_params,
    }


@router.post("/ingestion/sbdb/{designation}", dependencies=[Depends(require_ingest_token)])
def ingest_object(designation: str, session: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        request = SBDBRequest(sstr=designation, phys_par=True, ca=True)
        with SBDBClient() as client:
            response = client.query(request)
        return _run_payload(ingest_sbdb_response(session, response))
    except NEOAPIError as exc:
        raise HTTPException(status_code=502, detail={"code": "upstream_data_error", "message": exc.message}) from exc


@router.post("/ingestion/approaches", dependencies=[Depends(require_ingest_token)])
def ingest_approaches(
    date_min: str | None = None,
    date_max: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        request = CADRequest(body="Earth", date_min=date_min, date_max=date_max, limit=limit)
        with CADClient() as client:
            response = client.query(request)
        return _run_payload(ingest_cad_response(session, response))
    except NEOAPIError as exc:
        raise HTTPException(status_code=502, detail={"code": "upstream_data_error", "message": exc.message}) from exc


@router.get("/database/objects")
def list_objects(
    limit: int = Query(default=50, ge=1, le=500),
    session: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    records = session.scalars(select(NEOObject).order_by(desc(NEOObject.fetched_at)).limit(limit)).all()
    return [{
        "spkid": row.spkid, "designation": row.primary_designation, "name": row.name,
        "is_neo": row.is_neo, "is_pha": row.is_pha, "orbit_class": (
            max(row.orbital_solutions, key=lambda item: item.fetched_at).orbit_class
            if row.orbital_solutions else None
        ),
        "source_version": row.source_version, "fetched_at": row.fetched_at.isoformat(),
    } for row in records]


@router.get("/database/approaches")
def list_stored_approaches(
    designation: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    statement = select(CloseApproach, NEOObject).join(NEOObject).order_by(
        CloseApproach.approach_date
    ).limit(limit)
    if designation:
        statement = statement.where(NEOObject.primary_designation == designation)
    return [{
        "designation": obj.primary_designation, "spkid": obj.spkid,
        "date": row.approach_date, "body": row.body, "distance_au": row.distance_au,
        "distance_min_au": row.distance_min_au, "distance_max_au": row.distance_max_au,
        "relative_velocity_km_s": row.relative_velocity_km_s,
        "time_uncertainty": row.time_uncertainty_text,
        "source_version": row.source_version, "fetched_at": row.fetched_at.isoformat(),
    } for row, obj in session.execute(statement).all()]


@router.get("/database/ingestion-runs")
def list_ingestion_runs(
    limit: int = Query(default=50, ge=1, le=500),
    session: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    runs = session.scalars(select(IngestionRun).order_by(desc(IngestionRun.started_at)).limit(limit)).all()
    return [_run_payload(run) for run in runs]


@router.get("/database/objects/search")
def search_objects(
    q: str | None = Query(default=None, max_length=120),
    orbit_class: str | None = Query(default=None, max_length=40),
    is_neo: bool | None = None,
    is_pha: bool | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1000000),
    sort_by: str = Query(default="fetched_at", pattern="^(fetched_at|designation|name|spkid)$"),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    """Search persisted objects with bounded, deterministic pagination."""
    statement = select(NEOObject)
    count_statement = select(func.count(NEOObject.id))
    if q and q.strip():
        term = f"%{q.strip()}%"
        predicate = or_(
            NEOObject.primary_designation.ilike(term),
            NEOObject.name.ilike(term),
            NEOObject.spkid.ilike(term),
        )
        statement = statement.where(predicate)
        count_statement = count_statement.where(predicate)
    if orbit_class:
        statement = statement.where(
            NEOObject.orbital_solutions.any(OrbitalSolution.orbit_class == orbit_class)
        )
        count_statement = count_statement.where(
            NEOObject.orbital_solutions.any(OrbitalSolution.orbit_class == orbit_class)
        )
    if is_neo is not None:
        statement = statement.where(NEOObject.is_neo.is_(is_neo))
        count_statement = count_statement.where(NEOObject.is_neo.is_(is_neo))
    if is_pha is not None:
        statement = statement.where(NEOObject.is_pha.is_(is_pha))
        count_statement = count_statement.where(NEOObject.is_pha.is_(is_pha))
    sort_columns = {
        "fetched_at": NEOObject.fetched_at,
        "designation": NEOObject.primary_designation,
        "name": NEOObject.name,
        "spkid": NEOObject.spkid,
    }
    sort_column = sort_columns[sort_by]
    ordering = asc(sort_column) if order == "asc" else desc(sort_column)
    total = session.scalar(count_statement) or 0
    records = session.scalars(
        statement.order_by(ordering, NEOObject.spkid.asc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [{
            "spkid": row.spkid, "designation": row.primary_designation, "name": row.name,
            "is_neo": row.is_neo, "is_pha": row.is_pha, "orbit_class": (
                max(row.orbital_solutions, key=lambda item: item.fetched_at).orbit_class
                if row.orbital_solutions else None
            ),
            "source_version": row.source_version, "fetched_at": row.fetched_at.isoformat(),
        } for row in records],
        "total": total, "limit": limit, "offset": offset,
    }


@router.get("/database/approaches/search")
def search_stored_approaches(
    q: str | None = Query(default=None, max_length=120),
    designation: str | None = Query(default=None, max_length=80),
    body: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1000000),
    sort_by: str = Query(default="date", pattern="^(date|distance|velocity)$"),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    """Search persisted close approaches with bounded pagination."""
    statement = select(CloseApproach, NEOObject).join(NEOObject)
    count_statement = select(func.count(CloseApproach.id)).join(NEOObject)
    if designation:
        statement = statement.where(NEOObject.primary_designation == designation)
        count_statement = count_statement.where(NEOObject.primary_designation == designation)
    if body:
        statement = statement.where(CloseApproach.body.ilike(f"%{body.strip()}%"))
        count_statement = count_statement.where(CloseApproach.body.ilike(f"%{body.strip()}%"))
    if q and q.strip():
        term = f"%{q.strip()}%"
        predicate = or_(
            NEOObject.primary_designation.ilike(term),
            NEOObject.name.ilike(term),
            NEOObject.spkid.ilike(term),
            CloseApproach.body.ilike(term),
        )
        statement = statement.where(predicate)
        count_statement = count_statement.where(predicate)
    sort_columns = {
        "date": CloseApproach.approach_date,
        "distance": CloseApproach.distance_au,
        "velocity": CloseApproach.relative_velocity_km_s,
    }
    sort_column = sort_columns[sort_by]
    ordering = asc(sort_column) if order == "asc" else desc(sort_column)
    total = session.scalar(count_statement) or 0
    records = session.execute(
        statement.order_by(ordering, CloseApproach.id.asc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [{
            "designation": obj.primary_designation, "spkid": obj.spkid,
            "date": row.approach_date, "body": row.body, "distance_au": row.distance_au,
            "distance_min_au": row.distance_min_au, "distance_max_au": row.distance_max_au,
            "relative_velocity_km_s": row.relative_velocity_km_s,
            "time_uncertainty": row.time_uncertainty_text,
            "source_version": row.source_version, "fetched_at": row.fetched_at.isoformat(),
        } for row, obj in records],
        "total": total, "limit": limit, "offset": offset,
    }

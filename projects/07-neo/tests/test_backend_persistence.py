"""Offline tests for database-backed API reads, filters and pagination."""
from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from neo_api.backend.app import app
from neo_api.backend.persistence import get_db
from neo_api.db import models  # noqa: F401
from neo_api.db.base import Base
from neo_api.db.models import CloseApproach, DataSource, IngestionRun, NEOObject, OrbitalSolution

client = TestClient(app)


@pytest.fixture
def database_override():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.mark.offline
def test_database_objects_include_source_provenance(database_override):
    with Session(database_override) as session:
        session.add(NEOObject(spkid="2000433", primary_designation="433", name="Eros",
            fetched_at=datetime.now(UTC), source_version="1.0", raw_payload={"source": "fixture"}))
        session.commit()
    response = client.get("/api/v1/database/objects")
    assert response.status_code == 200
    assert response.json()[0]["spkid"] == "2000433"
    assert response.json()[0]["source_version"] == "1.0"


@pytest.mark.offline
def test_ingestion_requires_configured_token(database_override, monkeypatch):
    monkeypatch.setenv("NEO_INGEST_TOKEN", "test-secret-token")
    response = client.post("/api/v1/ingestion/sbdb/433", headers={"x-ingest-token": "incorrect"})
    assert response.status_code == 401


@pytest.mark.offline
def test_database_approaches_preserve_measurements_and_provenance(database_override):
    now = datetime.now(UTC)
    with Session(database_override) as session:
        obj = NEOObject(spkid="2000433", primary_designation="433", fetched_at=now,
            source_version="sbdb-v1", raw_payload={})
        session.add(obj)
        session.flush()
        session.add(CloseApproach(object_id=obj.id, approach_date="2027-Jan-01 00:00",
            body="Earth", distance_au=0.1, distance_min_au=0.09, distance_max_au=0.11,
            relative_velocity_km_s=12.5, source_version="cad-v1", fetched_at=now, raw_payload={}))
        session.commit()
    response = client.get("/api/v1/database/approaches?designation=433")
    assert response.status_code == 200
    row = response.json()[0]
    assert row["distance_au"] == 0.1
    assert row["relative_velocity_km_s"] == 12.5
    assert row["source_version"] == "cad-v1"


@pytest.mark.offline
def test_database_ingestion_history_is_readable(database_override):
    now = datetime.now(UTC)
    with Session(database_override) as session:
        source = DataSource(source_key="jpl-sbdb", name="JPL SBDB",
            documentation_url="https://ssd-api.jpl.nasa.gov/doc/sbdb.html")
        session.add(source)
        session.flush()
        session.add(IngestionRun(source_id=source.id, started_at=now, finished_at=now,
            status="succeeded", records_seen=1, records_written=1, request_params={"sstr": "433"}))
        session.commit()
    response = client.get("/api/v1/database/ingestion-runs")
    assert response.status_code == 200
    assert response.json()[0]["status"] == "succeeded"
    assert response.json()[0]["records_written"] == 1


@pytest.mark.offline
def test_ingestion_is_disabled_without_token(database_override, monkeypatch):
    monkeypatch.delenv("NEO_INGEST_TOKEN", raising=False)
    response = client.post("/api/v1/ingestion/sbdb/433")
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


@pytest.mark.offline
def test_object_search_filters_and_paginates(database_override):
    now = datetime.now(UTC)
    with Session(database_override) as session:
        for index, (spkid, designation, name, is_neo, orbit_class) in enumerate([
            ("2000433", "433", "Eros", True, "AMO"),
            ("20099942", "99942", "Apophis", True, "ATE"),
            ("21000001", "100001", "Ceres", False, "MBA"),
        ]):
            obj = NEOObject(spkid=spkid, primary_designation=designation, name=name,
                is_neo=is_neo, is_pha=index == 1, fetched_at=now, source_version="fixture", raw_payload={})
            session.add(obj)
            session.flush()
            session.add(OrbitalSolution(object_id=obj.id, orbit_class=orbit_class,
                source_version="fixture", fetched_at=now, raw_payload={}))
        session.commit()
    response = client.get("/api/v1/database/objects/search?q=eros&is_neo=true&limit=1&offset=0")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1 and payload["limit"] == 1 and payload["offset"] == 0
    assert payload["items"][0]["name"] == "Eros"
    page = client.get("/api/v1/database/objects/search?is_neo=true&sort_by=designation&order=asc&limit=1&offset=1")
    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert len(page.json()["items"]) == 1
    assert page.json()["items"][0]["designation"] == "99942"


@pytest.mark.offline
def test_approach_search_filters_sorts_and_paginates(database_override):
    now = datetime.now(UTC)
    with Session(database_override) as session:
        obj = NEOObject(spkid="2000433", primary_designation="433", name="Eros",
            fetched_at=now, source_version="fixture", raw_payload={})
        session.add(obj)
        session.flush()
        for date, distance, body in [
            ("2027-Jan-01", 0.2, "Earth"), ("2027-Feb-01", 0.1, "Earth"),
            ("2027-Mar-01", 0.3, "Mars"),
        ]:
            session.add(CloseApproach(object_id=obj.id, approach_date=date, body=body,
                distance_au=distance, fetched_at=now, source_version="fixture", raw_payload={}))
        session.commit()
    response = client.get("/api/v1/database/approaches/search?body=earth&sort_by=distance&order=asc&limit=1")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["items"][0]["distance_au"] == 0.1
    assert payload["limit"] == 1
    assert client.get("/api/v1/database/objects/search?limit=0").status_code == 422
    assert client.get("/api/v1/database/approaches/search?sort_by=drop-table").status_code == 422

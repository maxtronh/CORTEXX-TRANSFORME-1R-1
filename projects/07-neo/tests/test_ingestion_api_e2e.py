"""Offline route-to-database-to-read integration tests for Project 07."""

from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from neo_api.backend import persistence
from neo_api.backend.app import app
from neo_api.backend.persistence import get_db
from neo_api.db import models  # noqa: F401
from neo_api.db.base import Base
from neo_api.db.models import CloseApproach, IngestionRun, NEOObject, OrbitalSolution
from neo_api.models.cad import CADResponse
from neo_api.models.sbdb import SBDBResponse

client = TestClient(app)
TEST_TOKEN = "project-07-offline-test-token"


@pytest.fixture
def integration_database():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override
    try:
        yield engine
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


@pytest.mark.offline
def test_mocked_jpl_ingestion_flows_through_database_and_read_api(
    integration_database, monkeypatch
):
    """Exercise both ingestion routes and the exact endpoints consumed by the UI."""
    monkeypatch.setenv("NEO_INGEST_TOKEN", TEST_TOKEN)
    now = datetime.now(UTC)
    sbdb_response = SBDBResponse.model_validate({
        "signature": {"version": "sbdb-fixture-1"},
        "object": {
            "spkid": "2000433",
            "pdes": "433",
            "name": "Eros",
            "neo": True,
            "orbit": {
                "epoch": 2460000.5, "a": 1.46, "e": 0.22,
                "i": 10.8, "moid": 0.15, "class": "AMO",
            },
            "phys_par": {"h": 10.3, "diameter": 16.8},
            "close_approach": [{
                "des": "433", "cd": "2027-Jan-01 00:00",
                "dist": 0.1, "dist_min": 0.09, "dist_max": 0.11,
                "v_rel": 12.5, "body": "Earth", "sigma_tf": "00:01",
            }],
        },
        "request_timestamp": now.isoformat(),
        "request_params": {"sstr": "433", "fixture": True},
    })
    cad_response = CADResponse.model_validate({
        "signature": {"version": "cad-fixture-2"},
        "fields": ["des", "cd", "dist", "dist_min", "dist_max", "v_rel", "t_sigma_f", "body"],
        "data": [
            ["433", "2027-Feb-01 00:00", 0.2, 0.19, 0.21, 13.0, "00:02", "Earth"],
            ["999", "2027-Feb-02 00:00", 0.3, 0.29, 0.31, 14.0, "00:03", "Earth"],
        ],
        "request_timestamp": now.isoformat(),
        "request_params": {"body": "Earth", "fixture": True},
    })

    class FakeSBDBClient:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def query(self, _request):
            return sbdb_response

    class FakeCADClient:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def query(self, _request):
            return cad_response

    monkeypatch.setattr(persistence, "SBDBClient", FakeSBDBClient)
    monkeypatch.setattr(persistence, "CADClient", FakeCADClient)
    headers = {"x-ingest-token": TEST_TOKEN}

    sbdb_ingest = client.post("/api/v1/ingestion/sbdb/433", headers=headers)
    assert sbdb_ingest.status_code == 200, sbdb_ingest.text
    assert sbdb_ingest.json()["status"] == "succeeded"
    assert sbdb_ingest.json()["records_written"] == 1

    cad_ingest = client.post(
        "/api/v1/ingestion/approaches?date-min=2027-01-01&limit=10",
        headers=headers,
    )
    assert cad_ingest.status_code == 200, cad_ingest.text
    assert cad_ingest.json()["status"] == "succeeded"
    assert cad_ingest.json()["records_seen"] == 2
    assert cad_ingest.json()["records_written"] == 1

    objects = client.get("/api/v1/database/objects?limit=10")
    assert objects.status_code == 200
    assert objects.json()[0]["spkid"] == "2000433"
    assert objects.json()[0]["designation"] == "433"
    assert objects.json()[0]["source_version"] == "sbdb-fixture-1"
    assert objects.json()[0]["orbit_class"] == "AMO"

    approaches = client.get("/api/v1/database/approaches?designation=433&limit=10")
    assert approaches.status_code == 200
    rows = approaches.json()
    assert len(rows) == 2  # SBDB-embedded record plus CAD record
    cad_row = next(row for row in rows if row["source_version"] == "cad-fixture-2")
    assert cad_row["distance_au"] == 0.2
    assert cad_row["distance_min_au"] == 0.19
    assert cad_row["distance_max_au"] == 0.21
    assert cad_row["relative_velocity_km_s"] == 13.0
    assert cad_row["time_uncertainty"] == "00:02"

    history = client.get("/api/v1/database/ingestion-runs?limit=10")
    assert history.status_code == 200
    runs = history.json()
    assert {run["status"] for run in runs} == {"succeeded"}
    assert len(runs) == 2

    with Session(integration_database) as session:
        assert len(session.scalars(select(NEOObject)).all()) == 1
        assert len(session.scalars(select(OrbitalSolution)).all()) == 1
        assert len(session.scalars(select(CloseApproach)).all()) == 2
        assert len(session.scalars(select(IngestionRun)).all()) == 2

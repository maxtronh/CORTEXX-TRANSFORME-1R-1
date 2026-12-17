"""Offline tests for database-backed API reads and ingestion authorization."""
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
from neo_api.db.base import Base
from neo_api.db import models  # noqa: F401
from neo_api.db.models import NEOObject

client = TestClient(app)


@pytest.fixture
def database_override():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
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
        session.add(NEOObject(
            spkid="2000433", primary_designation="433", name="Eros",
            fetched_at=datetime.now(UTC), source_version="1.0",
            raw_payload={"source": "fixture"},
        ))
        session.commit()

    response = client.get("/api/v1/database/objects")
    assert response.status_code == 200
    assert response.json()[0]["spkid"] == "2000433"
    assert response.json()[0]["source_version"] == "1.0"


@pytest.mark.offline
def test_ingestion_requires_configured_token(database_override, monkeypatch):
    monkeypatch.setenv("NEO_INGEST_TOKEN", "test-secret-token")
    response = client.post(
        "/api/v1/ingestion/sbdb/433",
        headers={"x-ingest-token": "incorrect"},
    )
    assert response.status_code == 401

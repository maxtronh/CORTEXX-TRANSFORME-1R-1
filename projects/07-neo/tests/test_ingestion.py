"""Offline contract tests for idempotent JPL persistence."""

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from neo_api.db import models  # noqa: F401
from neo_api.db.base import Base
from neo_api.db.models import CloseApproach, IngestionRun, NEOObject
from neo_api.ingestion.service import ingest_cad_response, ingest_sbdb_response
from neo_api.models.cad import CADResponse
from neo_api.models.sbdb import SBDBResponse


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()

@pytest.mark.offline
def test_sbdb_upsert_is_idempotent(db_session):
    response = SBDBResponse.model_validate({"signature": {"version": "1"}, "object": {
        "spkid": "2000433", "pdes": "433", "name": "Eros", "neo": True,
        "orbit": {"epoch": 2460000.5, "a": 1.46, "e": 0.22},
        "phys_par": {"h": 10.3, "diameter": 16.8}}})
    ingest_sbdb_response(db_session, response)
    ingest_sbdb_response(db_session, response)
    assert len(db_session.scalars(select(NEOObject)).all()) == 1

@pytest.mark.offline
def test_cad_rows_only_link_to_known_designations(db_session):
    sbdb = SBDBResponse.model_validate({"object": {"spkid": "2000433", "pdes": "433"}})
    ingest_sbdb_response(db_session, sbdb)
    cad = CADResponse.model_validate({"fields": ["des", "cd", "dist", "body"],
        "data": [["433", "2027-Jan-01 00:00", "0.1", "Earth"],
                 ["999", "2027-Jan-02 00:00", "0.2", "Earth"]]})
    run = ingest_cad_response(db_session, cad)
    assert run.records_seen == 2 and run.records_written == 1
    assert len(db_session.scalars(select(CloseApproach)).all()) == 1


@pytest.mark.offline
def test_failed_sbdb_ingestion_is_recorded(db_session):
    response = SBDBResponse.model_validate({"object": {}})
    with pytest.raises(ValueError, match="stable SPK-ID"):
        ingest_sbdb_response(db_session, response)

    failed = db_session.scalars(select(IngestionRun)).all()
    assert len(failed) == 1
    assert failed[0].status == "failed"
    assert "stable SPK-ID" in failed[0].error_summary
    assert failed[0].finished_at is not None

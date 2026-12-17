"""Offline contract tests for the SQLAlchemy persistence schema."""

import pytest

pytest.importorskip("sqlalchemy")

from neo_api.db.base import Base  # noqa: E402
from neo_api.db import models  # noqa: E402,F401 - registers mapped tables


@pytest.mark.offline
def test_expected_scientific_and_provenance_tables_are_registered():
    assert set(Base.metadata.tables) == {
        "data_sources",
        "neo_objects",
        "orbital_solutions",
        "close_approaches",
        "ingestion_runs",
        "validation_results",
    }


@pytest.mark.offline
def test_object_identity_uses_spkid_as_unique_key():
    table = Base.metadata.tables["neo_objects"]
    assert table.c.spkid.unique is True
    assert table.c.spkid.nullable is False


@pytest.mark.offline
def test_orbital_solution_keeps_source_epoch_and_raw_payload():
    table = Base.metadata.tables["orbital_solutions"]
    assert "epoch_jd" in table.c
    assert "source_version" in table.c
    assert "raw_payload" in table.c

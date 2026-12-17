"""Offline tests for the JPL query export normalizer."""
import pytest

pytest.importorskip("httpx")

from neo_api.ml.jpl_dataset import API_FIELDS, normalize_page


@pytest.mark.offline
def test_normalize_page_maps_fields_and_preserves_provenance():
    record = ["2000433", "433", "433 Eros", "Amor", "Y", "N", "0.15",
              "2459000.5", "0.22", "1.46", "1.13", "10.8", "304.3",
              "178.8", "178.7", "643.2", "10.3", "16.8"]
    rows = normalize_page(list(API_FIELDS), [record], "2026-12-18T00:00:00+00:00", "1.0")
    assert rows[0]["spkid"] == "2000433"
    assert rows[0]["orbit_class"] == "Amor"
    assert rows[0]["semi_major_axis_au"] == 1.46
    assert rows[0]["source_version"] == "1.0"
    assert rows[0]["source_url"].startswith("https://ssd-api.jpl.nasa.gov/")


@pytest.mark.offline
def test_normalize_page_keeps_missing_measurements_blank():
    record = ["2000433", "433", "433 Eros", "Amor", "Y", "N", None,
              "2459000.5", "0.22", "1.46", "1.13", "10.8", "304.3",
              "178.8", "178.7", "643.2", "10.3", None]
    rows = normalize_page(list(API_FIELDS), [record], "2026-12-18T00:00:00+00:00", "1.0")
    assert rows[0]["moid_au"] is None
    assert rows[0]["diameter_km"] is None


@pytest.mark.offline
def test_normalize_page_rejects_incomplete_jpl_response():
    with pytest.raises(ValueError, match="omitted requested fields"):
        normalize_page(["spkid"], [["2000433"]], "now", "1.0")

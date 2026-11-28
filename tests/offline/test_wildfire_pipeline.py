"""Offline integration tests for the Project 01 Wildfire FIRMS pipeline.

Every fixture is synthetic. No network access is permitted: the offline purity
test replaces ``httpx.Client.get`` with a failing stub.
"""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import respx

import pipeline
from shared.data_ingestion.connectors.firms_connector import FIRESMODISVIIRSConnector
from shared.data_ingestion.connectors.http_connector import HTTPConnector
from shared.data_ingestion.exceptions import (
    DataConfigError,
    DataFetchError,
    DataParseError,
)

FIXTURES = Path(__file__).parent / "fixtures" / "wildfire"
MODIS_HEADER = [
    "latitude",
    "longitude",
    "brightness",
    "scan",
    "track",
    "acq_date",
    "acq_time",
    "satellite",
    "instrument",
    "confidence",
    "version",
    "bright_t31",
    "frp",
    "daynight",
]


def _fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_fixture(
    tmp_path: Path,
    name: str,
    *,
    synthetic: bool = True,
    source_label: str = "test fixture",
) -> dict:
    return pipeline.WildfirePipeline(output_dir=tmp_path).run_from_file(
        FIXTURES / name,
        synthetic=synthetic,
        source_label=source_label,
    )


def _validation_issues(tmp_path: Path) -> list[dict]:
    report = _load_json(tmp_path / "validation_report.json")
    return [issue for record in report["records"] for issue in record["issues"]]


def test_connector_parses_modis_header_and_five_detections():
    result = FIRESMODISVIIRSConnector().parse_csv(
        _fixture_text("synthetic_firms.csv")
    )

    assert result["record_count"] == 5
    assert result["header"] == MODIS_HEADER
    assert result["format"] == "csv"
    assert result["source"] == "FIRMS"
    assert result["synthetic"] is True

    first = result["records"][0]
    assert first["latitude"] == "39.47"
    assert first["longitude"] == "-0.38"
    assert first["brightness"] == "331.2"
    assert first["acq_time"] == "1"


def test_parse_csv_skips_banners_blank_lines_and_strips_whitespace():
    text = (
        "# SYNTHETIC fixture for whitespace handling\n"
        "\n"
        " latitude , longitude , brightness , acq_date , acq_time , "
        "confidence , daynight \n"
        " 38.12 , -122.45 , 331.2 , 2025-06-06 , 1 , 85 , D \n"
        "\n"
        "# trailing banner\n"
    )

    result = FIRESMODISVIIRSConnector().parse_csv(text)

    assert result["synthetic"] is True
    assert result["header"] == [
        "latitude",
        "longitude",
        "brightness",
        "acq_date",
        "acq_time",
        "confidence",
        "daynight",
    ]
    assert result["record_count"] == 1
    record = result["records"][0]
    assert record["latitude"] == "38.12"
    assert record["longitude"] == "-122.45"
    assert record["daynight"] == "D"
    assert all("#" not in str(value) for value in record.values())


def test_parse_csv_keeps_ragged_rows_for_validation():
    text = (
        "# SYNTHETIC ragged row\n"
        "latitude,longitude,brightness,acq_date,acq_time,confidence,daynight\n"
        "38.12,-122.45\n"
    )

    result = FIRESMODISVIIRSConnector().parse_csv(text)

    assert result["record_count"] == 1
    record = result["records"][0]
    assert record["latitude"] == "38.12"
    assert record["longitude"] == "-122.45"
    assert record["brightness"] is None
    assert record["confidence"] is None
    assert record["daynight"] is None


def test_validation_flags_out_of_range_and_missing_fields(tmp_path):
    report = _run_fixture(
        tmp_path,
        "synthetic_firms_invalid.csv",
        source_label="invalid fixture",
    )

    assert report["record_counts"] == {
        "retrieved": 5,
        "valid": 1,
        "invalid": 4,
        "output": 1,
    }

    issues = _validation_issues(tmp_path)
    pairs = {(issue["field"], issue["code"]) for issue in issues}
    assert ("latitude", "out_of_range") in pairs
    assert ("longitude", "out_of_range") in pairs
    assert ("confidence", "missing_required_field") in pairs
    assert ("acq_date", "invalid_date") in pairs

    validation = _load_json(tmp_path / "validation_report.json")
    assert validation["summary"] == {
        "total_records": 5,
        "valid_records": 1,
        "invalid_records": 4,
        "errors": 4,
        "warnings": 0,
    }


def test_empty_fixture_yields_zero_records_without_crashing(tmp_path):
    connector = FIRESMODISVIIRSConnector()
    parsed = connector.parse_csv(_fixture_text("synthetic_firms_empty.csv"))
    assert parsed["record_count"] == 0
    assert parsed["records"] == []

    report = _run_fixture(
        tmp_path,
        "synthetic_firms_empty.csv",
        source_label="empty fixture",
    )
    assert report["record_counts"] == {
        "retrieved": 0,
        "valid": 0,
        "invalid": 0,
        "output": 0,
    }
    for name in (
        "detections.json",
        "detections.csv",
        "validation_report.json",
        "pipeline_report.json",
    ):
        assert (tmp_path / name).is_file()

    exit_code = pipeline.main(
        [
            "--input",
            str(FIXTURES / "synthetic_firms_empty.csv"),
            "--output-dir",
            str(tmp_path / "cli-empty"),
            "--synthetic",
        ]
    )
    assert exit_code == 1


def test_malformed_fixture_raises_data_parse_error():
    connector = FIRESMODISVIIRSConnector()

    with pytest.raises(DataParseError):
        connector.parse_csv(_fixture_text("malformed_firms.csv"))

    with pytest.raises(DataParseError):
        connector.fetch_from_file(FIXTURES / "malformed_firms.csv")

    with pytest.raises(DataParseError):
        connector.parse_csv("# banner only, no header row\n\n")


def test_missing_file_raises_data_fetch_error(tmp_path):
    with pytest.raises(DataFetchError):
        FIRESMODISVIIRSConnector().fetch_from_file(tmp_path / "does-not-exist.csv")


def test_pipeline_end_to_end_writes_outputs_and_matching_counts(tmp_path):
    report = _run_fixture(
        tmp_path,
        "synthetic_firms.csv",
        source_label="synthetic FIRMS fixture",
    )

    assert report["record_counts"] == {
        "retrieved": 5,
        "valid": 5,
        "invalid": 0,
        "output": 5,
    }
    for name in (
        "detections.json",
        "detections.csv",
        "validation_report.json",
        "pipeline_report.json",
    ):
        path = tmp_path / name
        assert path.is_file()
        assert path.stat().st_size > 0

    detections_payload = _load_json(tmp_path / "detections.json")
    assert detections_payload["count"] == 5
    assert len(detections_payload["detections"]) == 5

    with (tmp_path / "detections.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5

    validation = _load_json(tmp_path / "validation_report.json")
    assert validation["summary"] == {
        "total_records": 5,
        "valid_records": 5,
        "invalid_records": 0,
        "errors": 0,
        "warnings": 0,
    }

    assert [stage["name"] for stage in report["stages"]] == [
        "retrieval",
        "validation",
        "processing",
        "output",
        "report",
    ]
    assert all(stage["status"] == "success" for stage in report["stages"])


def test_observed_at_is_utc_aware_and_round_trips(tmp_path):
    _run_fixture(tmp_path, "synthetic_firms.csv")
    detections = _load_json(tmp_path / "detections.json")["detections"]

    first = detections[0]
    assert first["acq_time"] == "1"
    assert first["acq_time_utc"] == "00:01:00"
    assert first["observed_at"] == "2025-06-06T00:01:00+00:00"

    parsed = datetime.fromisoformat(first["observed_at"])
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timedelta(0)
    assert parsed == datetime(2025, 6, 6, 0, 1, tzinfo=timezone.utc)

    expected_times = {
        "1": "00:01:00",
        "631": "06:31:00",
        "1425": "14:25:00",
        "905": "09:05:00",
        "1750": "17:50:00",
    }
    for detection in detections:
        assert detection["acq_time_utc"] == expected_times[detection["acq_time"]]
        parsed = datetime.fromisoformat(detection["observed_at"])
        assert parsed.tzinfo is not None
        assert parsed.utcoffset() == timedelta(0)
        assert datetime.fromisoformat(parsed.isoformat()) == parsed


def test_report_provenance_and_observation_labeling(tmp_path):
    report = _run_fixture(
        tmp_path,
        "synthetic_firms.csv",
        source_label="synthetic FIRMS fixture",
    )

    assert report["data_origin"] == "SYNTHETIC"
    assert report["source_label"] == "synthetic FIRMS fixture"
    assert report["analysis_type"] == "active_fire_detections"
    assert report["is_forecast"] is False
    assert report["provenance"]["connector"] == "FIRESMODISVIIRSConnector"
    assert report["provenance"]["source"] == "synthetic FIRMS fixture"
    assert report["provenance"]["synthetic"] is True
    assert report["provenance"]["retrieval_timestamp"]
    assert report["provenance"]["brightness_field"] == "brightness"
    assert report["disclaimer"].strip()
    assert report["limitations"]
    assert any("synthetic" in item.lower() for item in report["limitations"])


def test_offline_pipeline_makes_no_http_requests(tmp_path, monkeypatch):
    def _fail(*args, **kwargs):
        raise AssertionError("HTTP request attempted during offline pipeline run")

    monkeypatch.setattr(httpx.Client, "get", _fail)

    report = _run_fixture(tmp_path, "synthetic_firms.csv")
    assert report["record_counts"]["output"] == 5


@respx.mock
def test_http_connector_fetch_text_returns_raw_csv():
    route = respx.get("https://example.test/data").mock(
        return_value=httpx.Response(200, text="a,b\n1,2\n")
    )
    connector = HTTPConnector(source_name="test", base_url="https://example.test")
    try:
        text = connector.fetch_text(endpoint="data", accept="text/csv")
    finally:
        connector.close()

    assert text == "a,b\n1,2\n"
    assert route.called
    assert route.calls.last.request.headers["Accept"] == "text/csv"


@respx.mock
def test_http_connector_fetch_json_behavior_is_unchanged():
    respx.get("https://example.test/api").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    connector = HTTPConnector(source_name="test", base_url="https://example.test")
    try:
        assert connector.fetch(endpoint="api") == {"ok": True}
    finally:
        connector.close()


def test_firms_fetch_uses_text_path_and_marks_real_data(monkeypatch):
    real_csv = (
        "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,"
        "instrument,confidence,version,bright_t31,frp,daynight\n"
        "38.12,-122.45,331.2,1.1,1.0,2025-06-06,1,Terra,MODIS,85,6.1NRT,"
        "295.4,12.5,D\n"
    )
    connector = FIRESMODISVIIRSConnector(map_key="test-key")
    captured = {}

    def fake_fetch_text(**kwargs):
        captured.update(kwargs)
        return real_csv

    monkeypatch.setattr(connector._connector, "fetch_text", fake_fetch_text)

    result = connector.fetch(
        bbox=[-123.0, 38.0, -121.0, 40.0],
        source="MODIS_NRT",
        day_range=1,
    )

    assert result["record_count"] == 1
    assert result["synthetic"] is False
    assert captured["accept"] == "text/csv"
    assert captured["endpoint"] == (
        "csv/test-key/MODIS_NRT/"
        "-123.000000,38.000000,-121.000000,40.000000/1"
    )


def test_fetch_accepts_day_range_5(monkeypatch):
    real_csv = (
        "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,"
        "instrument,confidence,version,bright_t31,frp,daynight\n"
        "38.12,-122.45,331.2,1.1,1.0,2025-06-06,1,Terra,MODIS,85,6.1NRT,"
        "295.4,12.5,D\n"
    )
    connector = FIRESMODISVIIRSConnector(map_key="test-key")
    captured = {}

    def fake_fetch_text(**kwargs):
        captured.update(kwargs)
        return real_csv

    monkeypatch.setattr(connector._connector, "fetch_text", fake_fetch_text)

    result = connector.fetch(
        bbox=[-123.0, 38.0, -121.0, 40.0],
        source="MODIS_NRT",
        day_range=5,
    )

    assert result["record_count"] == 1
    assert result["synthetic"] is False
    assert captured["accept"] == "text/csv"
    assert captured["endpoint"].endswith("/5")


def test_fetch_rejects_day_range_0(monkeypatch):
    connector = FIRESMODISVIIRSConnector(map_key="test-key")

    def _fail(*args, **kwargs):
        raise AssertionError("network call attempted")

    monkeypatch.setattr(connector._connector, "fetch_text", _fail)

    with pytest.raises(ValueError, match=r"between 1 and 5"):
        connector.fetch(source="MODIS_NRT", day_range=0)


def test_fetch_rejects_day_range_6(monkeypatch):
    connector = FIRESMODISVIIRSConnector(map_key="test-key")

    def _fail(*args, **kwargs):
        raise AssertionError("network call attempted")

    monkeypatch.setattr(connector._connector, "fetch_text", _fail)

    with pytest.raises(ValueError, match=r"between 1 and 5"):
        connector.fetch(source="MODIS_NRT", day_range=6)


def test_fetch_rejects_day_range_10(monkeypatch):
    connector = FIRESMODISVIIRSConnector(map_key="test-key")

    def _fail(*args, **kwargs):
        raise AssertionError("network call attempted")

    monkeypatch.setattr(connector._connector, "fetch_text", _fail)

    with pytest.raises(ValueError, match=r"between 1 and 5"):
        connector.fetch(source="MODIS_NRT", day_range=10)


def test_fetch_without_map_key_raises_config_error_and_makes_no_request(monkeypatch):
    monkeypatch.delenv("FIRMS_MAP_KEY", raising=False)
    connector = FIRESMODISVIIRSConnector(map_key=None)

    def _fail(*args, **kwargs):
        raise AssertionError("network call attempted without a MAP_KEY")

    monkeypatch.setattr(httpx.Client, "get", _fail)

    with pytest.raises(DataConfigError) as excinfo:
        connector.fetch()

    message = str(excinfo.value)
    assert "FIRMS_MAP_KEY" in message
    assert "fetch_from_file" in message
    assert connector._connector._client is None


def test_fetch_bbox_requires_four_values():
    connector = FIRESMODISVIIRSConnector(map_key="test-key")

    with pytest.raises(ValueError, match=r"max_lat"):
        connector.fetch(bbox=[-123.0, 38.0, -121.0])


def test_parser_and_pipeline_are_header_driven_for_viirs(tmp_path):
    text = (
        "# SYNTHETIC VIIRS fixture\n"
        "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,"
        "instrument,confidence,version,bright_ti5,frp,daynight\n"
        "38.12,-122.45,330.5,1.0,1.0,2025-06-06,1,SNPP,VIIRS,h,2.0NRT,"
        "290.1,5.0,D\n"
    )

    parsed = FIRESMODISVIIRSConnector().parse_csv(text)
    assert parsed["header"][2] == "bright_ti4"
    assert parsed["record_count"] == 1

    report = pipeline.WildfirePipeline(output_dir=tmp_path).run_from_text(
        text,
        synthetic=True,
        source_label="viirs inline",
    )
    assert report["record_counts"] == {
        "retrieved": 1,
        "valid": 1,
        "invalid": 0,
        "output": 1,
    }

    detections = _load_json(tmp_path / "detections.json")["detections"]
    assert detections[0]["brightness"] == 330.5
    assert detections[0]["brightness_field"] == "bright_ti4"


def test_missing_brightness_column_is_warning_not_error(tmp_path):
    text = (
        "# SYNTHETIC fixture without a brightness column\n"
        "latitude,longitude,acq_date,acq_time,instrument,confidence,daynight\n"
        "38.12,-122.45,2025-06-06,1,MODIS,85,D\n"
    )

    report = pipeline.WildfirePipeline(output_dir=tmp_path).run_from_text(
        text,
        synthetic=True,
        source_label="no brightness",
    )

    assert report["record_counts"] == {
        "retrieved": 1,
        "valid": 1,
        "invalid": 0,
        "output": 1,
    }
    assert report["validation_summary"] == {"errors": 0, "warnings": 1}

    issues = _validation_issues(tmp_path)
    assert len(issues) == 1
    assert issues[0]["code"] == "missing_brightness_field"
    assert issues[0]["severity"] == "warning"


def test_unrecognized_confidence_is_warning_not_error(tmp_path):
    text = (
        "# SYNTHETIC fixture with an out-of-range MODIS confidence\n"
        "latitude,longitude,brightness,acq_date,acq_time,instrument,confidence,"
        "daynight\n"
        "38.12,-122.45,330.5,2025-06-06,1,MODIS,999,D\n"
    )

    report = pipeline.WildfirePipeline(output_dir=tmp_path).run_from_text(
        text,
        synthetic=True,
        source_label="bad confidence",
    )

    assert report["record_counts"] == {
        "retrieved": 1,
        "valid": 1,
        "invalid": 0,
        "output": 1,
    }
    assert report["validation_summary"] == {"errors": 0, "warnings": 1}

    issues = _validation_issues(tmp_path)
    assert issues[0]["code"] == "unrecognized_confidence"
    assert issues[0]["severity"] == "warning"


def test_non_finite_coordinates_are_rejected(tmp_path):
    text = (
        "# SYNTHETIC fixture with a non-finite latitude\n"
        "latitude,longitude,brightness,acq_date,acq_time,instrument,confidence,"
        "daynight\n"
        "nan,-122.45,330.5,2025-06-06,1,MODIS,85,D\n"
    )

    report = pipeline.WildfirePipeline(output_dir=tmp_path).run_from_text(
        text,
        synthetic=True,
        source_label="non-finite latitude",
    )

    assert report["record_counts"] == {
        "retrieved": 1,
        "valid": 0,
        "invalid": 1,
        "output": 0,
    }
    issues = _validation_issues(tmp_path)
    assert any(
        issue["code"] == "not_finite" and issue["field"] == "latitude"
        for issue in issues
    )


def test_acq_time_validation_accepts_hhmm_without_padding_and_rejects_bad_values(
    tmp_path,
):
    header = (
        "# SYNTHETIC acq_time fixture\n"
        "latitude,longitude,brightness,acq_date,acq_time,instrument,confidence,"
        "daynight\n"
    )

    good_text = header + "38.12,-122.45,330.5,2025-06-06,236,MODIS,85,D\n"
    good_report = pipeline.WildfirePipeline(output_dir=tmp_path / "good").run_from_text(
        good_text,
        synthetic=True,
        source_label="acq_time 236",
    )
    assert good_report["record_counts"]["valid"] == 1
    detection = _load_json(tmp_path / "good" / "detections.json")["detections"][0]
    assert detection["acq_time_utc"] == "02:36:00"
    assert detection["observed_at"] == "2025-06-06T02:36:00+00:00"

    bad_text = header + "38.12,-122.45,330.5,2025-06-06,2360,MODIS,85,D\n"
    bad_report = pipeline.WildfirePipeline(output_dir=tmp_path / "bad").run_from_text(
        bad_text,
        synthetic=True,
        source_label="acq_time 2360",
    )
    assert bad_report["record_counts"] == {
        "retrieved": 1,
        "valid": 0,
        "invalid": 1,
        "output": 0,
    }
    issues = _validation_issues(tmp_path / "bad")
    assert any(issue["code"] == "invalid_time" for issue in issues)

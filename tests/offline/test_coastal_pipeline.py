"""Offline integration tests for the Project 04 Coastal pipeline.

Every fixture is synthetic. No network access is permitted: Phase 1 has
no network fetch path at all (the connector's live-fetch stubs raise
``DataConfigError``), and the offline purity test also replaces
``httpx.Client.get`` with a failing stub, mirroring the wildfire tests.

The coastal pipeline module is loaded by file path under a unique name
because Project 01's tests import a top-level module also named
``pipeline``; loading by path keeps both test files green in one run.
"""

import csv
import importlib.util
import io
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "coastal_pipeline_under_test",
    REPO_ROOT / "projects" / "04-coastal" / "pipeline.py",
)
pipeline = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = pipeline
_spec.loader.exec_module(pipeline)

from shared.data_ingestion.exceptions import (
    DataConfigError,
    DataFetchError,
    DataParseError,
    DataValidationError,
)

ShorelineCSVConnector = pipeline.ShorelineCSVConnector

pytestmark = pytest.mark.offline

FIXTURES = Path(__file__).parent / "fixtures" / "coastal"
HEADER = [
    "transect_id",
    "observed_at",
    "latitude",
    "longitude",
    "sensor",
    "product",
    "product_version",
    "cross_shore_distance_m",
    "scene_id",
    "cloud_cover_pct",
    "confidence",
    "quality_flag",
    "uncertainty_m",
    "station_id",
]
TIDE_HEADER = [
    "station_id",
    "observed_at",
    "tide_height_m",
    "tide_datum",
    "product_version",
]


def _fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_main(
    tmp_path: Path,
    *,
    tide: bool = True,
    max_delta: float = 60.0,
    source_label: str = "synthetic fixture",
) -> dict:
    coastal = pipeline.CoastalPipeline(
        output_dir=tmp_path, max_tide_delta_minutes=max_delta
    )
    return coastal.run_from_file(
        FIXTURES / "synthetic_shoreline.csv",
        synthetic=True,
        source_label=source_label,
        tide_path=(FIXTURES / "synthetic_tide.csv" if tide else None),
        tide_source_label=("synthetic tide fixture" if tide else None),
    )


def _observations(tmp_path: Path) -> list[dict]:
    return _load_json(tmp_path / "observations.json")["observations"]


def _indicators(tmp_path: Path) -> list[dict]:
    return _load_json(tmp_path / "shoreline_change.json")["indicators"]


def _validation_issues(tmp_path: Path) -> list[dict]:
    report = _load_json(tmp_path / "validation_report.json")
    return [issue for record in report["records"] for issue in record["issues"]]


def test_connector_parses_header_and_seven_observations():
    result = ShorelineCSVConnector().parse_csv(
        _fixture_text("synthetic_shoreline.csv")
    )

    assert result["record_count"] == 7
    assert result["header"] == HEADER
    assert result["format"] == "csv"
    assert result["source"] == "ShorelineCSV"
    assert result["synthetic"] is True

    first = result["records"][0]
    assert first["transect_id"] == "OBX-T1"
    assert first["sensor"] == "Landsat8"
    assert first["cross_shore_distance_m"] == "10.0"
    # Values are preserved verbatim as strings at the connector layer.
    assert first["confidence"] == "high"


def test_connector_banner_forces_synthetic_even_when_false_passed():
    result = ShorelineCSVConnector().parse_csv(
        _fixture_text("synthetic_shoreline.csv"), synthetic=False
    )
    assert result["synthetic"] is True


def test_connector_undeclared_origin_fails_closed():
    text = (
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    with pytest.raises(DataValidationError):
        ShorelineCSVConnector().parse_csv(text)

    with pytest.raises(DataValidationError):
        pipeline.CoastalPipeline().run_from_text(
            text, synthetic=None, source_label="undeclared origin"
        )

    # An explicit flag (no banner) is honored and labels data REAL.
    result = ShorelineCSVConnector().parse_csv(text, synthetic=False)
    assert result["synthetic"] is False


def test_parse_csv_skips_banners_blank_lines_and_strips_whitespace():
    text = (
        "# SYNTHETIC fixture for whitespace handling\n"
        "\n"
        " transect_id , observed_at , latitude , longitude , sensor , "
        "product , product_version , cross_shore_distance_m \n"
        " OBX-T1 , 2020-01-15T15:30:00+00:00 , 35.85 , -75.48 , Landsat8 , "
        "Landsat , Collection2 , 10.0 \n"
        "\n"
        "# trailing banner\n"
    )

    result = ShorelineCSVConnector().parse_csv(text)

    assert result["synthetic"] is True
    assert result["record_count"] == 1
    record = result["records"][0]
    assert record["transect_id"] == "OBX-T1"
    assert record["sensor"] == "Landsat8"
    assert all("#" not in str(value) for value in record.values())


def test_malformed_fixture_raises_data_parse_error():
    connector = ShorelineCSVConnector()

    with pytest.raises(DataParseError):
        connector.parse_csv(_fixture_text("malformed_shoreline.csv"))

    with pytest.raises(DataParseError):
        connector.fetch_from_file(FIXTURES / "malformed_shoreline.csv")

    with pytest.raises(DataParseError):
        connector.parse_csv("# banner only, no header row\n\n", synthetic=True)


def test_missing_files_raise_data_fetch_error(tmp_path):
    connector = ShorelineCSVConnector()
    with pytest.raises(DataFetchError):
        connector.fetch_from_file(tmp_path / "does-not-exist.csv")
    with pytest.raises(DataFetchError):
        connector.fetch_tide_from_file(tmp_path / "does-not-exist-tide.csv")


def test_tide_connector_parses_with_same_banner_logic():
    result = ShorelineCSVConnector().parse_tide_csv(
        _fixture_text("synthetic_tide.csv")
    )

    assert result["record_count"] == 6
    assert result["header"] == TIDE_HEADER
    assert result["synthetic"] is True
    assert result["records"][0]["station_id"] == "DUCK_SYNTH"
    # Datum preserved verbatim at the connector layer.
    assert result["records"][0]["tide_datum"] == "MLLW (synthetic fixture)"


def test_validation_flags_ranges_tz_and_duplicates(tmp_path):
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_file(
        FIXTURES / "synthetic_shoreline_invalid.csv",
        synthetic=True,
        source_label="invalid fixture",
    )

    assert report["record_counts"] == {
        "retrieved": 6,
        "valid": 1,
        "invalid": 5,
        "output": 1,
        "change_indicators": 0,
    }

    issues = _validation_issues(tmp_path)
    pairs = {(issue["field"], issue["code"]) for issue in issues}
    assert ("latitude", "out_of_range") in pairs
    assert ("observed_at", "naive_timestamp") in pairs
    assert (None, "duplicate_record") in pairs
    assert ("uncertainty_m", "negative_value") in pairs
    assert ("cloud_cover_pct", "out_of_range") in pairs

    validation = _load_json(tmp_path / "validation_report.json")
    assert validation["summary"] == {
        "total_records": 6,
        "valid_records": 1,
        "invalid_records": 5,
        "errors": 5,
        "warnings": 0,
    }


def test_empty_fixture_yields_zero_records_without_crashing(tmp_path):
    connector = ShorelineCSVConnector()
    parsed = connector.parse_csv(_fixture_text("synthetic_shoreline_empty.csv"))
    assert parsed["record_count"] == 0
    assert parsed["records"] == []

    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_file(
        FIXTURES / "synthetic_shoreline_empty.csv",
        synthetic=True,
        source_label="empty fixture",
    )
    assert report["record_counts"] == {
        "retrieved": 0,
        "valid": 0,
        "invalid": 0,
        "output": 0,
        "change_indicators": 0,
    }
    for name in (
        "observations.json",
        "observations.csv",
        "validation_report.json",
        "shoreline_change.json",
        "pipeline_report.json",
    ):
        assert (tmp_path / name).is_file()

    exit_code = pipeline.main(
        [
            "--input",
            str(FIXTURES / "synthetic_shoreline_empty.csv"),
            "--output-dir",
            str(tmp_path / "cli-empty"),
            "--synthetic",
        ]
    )
    assert exit_code == 1


def test_pipeline_end_to_end_writes_outputs_and_matching_counts(tmp_path):
    report = _run_main(tmp_path, source_label="synthetic shoreline fixture")

    assert report["record_counts"] == {
        "retrieved": 7,
        "valid": 7,
        "invalid": 0,
        "output": 7,
        "change_indicators": 2,
    }
    for name in (
        "observations.json",
        "observations.csv",
        "validation_report.json",
        "shoreline_change.json",
        "pipeline_report.json",
    ):
        path = tmp_path / name
        assert path.is_file()
        assert path.stat().st_size > 0

    payload = _load_json(tmp_path / "observations.json")
    assert payload["count"] == 7
    assert len(payload["observations"]) == 7
    assert payload["analysis_type"] == "shoreline_change_measurement"
    assert payload["is_forecast"] is False

    with (tmp_path / "observations.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 7
    assert rows[0]["record_type"] == "OBSERVATION"
    assert rows[0]["tide_context_status"] == "MATCHED"

    validation = _load_json(tmp_path / "validation_report.json")
    assert validation["summary"] == {
        "total_records": 7,
        "valid_records": 7,
        "invalid_records": 0,
        "errors": 0,
        "warnings": 0,
    }

    assert [stage["name"] for stage in report["stages"]] == [
        "retrieval",
        "validation",
        "processing",
        "tide_context",
        "change_analysis",
        "output",
        "report",
    ]
    assert all(stage["status"] == "success" for stage in report["stages"])


def test_observed_at_is_normalized_to_utc(tmp_path):
    _run_main(tmp_path)
    observations = _observations(tmp_path)

    # Fixture row 2 is written at -05:00; output must be the same instant in UTC.
    second = observations[1]
    assert second["observed_at"] == "2020-01-15T15:30:00+00:00"
    parsed = datetime.fromisoformat(second["observed_at"])
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timedelta(0)
    assert parsed == datetime(2020, 1, 15, 15, 30, tzinfo=timezone.utc)

    for observation in observations:
        parsed = datetime.fromisoformat(observation["observed_at"])
        assert parsed.tzinfo is not None
        assert parsed.utcoffset() == timedelta(0)
        assert datetime.fromisoformat(parsed.isoformat()) == parsed


def test_hand_checked_displacement_and_rate(tmp_path):
    _run_main(tmp_path)
    indicators = {row["transect_id"]: row for row in _indicators(tmp_path)}

    # OBX-T1: 10.0 m (2015) -> 5.0 m (2020) -> -20.0 m (2025).
    t1 = indicators["OBX-T1"]
    assert t1["n_observations"] == 3
    assert t1["first_observed_at"] == "2015-01-15T15:30:00+00:00"
    assert t1["last_observed_at"] == "2025-01-15T15:30:00+00:00"
    assert t1["displacement_m"] == pytest.approx(-30.0)
    span_days = (
        datetime(2025, 1, 15, 15, 30, tzinfo=timezone.utc)
        - datetime(2015, 1, 15, 15, 30, tzinfo=timezone.utc)
    ).total_seconds() / 86400.0
    assert t1["rate_m_per_year"] == pytest.approx(
        -30.0 / (span_days / 365.25)
    )
    assert t1["sensor_mix"] == ["Landsat8", "Landsat9"]
    assert t1["tide_status_counts"] == {"matched": 2, "missing": 1}

    # OBX-T2: -5.0 m (2016) -> -5.0 m (2021) -> 15.0 m (2025).
    t2 = indicators["OBX-T2"]
    assert t2["displacement_m"] == pytest.approx(20.0)
    span_days_t2 = (
        datetime(2025, 6, 1, 14, 0, tzinfo=timezone.utc)
        - datetime(2016, 6, 1, 14, 0, tzinfo=timezone.utc)
    ).total_seconds() / 86400.0
    assert t2["rate_m_per_year"] == pytest.approx(20.0 / (span_days_t2 / 365.25))
    assert t2["tide_status_counts"] == {"matched": 2, "missing": 1}


def test_single_epoch_transect_is_observation_but_not_indicator(tmp_path):
    _run_main(tmp_path)
    observations = _observations(tmp_path)
    indicators = _indicators(tmp_path)

    assert any(row["transect_id"] == "OBX-T3" for row in observations)
    assert all(row["transect_id"] != "OBX-T3" for row in indicators)
    assert [row["transect_id"] for row in indicators] == ["OBX-T1", "OBX-T2"]


def test_tide_matched_and_missing_with_fixture_tide_file(tmp_path):
    _run_main(tmp_path)
    observations = _observations(tmp_path)
    by_key = {
        (row["transect_id"], row["observed_at"]): row for row in observations
    }

    first = by_key[("OBX-T1", "2015-01-15T15:30:00+00:00")]
    assert first["tide_context_status"] == "MATCHED"
    assert first["tide_height_m"] == pytest.approx(0.42)
    assert first["tide_datum"] == "MLLW (synthetic fixture)"
    assert first["tide_station_id"] == "DUCK_SYNTH"
    # Tide at 15:40Z vs observation 15:30Z: signed delta +10 minutes.
    assert first["tide_delta_minutes"] == pytest.approx(10.0)

    second = by_key[("OBX-T1", "2020-01-15T15:30:00+00:00")]
    assert second["tide_context_status"] == "MATCHED"
    assert second["tide_delta_minutes"] == pytest.approx(-5.0)

    # No tide row near 2025-01-15: retained observation, null tide fields.
    missing = by_key[("OBX-T1", "2025-01-15T15:30:00+00:00")]
    assert missing["tide_context_status"] == "MISSING"
    assert missing["tide_height_m"] is None
    assert missing["tide_datum"] is None
    assert missing["tide_delta_minutes"] is None

    # The 2025-06-01 tide row is 90 min away: outside the default 60.
    t2_last = by_key[("OBX-T2", "2025-06-01T14:00:00+00:00")]
    assert t2_last["tide_context_status"] == "MISSING"


def test_tide_missing_for_every_observation_without_tide_file(tmp_path):
    report = _run_main(tmp_path, tide=False)
    observations = _observations(tmp_path)

    assert len(observations) == 7
    assert all(row["tide_context_status"] == "MISSING" for row in observations)
    assert all(row["tide_height_m"] is None for row in observations)
    assert all(row["tide_datum"] is None for row in observations)
    assert report["provenance"]["tide_record_count"] == 0
    assert report["provenance"]["tide_datums"] == []
    assert report["provenance"]["tide_source_label"] is None
    assert report["provenance"]["tide_data_origin"] is None

    tide_stage = next(
        stage for stage in report["stages"] if stage["name"] == "tide_context"
    )
    assert tide_stage["matched"] == 0
    assert tide_stage["missing"] == 7
    assert tide_stage["warnings"] == 7

    for indicator in _indicators(tmp_path):
        assert indicator["tide_status_counts"] == {"matched": 0, "missing": 3}


def test_tide_match_respects_max_delta_override(tmp_path):
    _run_main(tmp_path / "wide", max_delta=120.0)
    wide = {
        (row["transect_id"], row["observed_at"]): row
        for row in _observations(tmp_path / "wide")
    }
    matched = wide[("OBX-T2", "2025-06-01T14:00:00+00:00")]
    assert matched["tide_context_status"] == "MATCHED"
    assert matched["tide_delta_minutes"] == pytest.approx(90.0)


def test_report_provenance_and_record_labeling(tmp_path):
    report = _run_main(
        tmp_path, source_label="synthetic shoreline fixture"
    )

    assert report["data_origin"] == "SYNTHETIC"
    assert report["source_label"] == "synthetic shoreline fixture"
    assert report["analysis_type"] == "shoreline_change_measurement"
    assert report["is_forecast"] is False
    assert report["provenance"]["connector"] == "ShorelineCSVConnector"
    assert report["provenance"]["source"] == "synthetic shoreline fixture"
    assert report["provenance"]["source_label"] == "synthetic shoreline fixture"
    assert report["provenance"]["synthetic"] is True
    assert report["provenance"]["retrieval_timestamp"]
    assert report["provenance"]["format"] == "csv"
    assert report["provenance"]["shoreline_header"] == HEADER
    assert report["provenance"]["tide_source_label"] == "synthetic tide fixture"
    assert report["provenance"]["tide_data_origin"] == "SYNTHETIC"
    assert report["provenance"]["tide_record_count"] == 6
    assert report["provenance"]["tide_datums"] == ["MLLW (synthetic fixture)"]
    assert report["provenance"]["max_tide_delta_minutes"] == pytest.approx(60.0)
    assert report["validation_summary"] == {"errors": 0, "warnings": 0}
    assert report["disclaimer"].strip()
    assert report["limitations"]
    assert any("synthetic" in item.lower() for item in report["limitations"])
    assert any("forecast" in item.lower() for item in report["limitations"])
    # L1: station-blind tide joining is disclosed in the limitations.
    assert any(
        "not matched by station_id" in item for item in report["limitations"]
    )

    for observation in _observations(tmp_path):
        assert observation["record_type"] == "OBSERVATION"
        assert observation["data_origin"] == "SYNTHETIC"
        assert observation["synthetic"] is True
        assert observation["source_label"] == "synthetic shoreline fixture"
        assert observation["is_forecast"] is False

    for indicator in _indicators(tmp_path):
        assert indicator["record_type"] == "INDICATOR"
        assert indicator["data_origin"] == "SYNTHETIC"
        assert indicator["synthetic"] is True
        assert indicator["source_label"] == "synthetic shoreline fixture"
        assert indicator["is_forecast"] is False


def test_confidence_is_preserved_verbatim(tmp_path):
    _run_main(tmp_path)
    observations = _observations(tmp_path)
    assert observations[0]["confidence"] == "high"
    assert observations[2]["confidence"] == "medium"
    assert all(
        isinstance(row["confidence"], str) for row in observations
    )


def test_high_cloud_cover_is_warning_not_error(tmp_path):
    text = (
        "# SYNTHETIC high cloud fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m,cloud_cover_pct\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0,80\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="high cloud"
    )
    assert report["record_counts"]["valid"] == 1
    assert report["validation_summary"] == {"errors": 0, "warnings": 1}
    issues = _validation_issues(tmp_path)
    assert issues[0]["code"] == "high_cloud_cover"
    assert issues[0]["severity"] == "warning"


def test_unverified_product_is_warning_not_error(tmp_path):
    text = (
        "# SYNTHETIC unverified product fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,VERIFY,VERIFY,10.0\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="unverified product"
    )
    assert report["record_counts"]["valid"] == 1
    assert report["validation_summary"] == {"errors": 0, "warnings": 2}
    codes = {issue["code"] for issue in _validation_issues(tmp_path)}
    assert codes == {"unverified_product", "unverified_product_version"}
    # The verbatim values survive normalization.
    assert _observations(tmp_path)[0]["product"] == "VERIFY"


def test_non_finite_cross_shore_distance_is_rejected(tmp_path):
    text = (
        "# SYNTHETIC non-finite fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,nan\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="non-finite cross-shore"
    )
    assert report["record_counts"] == {
        "retrieved": 1,
        "valid": 0,
        "invalid": 1,
        "output": 0,
        "change_indicators": 0,
    }
    issues = _validation_issues(tmp_path)
    assert any(
        issue["code"] == "not_finite"
        and issue["field"] == "cross_shore_distance_m"
        for issue in issues
    )


def test_cli_mutually_exclusive_flags_exit_2(tmp_path):
    exit_code = pipeline.main(
        [
            "--input",
            str(FIXTURES / "synthetic_shoreline.csv"),
            "--output-dir",
            str(tmp_path / "cli-out"),
            "--synthetic",
            "--real",
        ]
    )
    assert exit_code == 2


def test_cli_success_with_tide_input(tmp_path):
    exit_code = pipeline.main(
        [
            "--input",
            str(FIXTURES / "synthetic_shoreline.csv"),
            "--tide-input",
            str(FIXTURES / "synthetic_tide.csv"),
            "--output-dir",
            str(tmp_path / "cli-ok"),
            "--synthetic",
            "--source-label",
            "synthetic fixture",
        ]
    )
    assert exit_code == 0
    report = _load_json(tmp_path / "cli-ok" / "pipeline_report.json")
    assert report["record_counts"]["output"] == 7
    assert report["record_counts"]["change_indicators"] == 2


def test_cli_missing_input_file_exit_1(tmp_path):
    exit_code = pipeline.main(
        [
            "--input",
            str(tmp_path / "nope.csv"),
            "--output-dir",
            str(tmp_path / "cli-missing"),
            "--synthetic",
        ]
    )
    assert exit_code == 1


def test_connector_has_no_network_fetch_path():
    connector = ShorelineCSVConnector()
    # Phase 1 deliberately has no HTTP client and no live fetch.
    assert not hasattr(connector, "_connector")
    with pytest.raises(DataConfigError):
        connector.fetch()
    with pytest.raises(DataConfigError):
        connector.fetch_tide()


def test_offline_pipeline_makes_no_http_requests(tmp_path, monkeypatch):
    def _fail(*args, **kwargs):
        raise AssertionError("HTTP request attempted during offline pipeline run")

    monkeypatch.setattr(httpx.Client, "get", _fail)

    report = _run_main(tmp_path)
    assert report["record_counts"]["output"] == 7


def _run_cli_subprocess(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "projects" / "04-coastal" / "pipeline.py"),
            *args,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_cli_real_on_banner_fixture_warns_and_records_override(tmp_path):
    # M1: --real must not silently override a SYNTHETIC banner (exit 0,
    # data stays SYNTHETIC, but stderr warning + provenance override).
    result = _run_cli_subprocess(
        "--input",
        str(FIXTURES / "synthetic_shoreline.csv"),
        "--tide-input",
        str(FIXTURES / "synthetic_tide.csv"),
        "--output-dir",
        str(tmp_path / "cli-real"),
        "--real",
        "--source-label",
        "fix-check",
    )
    assert result.returncode == 0
    assert "WARNING: banner forced SYNTHETIC origin; --real ignored" in result.stderr
    report = _load_json(tmp_path / "cli-real" / "pipeline_report.json")
    assert report["data_origin"] == "SYNTHETIC"
    assert report["provenance"]["origin_requested"] == "REAL"
    assert report["provenance"]["origin_override"] == "banner"
    assert report["provenance"]["synthetic"] is True


def test_cli_synthetic_on_banner_fixture_has_no_override_warning(tmp_path):
    # M1 no-warning case: requested origin matches the banner, so
    # origin_override is None (null; always present by convention).
    result = _run_cli_subprocess(
        "--input",
        str(FIXTURES / "synthetic_shoreline.csv"),
        "--tide-input",
        str(FIXTURES / "synthetic_tide.csv"),
        "--output-dir",
        str(tmp_path / "cli-synthetic"),
        "--synthetic",
        "--source-label",
        "synthetic fixture",
    )
    assert result.returncode == 0
    assert "WARNING: banner forced SYNTHETIC origin" not in result.stderr
    report = _load_json(tmp_path / "cli-synthetic" / "pipeline_report.json")
    assert report["data_origin"] == "SYNTHETIC"
    assert report["provenance"]["origin_requested"] == "SYNTHETIC"
    assert report["provenance"]["origin_override"] is None


def test_zero_span_transect_rate_is_none(tmp_path):
    text = (
        "# SYNTHETIC zero-span fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m,scene_id\n"
        "OBX-TZ,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0,SCENE-A\n"
        "OBX-TZ,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,25.0,SCENE-B\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="zero-span"
    )
    assert report["record_counts"]["valid"] == 2
    indicators = _indicators(tmp_path)
    assert len(indicators) == 1
    assert indicators[0]["displacement_m"] == pytest.approx(15.0)
    assert indicators[0]["rate_m_per_year"] is None


def test_invalid_tide_row_dropped_counted_and_reason_recorded(tmp_path):
    shoreline = (
        "# SYNTHETIC shoreline for tide validation\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    tide = (
        "# SYNTHETIC tide validation\n"
        "station_id,observed_at,tide_height_m,tide_datum,product_version\n"
        "DUCK_SYNTH,2020-01-15T15:40:00+00:00,0.42,MLLW (synthetic fixture),"
        "synthetic-1\n"
        "DUCK_SYNTH,2020-01-15T16:40:00+00:00,not-a-number,"
        "MLLW (synthetic fixture),synthetic-1\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        shoreline,
        synthetic=True,
        source_label="tide invalid shoreline",
        tide_text=tide,
        tide_source_label="tide invalid fixture",
    )
    tide_stage = next(
        stage for stage in report["stages"] if stage["name"] == "tide_context"
    )
    assert tide_stage["tide_records"] == 1
    assert tide_stage["tide_records_invalid"] == 1
    details = tide_stage["tide_records_invalid_details"]
    assert len(details) == 1
    assert details[0]["record_index"] == 1
    assert details[0]["record"]["tide_height_m"] == "not-a-number"
    assert "not numeric" in details[0]["reason"]
    # The reason also reaches validation_report.json (additive key).
    validation = _load_json(tmp_path / "validation_report.json")
    assert validation["tide_records_invalid_details"] == details
    # The valid tide row still matched; the invalid one was dropped.
    assert _observations(tmp_path)[0]["tide_context_status"] == "MATCHED"


def test_surplus_trailing_fields_warn_but_row_stays_valid(tmp_path):
    text = (
        "# SYNTHETIC surplus-fields fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0,SURPLUS-1,SURPLUS-2\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="surplus fields"
    )
    assert report["record_counts"]["valid"] == 1
    assert report["validation_summary"] == {"errors": 0, "warnings": 1}
    issues = _validation_issues(tmp_path)
    assert issues[0]["code"] == "extra_fields"
    assert issues[0]["severity"] == "warning"
    assert issues[0]["field"] == "_extra"


def test_cli_malformed_file_exit_1_subprocess(tmp_path):
    result = _run_cli_subprocess(
        "--input",
        str(FIXTURES / "malformed_shoreline.csv"),
        "--output-dir",
        str(tmp_path / "cli-malformed"),
        "--synthetic",
    )
    assert result.returncode == 1
    assert "ERROR" in result.stderr


def test_cli_undeclared_origin_exit_1_subprocess(tmp_path):
    no_banner = tmp_path / "no-banner.csv"
    no_banner.write_text(
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n",
        encoding="utf-8",
    )
    result = _run_cli_subprocess(
        "--input",
        str(no_banner),
        "--output-dir",
        str(tmp_path / "cli-undeclared"),
    )
    assert result.returncode == 1
    assert "Data origin not declared" in result.stderr


def test_duplicate_key_across_tz_notations_flagged(tmp_path):
    # Same instant written at -05:00 and +00:00 is the same UTC key.
    text = (
        "# SYNTHETIC duplicate-tz fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m,scene_id\n"
        "OBX-T1,2020-01-15T10:30:00-05:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0,LC08_20200115\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0,LC08_20200115\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="duplicate tz"
    )
    assert report["record_counts"]["valid"] == 1
    assert report["record_counts"]["invalid"] == 1
    issues = _validation_issues(tmp_path)
    assert any(issue["code"] == "duplicate_record" for issue in issues)


def test_tide_origin_mismatch_synthetic_shoreline_real_tide_fails(tmp_path):
    # F1(a): SYNTHETIC-banner shoreline + bannerless tide declared REAL.
    # The single requested flag is synthetic=False (--real, as in auditor
    # proof B2): the banner forces the shoreline SYNTHETIC while the
    # bannerless tide resolves REAL, so the origins must fail closed.
    tide_real = tmp_path / "tide_real.csv"
    tide_real.write_text(
        "station_id,observed_at,tide_height_m,tide_datum\n"
        "DUCK_REAL,2015-01-15T15:40:00+00:00,0.42,MLLW\n",
        encoding="utf-8",
    )
    out = tmp_path / "out-a"
    with pytest.raises(DataValidationError) as excinfo:
        pipeline.CoastalPipeline(output_dir=out).run_from_file(
            FIXTURES / "synthetic_shoreline.csv",
            synthetic=False,
            source_label="banner shoreline",
            tide_path=tide_real,
            tide_source_label="real tide",
        )
    message = str(excinfo.value)
    assert "mismatch" in message.lower()
    assert "SYNTHETIC" in message
    assert "REAL" in message
    assert not (out / "observations.json").exists()


def test_tide_origin_mismatch_real_shoreline_synthetic_tide_fails(tmp_path):
    # F1(b): bannerless (REAL-declared) shoreline + SYNTHETIC-banner tide.
    shoreline = (
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2015-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    out = tmp_path / "out-b"
    with pytest.raises(DataValidationError) as excinfo:
        pipeline.CoastalPipeline(output_dir=out).run_from_text(
            shoreline,
            synthetic=False,
            source_label="real shoreline",
            tide_text=_fixture_text("synthetic_tide.csv"),
            tide_source_label="synthetic tide fixture",
        )
    message = str(excinfo.value)
    assert "mismatch" in message.lower()
    assert "SYNTHETIC" in message
    assert "REAL" in message
    assert not (out / "observations.json").exists()


def test_both_real_origins_match_and_succeed(tmp_path):
    # F1 matched-origin REAL/REAL path (additive tide_data_origin).
    shoreline = (
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2015-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    tide = (
        "station_id,observed_at,tide_height_m,tide_datum\n"
        "DUCK_REAL,2015-01-15T15:40:00+00:00,0.42,MLLW\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        shoreline,
        synthetic=False,
        source_label="real shoreline",
        tide_text=tide,
        tide_source_label="real tide",
    )
    assert report["data_origin"] == "REAL"
    assert report["provenance"]["synthetic"] is False
    assert report["provenance"]["tide_data_origin"] == "REAL"
    assert _observations(tmp_path)[0]["tide_context_status"] == "MATCHED"


def test_csv_formula_injection_escaped_in_csv_only(tmp_path):
    # F2: formula-leading confidence values are quote-prefixed in
    # observations.csv only; JSON keeps the raw values.
    confidences = [
        '=HYPERLINK("http://evil.example","x")',
        "+SUM(1+1)",
        "@SUM(1+1)",
        "-2+3+cmd|' /C calc'!A0",
        "\x01=SUM(1+1)",
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "transect_id",
            "observed_at",
            "latitude",
            "longitude",
            "sensor",
            "product",
            "product_version",
            "cross_shore_distance_m",
            "confidence",
        ]
    )
    for index, confidence in enumerate(confidences, start=1):
        writer.writerow(
            [
                f"OBX-T{index}",
                "2020-01-15T15:30:00+00:00",
                "35.85",
                "-75.48",
                "Landsat8",
                "Landsat",
                "Collection2",
                "10.0",
                confidence,
            ]
        )
    text = "# SYNTHETIC formula fixture\n" + buffer.getvalue()
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="formula fixture"
    )
    assert report["record_counts"]["valid"] == len(confidences)
    assert [row["confidence"] for row in _observations(tmp_path)] == confidences

    with (tmp_path / "observations.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert [row["confidence"] for row in rows] == [
        "'" + value for value in confidences
    ]
    assert all(row["confidence"].startswith("'") for row in rows)


def test_oversized_cross_shore_distance_is_invalid_not_infinity(tmp_path):
    # F3: 1e308 exceeds the plausible cross-shore bound and is an
    # invalid record; no non-strict JSON Infinity reaches any output.
    text = (
        "# SYNTHETIC oversized cross-shore fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-TBIG,2015-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,1e308\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        text, synthetic=True, source_label="oversized cross-shore"
    )
    assert report["record_counts"] == {
        "retrieved": 2,
        "valid": 1,
        "invalid": 1,
        "output": 1,
        "change_indicators": 0,
    }
    issues = _validation_issues(tmp_path)
    assert any(
        issue["field"] == "cross_shore_distance_m"
        and issue["code"] == "out_of_range"
        for issue in issues
    )

    def _reject(constant):
        raise AssertionError(f"non-strict JSON constant emitted: {constant}")

    for name in (
        "observations.json",
        "shoreline_change.json",
        "validation_report.json",
        "pipeline_report.json",
    ):
        raw = (tmp_path / name).read_text(encoding="utf-8")
        assert "Infinity" not in raw
        json.loads(raw, parse_constant=_reject)


def test_oversized_tide_height_is_invalid(tmp_path):
    # F3: tide_height_m beyond the plausible bound drops the tide row.
    shoreline = (
        "# SYNTHETIC shoreline for oversized tide\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0\n"
    )
    tide = (
        "# SYNTHETIC oversized tide\n"
        "station_id,observed_at,tide_height_m,tide_datum,product_version\n"
        "DUCK_SYNTH,2020-01-15T15:40:00+00:00,100.0,MLLW (synthetic fixture),"
        "synthetic-1\n"
    )
    report = pipeline.CoastalPipeline(output_dir=tmp_path).run_from_text(
        shoreline,
        synthetic=True,
        source_label="oversized tide shoreline",
        tide_text=tide,
        tide_source_label="oversized tide fixture",
    )
    tide_stage = next(
        stage for stage in report["stages"] if stage["name"] == "tide_context"
    )
    assert tide_stage["tide_records"] == 0
    assert tide_stage["tide_records_invalid"] == 1
    assert "outside range" in tide_stage["tide_records_invalid_details"][0]["reason"]
    assert _observations(tmp_path)[0]["tide_context_status"] == "MISSING"


def test_oversized_field_raises_parse_error_and_cli_exit_1(tmp_path):
    # F4: a field beyond csv's default limit converts to DataParseError
    # (CLI exit 1, no traceback) instead of an uncaught _csv.Error.
    huge = tmp_path / "huge.csv"
    huge.write_text(
        "# SYNTHETIC huge-field fixture\n"
        "transect_id,observed_at,latitude,longitude,sensor,product,"
        "product_version,cross_shore_distance_m,confidence\n"
        "OBX-T1,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,Landsat,"
        "Collection2,10.0," + ("A" * 200000) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(DataParseError):
        ShorelineCSVConnector().fetch_from_file(huge, synthetic=True)

    result = _run_cli_subprocess(
        "--input",
        str(huge),
        "--output-dir",
        str(tmp_path / "cli-huge"),
        "--synthetic",
    )
    assert result.returncode == 1
    assert "ERROR" in result.stderr
    assert "Traceback" not in result.stderr


def test_duplicate_header_name_raises_parse_error():
    # F5: a duplicated header name must not silently collapse columns.
    text = (
        "# SYNTHETIC duplicate-header fixture\n"
        "transect_id,transect_id,observed_at,latitude,longitude,sensor,"
        "product,product_version,cross_shore_distance_m\n"
        "FIRST,SECOND,2020-01-15T15:30:00+00:00,35.85,-75.48,Landsat8,"
        "Landsat,Collection2,10.0\n"
    )
    with pytest.raises(DataParseError) as excinfo:
        ShorelineCSVConnector().parse_csv(text, synthetic=True)
    assert "duplicate" in str(excinfo.value).lower()


def test_default_source_label_is_basename_only(tmp_path):
    # F7: with no explicit label, the recorded source_label (and the
    # tide default) is the bare filename, never a full local path.
    report = pipeline.CoastalPipeline(output_dir=tmp_path / "api").run_from_file(
        FIXTURES / "synthetic_shoreline.csv",
        synthetic=True,
        tide_path=FIXTURES / "synthetic_tide.csv",
    )
    assert report["source_label"] == "synthetic_shoreline.csv"
    assert "/" not in report["source_label"]
    assert "\\" not in report["source_label"]
    assert report["provenance"]["tide_source_label"] == "synthetic_tide.csv"

    exit_code = pipeline.main(
        [
            "--input",
            str(FIXTURES / "synthetic_shoreline.csv"),
            "--tide-input",
            str(FIXTURES / "synthetic_tide.csv"),
            "--output-dir",
            str(tmp_path / "cli-default-label"),
            "--synthetic",
        ]
    )
    assert exit_code == 0
    cli_report = _load_json(tmp_path / "cli-default-label" / "pipeline_report.json")
    assert cli_report["source_label"] == "synthetic_shoreline.csv"
    assert "/" not in cli_report["source_label"]
    assert "\\" not in cli_report["source_label"]
    assert cli_report["provenance"]["tide_source_label"] == "synthetic_tide.csv"


def test_file_read_error_message_uses_basename_only(tmp_path):
    # F7: the exception message carries the basename, not the full path.
    missing = tmp_path / "nope-missing.csv"
    with pytest.raises(DataFetchError) as excinfo:
        ShorelineCSVConnector().fetch_from_file(missing)
    message = str(excinfo.value)
    assert "nope-missing.csv" in message
    assert str(missing) not in message
    assert str(tmp_path) not in message


def test_payload_size_limit_blocks_oversized_file(tmp_path, monkeypatch):
    # F4: bounded read - a file larger than the cap is rejected without
    # being fully loaded; small files are unaffected (covered by all
    # existing fixture tests).
    import connector as coastal_connector

    monkeypatch.setattr(coastal_connector, "MAX_PAYLOAD_BYTES", 64)
    big = tmp_path / "big.csv"
    header = "transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m\n"
    big.write_text(header + "T1,2020-01-01T00:00:00Z,35.0,-75.0,L8,P,V,1.0\n" * 5, encoding="utf-8")
    with pytest.raises(DataParseError) as excinfo:
        ShorelineCSVConnector().fetch_from_file(big, synthetic=True)
    assert "payload size limit" in str(excinfo.value)


def test_row_limit_blocks_excess_rows(tmp_path, monkeypatch):
    import connector as coastal_connector

    monkeypatch.setattr(coastal_connector, "MAX_ROWS", 2)
    path = tmp_path / "rows.csv"
    header = "transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m\n"
    rows = "".join(f"T{i},2020-01-01T00:00:00Z,35.0,-75.0,L8,P,V,1.0\n" for i in range(3))
    path.write_text(header + rows, encoding="utf-8")
    with pytest.raises(DataParseError) as excinfo:
        ShorelineCSVConnector().fetch_from_file(path, synthetic=True)
    assert "row limit" in str(excinfo.value)


def test_field_size_limit_is_explicit_and_restored(tmp_path, monkeypatch):
    import connector as coastal_connector

    monkeypatch.setattr(coastal_connector, "CSV_FIELD_LIMIT", 32)
    before = csv.field_size_limit()
    path = tmp_path / "field.csv"
    header = "transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m\n"
    path.write_text(header + "T1,2020-01-01T00:00:00Z,35.0,-75.0,L8," + "P" * 64 + ",V,1.0\n", encoding="utf-8")
    with pytest.raises(DataParseError):
        ShorelineCSVConnector().fetch_from_file(path, synthetic=True)
    assert csv.field_size_limit() == before  # global state restored


def test_payload_cap_boundary_exact_allowed_and_one_over_rejected(tmp_path, monkeypatch):
    # F4 boundary: exactly the cap is accepted, cap+1 rejected (no off-by-one).
    import connector as coastal_connector

    header = "transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m\n"
    row = "T1,2020-01-01T00:00:00Z,35.0,-75.0,L8,P,V,1.0\n"
    path = tmp_path / "boundary.csv"
    path.write_text(header + row, encoding="utf-8")
    exact = path.stat().st_size
    monkeypatch.setattr(coastal_connector, "MAX_PAYLOAD_BYTES", exact)
    result = ShorelineCSVConnector().fetch_from_file(path, synthetic=True)
    assert result["synthetic"] is True
    monkeypatch.setattr(coastal_connector, "MAX_PAYLOAD_BYTES", exact - 1)
    with pytest.raises(DataParseError):
        ShorelineCSVConnector().fetch_from_file(path, synthetic=True)


def test_row_cap_boundary_exact_allowed(tmp_path, monkeypatch):
    # F4 boundary: exactly MAX_ROWS rows accepted; MAX_ROWS+1 rejected elsewhere.
    import connector as coastal_connector

    monkeypatch.setattr(coastal_connector, "MAX_ROWS", 2)
    path = tmp_path / "rows_exact.csv"
    header = "transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m\n"
    rows = "".join(f"T{i},2020-01-01T00:00:00Z,35.0,-75.0,L8,P,V,1.0\n" for i in range(2))
    path.write_text(header + rows, encoding="utf-8")
    result = ShorelineCSVConnector().fetch_from_file(path, synthetic=True)
    assert len(result["records"]) == 2


def test_field_size_limit_restored_on_success(tmp_path):
    before = csv.field_size_limit()
    ShorelineCSVConnector().fetch_from_file(
        Path(__file__).resolve().parents[2] / "tests" / "offline" / "fixtures" / "coastal" / "synthetic_shoreline.csv",
        synthetic=True,
    )
    assert csv.field_size_limit() == before

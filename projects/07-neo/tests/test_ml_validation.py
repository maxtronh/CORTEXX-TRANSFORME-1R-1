"""Offline tests for scientific dataset quality reporting."""
import pandas as pd
import pytest

from neo_api.ml.features import FEATURE_COLUMNS
from neo_api.ml.train_orbit_class import train
from neo_api.ml.validation import build_quality_report


def valid_frame():
    row = {column: 1.0 for column in FEATURE_COLUMNS}
    row.update({"spkid": "2000433", "orbit_class": "Amor"})
    return pd.DataFrame([row, {**row, "spkid": "2000434"}])


@pytest.mark.offline
def test_quality_report_accepts_valid_dataset_and_hashes_source():
    report = build_quality_report(valid_frame(), b"fixture")
    assert report["status"] == "passed_with_warnings"
    assert report["duplicate_spkid_rows"] == 0
    assert report["dataset_sha256"]


@pytest.mark.offline
def test_quality_report_detects_duplicate_spkid_and_bad_physics():
    frame = valid_frame()
    frame.loc[1, "spkid"] = frame.loc[0, "spkid"]
    frame.loc[1, "eccentricity"] = 0.2
    frame.loc[1, "semi_major_axis_au"] = -1
    report = build_quality_report(frame)
    checks = {issue["check"] for issue in report["issues"]}
    assert report["status"] == "failed"
    assert report["duplicate_spkid_rows"] == 1
    assert "bound_orbit_elements" in checks


@pytest.mark.offline
def test_quality_report_counts_missing_and_non_numeric_features():
    frame = valid_frame()
    frame["eccentricity"] = frame["eccentricity"].astype("object")
    frame.loc[0, "eccentricity"] = "not-a-number"
    frame.loc[1, "moid_au"] = None
    report = build_quality_report(frame)
    assert report["non_numeric_feature_values"]["eccentricity"] == 1
    assert report["missing_feature_values"]["moid_au"] == 1


@pytest.mark.offline
def test_training_refuses_dataset_with_quality_errors(tmp_path):
    frame = valid_frame()
    frame.loc[1, "spkid"] = frame.loc[0, "spkid"]
    source = tmp_path / "invalid.csv"
    frame.to_csv(source, index=False)
    with pytest.raises(ValueError, match="scientific quality validation"):
        train(source, tmp_path / "model.joblib")


@pytest.mark.offline
def test_quality_report_allows_hyperbolic_orbit_semimajor_axis_sign():
    frame = valid_frame()
    frame.loc[0, "eccentricity"] = 1.2
    frame.loc[0, "semi_major_axis_au"] = -2.5
    frame.loc[0, "orbital_period_days"] = -100.0
    report = build_quality_report(frame)
    checks = {issue["check"] for issue in report["issues"]}
    assert "bound_orbit_elements" not in checks
    assert not any(issue["severity"] == "error" for issue in report["issues"])


@pytest.mark.offline
def test_quality_report_tracks_optional_diameter_without_requiring_it():
    frame = valid_frame()
    report = build_quality_report(frame)
    assert report["status"] == "passed_with_warnings"
    assert report["missing_optional_values"]["diameter_km"] == len(frame)

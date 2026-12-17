"""Scientific quality checks for curated small-body training datasets."""
from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pandas as pd

from .features import FEATURE_COLUMNS, IDENTIFIER_COLUMN, TARGET_COLUMN

PROVENANCE_COLUMNS = ("source_name", "source_url", "source_version", "fetched_at")
NONNEGATIVE_COLUMNS = (
    "eccentricity", "inclination_deg", "perihelion_distance_au",
    "moid_au", "diameter_km",
)
POSITIVE_COLUMNS = ("diameter_km",)
ANGLE_COLUMNS = (
    "inclination_deg", "longitude_ascending_node_deg",
    "argument_perihelion_deg", "mean_anomaly_deg",
)


def build_quality_report(frame: pd.DataFrame, source_bytes: bytes | None = None) -> dict[str, Any]:
    """Return a deterministic data-quality report; never silently repair source data."""
    issues: list[dict[str, str]] = []
    required = {IDENTIFIER_COLUMN, TARGET_COLUMN, *FEATURE_COLUMNS}
    missing_columns = sorted(required.difference(frame.columns))
    for column in missing_columns:
        issues.append({"severity": "error", "check": "required_column", "message": f"Missing required column: {column}"})

    report: dict[str, Any] = {
        "report_version": 1,
        "rows_received": int(len(frame)),
        "columns_missing": missing_columns,
        "provenance_columns_present": [c for c in PROVENANCE_COLUMNS if c in frame.columns],
        "provenance_columns_missing": [c for c in PROVENANCE_COLUMNS if c not in frame.columns],
        "issues": issues,
    }
    if missing_columns:
        report.update({"status": "failed", "dataset_sha256": hashlib.sha256(source_bytes).hexdigest() if source_bytes is not None else None})
        return report

    if frame.empty:
        issues.append({"severity": "error", "check": "empty_dataset", "message": "Dataset contains no rows"})
    ids = frame[IDENTIFIER_COLUMN].astype("string").str.strip()
    labels = frame[TARGET_COLUMN].astype("string").str.strip()
    missing_ids = int(ids.isna().sum() + (ids == "").sum())
    missing_labels = int(labels.isna().sum() + (labels == "").sum())
    duplicate_ids = int(ids[ids.notna() & (ids != "")].duplicated().sum())
    if missing_ids:
        issues.append({"severity": "error", "check": "spkid_missing", "message": f"{missing_ids} rows have missing SPK-ID"})
    if missing_labels:
        issues.append({"severity": "error", "check": "label_missing", "message": f"{missing_labels} rows have missing orbit class"})
    if duplicate_ids:
        issues.append({"severity": "error", "check": "spkid_duplicate", "message": f"{duplicate_ids} duplicate SPK-ID rows detected"})

    numeric: dict[str, pd.Series] = {}
    missing_values: dict[str, int] = {}
    non_numeric: dict[str, int] = {}
    for column in FEATURE_COLUMNS:
        converted = pd.to_numeric(frame[column], errors="coerce")
        numeric[column] = converted
        missing_values[column] = int(converted.isna().sum())
        non_numeric[column] = int((frame[column].notna() & converted.isna()).sum())
        if non_numeric[column]:
            issues.append({"severity": "error", "check": "numeric_parse", "message": f"{column}: {non_numeric[column]} non-numeric values"})
        finite = converted.dropna()
        if not np.isfinite(finite.to_numpy(dtype=float)).all():
            issues.append({"severity": "error", "check": "non_finite", "message": f"{column} contains infinite values"})

    for column in NONNEGATIVE_COLUMNS:
        values = numeric[column].dropna()
        if (values < 0).any():
            issues.append({"severity": "error", "check": "negative_value", "message": f"{column} contains negative values"})
    for column in POSITIVE_COLUMNS:
        values = numeric[column].dropna()
        if (values <= 0).any():
            issues.append({"severity": "error", "check": "nonpositive_value", "message": f"{column} must be greater than zero"})
    bound_orbits = numeric["eccentricity"].notna() & (numeric["eccentricity"] < 1)
    invalid_bound_axis = bound_orbits & numeric["semi_major_axis_au"].notna() & (numeric["semi_major_axis_au"] <= 0)
    invalid_bound_period = bound_orbits & numeric["orbital_period_days"].notna() & (numeric["orbital_period_days"] <= 0)
    if invalid_bound_axis.any() or invalid_bound_period.any():
        issues.append({"severity": "error", "check": "bound_orbit_elements", "message": "Elliptical solutions (eccentricity < 1) require positive semi-major axis and orbital period when present"})
    inclination = numeric["inclination_deg"].dropna()
    if ((inclination < 0) | (inclination > 180)).any():
        issues.append({"severity": "error", "check": "inclination_range", "message": "inclination_deg must be within [0, 180]"})
    for column in ANGLE_COLUMNS:
        values = numeric[column].dropna()
        if ((values < 0) | (values > 360)).any():
            issues.append({"severity": "warning", "check": "angle_range", "message": f"{column} has values outside [0, 360]"})

    if not any(issue["check"] == "provenance_missing" for issue in issues) and report["provenance_columns_missing"]:
        issues.append({"severity": "warning", "check": "provenance_missing", "message": "Source name, URL, version and fetched timestamp should accompany a scientific training export"})
    provenance_missing_values = {
        column: int(frame[column].isna().sum() + (frame[column].astype("string").str.strip() == "").sum())
        for column in PROVENANCE_COLUMNS if column in frame.columns
    }
    for column, count in provenance_missing_values.items():
        if count:
            issues.append({"severity": "warning", "check": "provenance_value_missing", "message": f"{column}: {count} rows have missing provenance"})
    errors = sum(issue["severity"] == "error" for issue in issues)
    report.update({
        "provenance_missing_values": provenance_missing_values,
        "status": "failed" if errors else "passed_with_warnings" if issues else "passed",
        "rows_with_missing_identifiers": missing_ids,
        "rows_with_missing_labels": missing_labels,
        "duplicate_spkid_rows": duplicate_ids,
        "missing_feature_values": missing_values,
        "non_numeric_feature_values": non_numeric,
        "class_counts": {str(k): int(v) for k, v in labels.dropna().value_counts().sort_index().items()},
        "dataset_sha256": hashlib.sha256(source_bytes).hexdigest() if source_bytes is not None else None,
        "issues": issues,
    })
    return report

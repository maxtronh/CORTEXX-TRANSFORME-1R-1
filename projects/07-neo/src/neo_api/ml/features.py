"""Leakage-aware tabular feature preparation for orbit-class experiments."""
from __future__ import annotations

import pandas as pd

FEATURE_COLUMNS = (
    "semi_major_axis_au", "eccentricity", "inclination_deg",
    "longitude_ascending_node_deg", "argument_perihelion_deg",
    "mean_anomaly_deg", "perihelion_distance_au", "moid_au",
    "orbital_period_days", "absolute_magnitude_h", "diameter_km",
)
TARGET_COLUMN = "orbit_class"
IDENTIFIER_COLUMN = "spkid"


def prepare_training_frame(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Validate one-row-per-object input; leave missing measurements for imputation."""
    required = {IDENTIFIER_COLUMN, TARGET_COLUMN, *FEATURE_COLUMNS}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Training dataset is missing columns: {', '.join(missing)}")
    clean = frame.copy()
    clean[IDENTIFIER_COLUMN] = clean[IDENTIFIER_COLUMN].astype("string").str.strip()
    clean[TARGET_COLUMN] = clean[TARGET_COLUMN].astype("string").str.strip()
    clean = clean.dropna(subset=[IDENTIFIER_COLUMN, TARGET_COLUMN])
    clean = clean[(clean[IDENTIFIER_COLUMN] != "") & (clean[TARGET_COLUMN] != "")]
    if clean[IDENTIFIER_COLUMN].duplicated().any():
        raise ValueError("Dataset must contain one row per SPK-ID; deduplicate by object first")
    for column in FEATURE_COLUMNS:
        clean[column] = pd.to_numeric(clean[column], errors="coerce")
    if clean.empty:
        raise ValueError("No labelled objects remain after validation")
    return clean.loc[:, FEATURE_COLUMNS], clean.loc[:, TARGET_COLUMN].astype(str)

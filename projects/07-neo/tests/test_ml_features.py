"""Offline tests for ML dataset validation."""
import pandas as pd
import pytest

from neo_api.ml.features import FEATURE_COLUMNS, prepare_training_frame


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame([
        {"spkid": "2000433", "orbit_class": "Amor", **{c: 1.0 for c in FEATURE_COLUMNS}},
        {"spkid": "2000719", "orbit_class": "Apollo", **{c: None for c in FEATURE_COLUMNS}},
    ])


def test_prepare_frame_keeps_missing_measurements_for_imputation():
    X, y = prepare_training_frame(sample_frame())
    assert list(X.columns) == list(FEATURE_COLUMNS)
    assert X.iloc[1].isna().all()
    assert y.tolist() == ["Amor", "Apollo"]


def test_prepare_frame_rejects_duplicate_spkid():
    frame = pd.concat([sample_frame(), sample_frame().iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="one row per SPK-ID"):
        prepare_training_frame(frame)

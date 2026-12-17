"""Offline tests for ML dataset validation."""
import pytest


def _feature_tools():
    pd = pytest.importorskip("pandas")
    from neo_api.ml.features import FEATURE_COLUMNS, prepare_training_frame
    return pd, FEATURE_COLUMNS, prepare_training_frame


def sample_frame():
    pd, columns, _ = _feature_tools()
    return pd.DataFrame([
        {"spkid": "2000433", "orbit_class": "Amor", **dict.fromkeys(columns, 1.0)},
        {"spkid": "2000719", "orbit_class": "Apollo", **dict.fromkeys(columns)},
    ])


def test_prepare_frame_keeps_missing_measurements_for_imputation():
    _pd, columns, prepare = _feature_tools()
    X, y = prepare(sample_frame())
    assert list(X.columns) == list(columns)
    assert "diameter_km" not in columns
    assert X.iloc[1].isna().all()
    assert y.tolist() == ["Amor", "Apollo"]


def test_prepare_frame_rejects_duplicate_spkid():
    pd, _, prepare = _feature_tools()
    frame = pd.concat([sample_frame(), sample_frame().iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="one row per SPK-ID"):
        prepare(frame)

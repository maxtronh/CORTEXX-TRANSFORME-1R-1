from __future__ import annotations

import pytest

from urban_heat_intelligence.connectors import load_nagpur_pilot_fixture
from urban_heat_intelligence.preprocessing import (
    compute_ndbi,
    compute_ndvi,
    is_pixel_clear_land,
    kelvin_to_celsius,
    preprocess_scenes,
)


def test_qa_pixel_bitmask_filtering() -> None:
    assert is_pixel_clear_land(0) is True
    assert is_pixel_clear_land(1 << 3) is False  # Cloud
    assert is_pixel_clear_land(1 << 4) is False  # Cloud shadow
    assert is_pixel_clear_land(1 << 7) is False  # Water


def test_physical_unit_and_spectral_indices() -> None:
    assert kelvin_to_celsius(310.15) == pytest.approx(37.0, abs=1e-4)
    # Vegetated pixel: NIR > Red -> positive NDVI, NIR > SWIR1 -> negative NDBI
    assert compute_ndvi(0.40, 0.10) == pytest.approx(0.60, abs=1e-4)
    assert compute_ndbi(0.18, 0.40) == pytest.approx(-0.3793, abs=1e-3)


def test_preprocess_fixture_excludes_water_and_clouds() -> None:
    _, _, scenes, _ = load_nagpur_pilot_fixture()
    screened, qa_stats = preprocess_scenes(scenes)
    assert qa_stats["total_pixel_observations"] == 192
    # 3 water pixels + 1 cloudy pixel = 4 excluded
    assert qa_stats["excluded_cloud_shadow_water"] == 4
    assert qa_stats["retained_clear_land_pixels"] == 188
    assert all(p.zone != "water" for p in screened)
    urban_deltas = [p.uhi_delta_c for p in screened if p.zone == "urban_core"]
    assert min(urban_deltas) > 4.0

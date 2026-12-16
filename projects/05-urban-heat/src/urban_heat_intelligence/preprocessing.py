from __future__ import annotations

import statistics
from .schemas import PixelObservation, SceneAcquisition, ScreenedPixelMetrics


# Landsat Collection 2 Level-2 QA_PIXEL bit positions
QA_BIT_DILATED_CLOUD = 1 << 1
QA_BIT_CIRRUS = 1 << 2
QA_BIT_CLOUD = 1 << 3
QA_BIT_CLOUD_SHADOW = 1 << 4
QA_BIT_SNOW = 1 << 5
QA_BIT_WATER = 1 << 7

QA_MASK_EXCLUDE = (
    QA_BIT_DILATED_CLOUD
    | QA_BIT_CIRRUS
    | QA_BIT_CLOUD
    | QA_BIT_CLOUD_SHADOW
    | QA_BIT_SNOW
    | QA_BIT_WATER
)


def is_pixel_clear_land(qa_pixel: int) -> bool:
    """Return True when Landsat C2 QA_PIXEL indicates cloud-free, shadow-free, non-water land."""
    return (qa_pixel & QA_MASK_EXCLUDE) == 0


def kelvin_to_celsius(temp_k: float) -> float:
    """Convert Kelvin to degrees Celsius while preserving precision."""
    return temp_k - 273.15


def compute_normalized_difference(band_a: float, band_b: float) -> float:
    """Compute normalized difference (band_a - band_b) / (band_a + band_b), clamped to [-1, 1]."""
    denom = band_a + band_b
    if abs(denom) < 1e-9:
        return 0.0
    val = (band_a - band_b) / denom
    return max(-1.0, min(1.0, val))


def compute_ndvi(sr_b5_nir: float, sr_b4_red: float) -> float:
    """Normalized Difference Vegetation Index: (NIR - Red) / (NIR + Red)."""
    return compute_normalized_difference(sr_b5_nir, sr_b4_red)


def compute_ndbi(sr_b6_swir1: float, sr_b5_nir: float) -> float:
    """Normalized Difference Built-up Index: (SWIR1 - NIR) / (SWIR1 + NIR)."""
    return compute_normalized_difference(sr_b6_swir1, sr_b5_nir)


def _has_valid_bands(px: PixelObservation) -> bool:
    return (
        px.st_b10_k is not None
        and px.sr_b4_red is not None
        and px.sr_b5_nir is not None
        and px.sr_b6_swir1 is not None
        and 220.0 <= px.st_b10_k <= 350.0
    )


def preprocess_scenes(
    scenes: list[SceneAcquisition],
) -> tuple[list[ScreenedPixelMetrics], dict[str, int]]:
    """Screen QA flags, convert physical units, compute indices, and derive per-scene UHI anomalies."""
    if not scenes:
        raise ValueError("At least one scene acquisition is required.")

    qa_stats = {
        "total_pixel_observations": 0,
        "excluded_cloud_shadow_water": 0,
        "excluded_missing_or_out_of_range": 0,
        "retained_clear_land_pixels": 0,
    }

    all_screened: list[ScreenedPixelMetrics] = []

    for scene in scenes:
        intermediate: list[tuple[PixelObservation, float, float | None, float, float]] = []
        rural_temps: list[float] = []
        all_land_temps: list[float] = []

        for px in scene.pixels:
            qa_stats["total_pixel_observations"] += 1
            if px.zone == "water" or not is_pixel_clear_land(px.qa_pixel):
                qa_stats["excluded_cloud_shadow_water"] += 1
                continue
            if not _has_valid_bands(px):
                qa_stats["excluded_missing_or_out_of_range"] += 1
                continue

            assert px.st_b10_k is not None
            assert px.sr_b4_red is not None
            assert px.sr_b5_nir is not None
            assert px.sr_b6_swir1 is not None

            lst_c = kelvin_to_celsius(px.st_b10_k)
            modis_c = kelvin_to_celsius(px.modis_lst_k) if px.modis_lst_k is not None else None
            ndvi = compute_ndvi(px.sr_b5_nir, px.sr_b4_red)
            ndbi = compute_ndbi(px.sr_b6_swir1, px.sr_b5_nir)

            intermediate.append((px, lst_c, modis_c, ndvi, ndbi))
            all_land_temps.append(lst_c)
            if px.zone == "rural_buffer":
                rural_temps.append(lst_c)

        if not intermediate:
            continue

        baseline_rural_c = (
            statistics.mean(rural_temps)
            if rural_temps
            else statistics.quantiles(all_land_temps, n=4)[0] if len(all_land_temps) >= 4 else min(all_land_temps)
        )

        for px, lst_c, modis_c, ndvi, ndbi in intermediate:
            qa_stats["retained_clear_land_pixels"] += 1
            all_screened.append(
                ScreenedPixelMetrics(
                    scene_id=scene.scene_id,
                    acquisition_date=scene.acquisition_date,
                    cell_id=px.cell_id,
                    row=px.row,
                    col=px.col,
                    lat=px.lat,
                    lon=px.lon,
                    zone=px.zone,
                    neighborhood=px.neighborhood,
                    lst_c=round(lst_c, 3),
                    modis_lst_c=round(modis_c, 3) if modis_c is not None else None,
                    ndvi=round(ndvi, 4),
                    ndbi=round(ndbi, 4),
                    uhi_delta_c=round(lst_c - baseline_rural_c, 3),
                )
            )

    if not all_screened:
        raise ValueError("No clear-sky land pixels remained after QA_PIXEL screening.")

    return all_screened, qa_stats

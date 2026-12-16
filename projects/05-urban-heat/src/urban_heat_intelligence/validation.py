from __future__ import annotations

import math
import statistics

from .schemas import (
    ScreenedPixelMetrics,
    StationAirTempRecord,
    StationComparisonRow,
    ValidationReport,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 points."""
    r_earth = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return 2.0 * r_earth * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def validate_lst_against_stations(
    screened_pixels: list[ScreenedPixelMetrics],
    stations: list[StationAirTempRecord] | None,
    max_match_distance_km: float = 5.0,
) -> ValidationReport:
    """Compare satellite skin LST against independent 2 m weather-station air temperature."""
    if not stations:
        return ValidationReport(
            matched_pairs=0,
            mean_skin_lst_c=None,
            mean_air_temp_2m_c=None,
            mean_skin_minus_air_bias_c=None,
            mae_c=None,
            rmse_c=None,
            quality_gate_passed=False,
            gate_notes=[
                "No independent 2 m weather-station air-temperature records supplied.",
                "Skin LST is radiative surface temperature and must not be interpreted as 2 m air temperature.",
            ],
            comparisons=[],
        )

    by_date: dict[str, list[ScreenedPixelMetrics]] = {}
    for px in screened_pixels:
        by_date.setdefault(px.acquisition_date, []).append(px)

    comparisons: list[StationComparisonRow] = []
    for st in stations:
        candidates = by_date.get(st.acquisition_date, [])
        if not candidates:
            continue
        nearest = min(candidates, key=lambda p: haversine_km(st.lat, st.lon, p.lat, p.lon))
        dist_km = haversine_km(st.lat, st.lon, nearest.lat, nearest.lon)
        if dist_km > max_match_distance_km:
            continue
        diff = nearest.lst_c - st.air_temp_2m_c
        comparisons.append(
            StationComparisonRow(
                station_id=st.station_id,
                station_name=st.station_name,
                acquisition_date=st.acquisition_date,
                zone=st.zone,
                matched_cell_id=nearest.cell_id,
                distance_km=round(dist_km, 3),
                satellite_skin_lst_c=round(nearest.lst_c, 3),
                station_air_temp_2m_c=round(st.air_temp_2m_c, 3),
                skin_minus_air_diff_c=round(diff, 3),
            )
        )

    if not comparisons:
        return ValidationReport(
            matched_pairs=0,
            mean_skin_lst_c=None,
            mean_air_temp_2m_c=None,
            mean_skin_minus_air_bias_c=None,
            mae_c=None,
            rmse_c=None,
            quality_gate_passed=False,
            gate_notes=[
                f"No station records matched clear-sky satellite acquisitions within {max_match_distance_km} km.",
                "Skin LST remains unvalidated against 2 m air temperature for this query.",
            ],
            comparisons=[],
        )

    mean_lst = statistics.mean(c.satellite_skin_lst_c for c in comparisons)
    mean_air = statistics.mean(c.station_air_temp_2m_c for c in comparisons)
    diffs = [c.skin_minus_air_diff_c for c in comparisons]
    bias = statistics.mean(diffs)
    mae = statistics.mean(abs(d) for d in diffs)
    rmse = math.sqrt(statistics.mean(d * d for d in diffs))

    notes = [
        f"Matched {len(comparisons)} station-overpass pairs within {max_match_distance_km} km.",
        f"Daytime radiative skin LST exceeds 2 m air temperature by {bias:+.2f} °C on average (expected physical skin-air offset).",
        "Satellite skin LST and 2 m screen air temperature are reported as distinct physical quantities.",
    ]

    return ValidationReport(
        matched_pairs=len(comparisons),
        mean_skin_lst_c=round(mean_lst, 3),
        mean_air_temp_2m_c=round(mean_air, 3),
        mean_skin_minus_air_bias_c=round(bias, 3),
        mae_c=round(mae, 3),
        rmse_c=round(rmse, 3),
        quality_gate_passed=True,
        gate_notes=notes,
        comparisons=comparisons,
    )

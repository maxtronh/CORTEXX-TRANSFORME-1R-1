from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from .schemas import BoundingBox, SceneAcquisition, StationAirTempRecord


POWER_DAILY_POINT_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"


class UrbanHeatConnectorError(Exception):
    """Base error for external data connectors."""


class NASAPowerClient:
    """Client for the public NASA POWER Daily Point API (no API key required)."""

    def __init__(self, timeout: float = 15.0, client: httpx.Client | None = None) -> None:
        self.timeout = timeout
        self._client = client

    def fetch_daily_meteorology(
        self,
        lat: float,
        lon: float,
        start_date: str,
        end_date: str,
        parameters: tuple[str, ...] = ("T2M", "T2M_MAX", "T2M_MIN", "RH2M", "ALLSKY_SFC_SW_DWN"),
    ) -> dict[str, Any]:
        """Fetch regional 0.5x0.625 deg daily meteorological context from NASA POWER."""
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise UrbanHeatConnectorError(f"Invalid coordinates: lat={lat}, lon={lon}")

        start_compact = start_date.replace("-", "")
        end_compact = end_date.replace("-", "")
        if len(start_compact) != 8 or len(end_compact) != 8 or start_compact > end_compact:
            raise UrbanHeatConnectorError(f"Invalid date window: {start_date} to {end_date}")

        params = {
            "parameters": ",".join(parameters),
            "community": "SB",
            "longitude": round(lon, 4),
            "latitude": round(lat, 4),
            "start": start_compact,
            "end": end_compact,
            "format": "JSON",
        }

        try:
            if self._client is not None:
                response = self._client.get(POWER_DAILY_POINT_URL, params=params)
            else:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.get(POWER_DAILY_POINT_URL, params=params)
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            raise UrbanHeatConnectorError(f"NASA POWER HTTP error: {exc}") from exc
        except ValueError as exc:
            raise UrbanHeatConnectorError("NASA POWER returned invalid JSON") from exc

        parameter_block = payload.get("properties", {}).get("parameter", {})
        if not parameter_block:
            raise UrbanHeatConnectorError("NASA POWER response missing properties.parameter block")

        dates = sorted(next(iter(parameter_block.values())).keys())
        records: list[dict[str, Any]] = []
        for date_key in dates:
            iso_date = f"{date_key[:4]}-{date_key[4:6]}-{date_key[6:8]}"
            row: dict[str, Any] = {"date": iso_date}
            for param_name in parameters:
                val = parameter_block.get(param_name, {}).get(date_key)
                row[param_name] = None if val in (-999, -999.0) else val
            records.append(row)

        return {
            "source": "NASA POWER Daily API v2 (MERRA-2 / CERES)",
            "url": POWER_DAILY_POINT_URL,
            "spatial_resolution": "0.5 deg x 0.625 deg grid (regional background only)",
            "query": {
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "start_date": start_date,
                "end_date": end_date,
                "parameters": list(parameters),
            },
            "records": records,
            "caveat": "0.5-degree grid represents regional background meteorology, not intra-urban microclimates.",
        }


def default_fixture_path() -> Path:
    return Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "nagpur_pilot_fixture.json"


def load_nagpur_pilot_fixture(
    fixture_path: Path | None = None,
) -> tuple[str, BoundingBox, list[SceneAcquisition], list[StationAirTempRecord]]:
    """Load the explicitly synthetic multi-summer Nagpur pilot dataset for offline testing and demos."""
    path = fixture_path or default_fixture_path()
    raw = json.loads(path.read_text(encoding="utf-8"))
    bbox = BoundingBox(**raw["bbox"])
    scenes = [SceneAcquisition(**s) for s in raw["scenes"]]
    stations = [StationAirTempRecord(**st) for st in raw["stations"]]
    return raw["study_area_name"], bbox, scenes, stations

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
OPENAQ_URL = "https://api.openaq.org/v3"
PRODUCTS = {
    "OMNO2": {
        "short_name": "OMNO2", "version": "004",
        "label": "Aura OMI tropospheric NO2 column",
        "measurement": "Vertical column density",
        "warning": "Column NO2 is not near-surface NO2 or PM2.5.",
        "provider": "NASA GES DISC",
    },
    "MCD19A2": {
        "short_name": "MCD19A2", "version": "061",
        "label": "MODIS MAIAC aerosol optical depth",
        "measurement": "Aerosol optical depth (AOD)",
        "warning": "AOD is a column optical measure, not direct ground-level PM2.5.",
        "provider": "NASA LP DAAC",
    },
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(timeout=httpx.Timeout(25.0, connect=8.0), follow_redirects=True)
    yield
    await app.state.http.aclose()

app = FastAPI(
    title="CORTEXX Project 06 — Air Quality Intelligence",
    version=__version__,
    description="Live NASA satellite catalogue discovery and OpenAQ ground-monitor observations. No fabricated readings.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")

@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok", "project_id": "06",
        "service": "air-quality-intelligence", "version": __version__,
        "openaq_key_configured": bool(os.getenv("OPENAQ_API_KEY")),
        "data_policy": "live-source-only; no synthetic observations",
    }

@app.get("/api/products")
async def products() -> dict:
    return {"products": list(PRODUCTS.values())}

@app.get("/api/satellite/granules")
async def satellite_granules(
    product: Literal["OMNO2", "MCD19A2"] = "OMNO2",
    west: Annotated[float, Query(ge=-180, le=180)] = -180,
    south: Annotated[float, Query(ge=-90, le=90)] = -90,
    east: Annotated[float, Query(ge=-180, le=180)] = 180,
    north: Annotated[float, Query(ge=-90, le=90)] = 90,
    start: date | None = None,
    end: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> dict:
    if west >= east or south >= north:
        raise HTTPException(422, "Bounding box must have west < east and south < north.")
    if start and end and start > end:
        raise HTTPException(422, "Start date must not be after end date.")
    spec = PRODUCTS[product]
    params: dict[str, str | int] = {
        "short_name": spec["short_name"], "version": spec["version"],
        "bounding_box": f"{west},{south},{east},{north}",
        "page_size": limit, "sort_key": "-start_date",
    }
    if start or end:
        params["temporal"] = (
            f"{start.isoformat() if start else ''}T00:00:00Z,"
            f"{end.isoformat() if end else ''}T23:59:59Z"
        )
    try:
        response = await app.state.http.get(CMR_URL, params=params)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f"NASA CMR catalogue request failed: {exc}") from exc
    entries = payload.get("feed", {}).get("entry", [])
    granules = []
    for entry in entries:
        links = [
            link.get("href") for link in entry.get("links", [])
            if link.get("href") and not link.get("inherited")
        ]
        granules.append({
            "id": entry.get("id"), "title": entry.get("title"),
            "producer_granule_id": entry.get("producer_granule_id"),
            "time_start": entry.get("time_start"), "time_end": entry.get("time_end"),
            "updated": entry.get("updated"), "orbit": entry.get("orbit"),
            "day_night_flag": entry.get("day_night_flag"),
            "cloud_cover": entry.get("cloud_cover"), "links": links[:5],
        })
    return {
        "source": "NASA Common Metadata Repository", "retrieved_from": CMR_URL,
        "product": spec, "query": params, "granule_count": len(granules),
        "granules": granules,
        "limitations": [spec["warning"], "Catalogue discovery does not download or process science files."],
    }

def openaq_headers() -> dict[str, str]:
    key = os.getenv("OPENAQ_API_KEY")
    if not key:
        raise HTTPException(503, "OpenAQ API key is not configured. Set OPENAQ_API_KEY in the server environment.")
    return {"X-API-Key": key, "Accept": "application/json"}

@app.get("/api/ground/locations")
async def ground_locations(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    radius: Annotated[int, Query(ge=100, le=25000)] = 10000,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> dict:
    params = {"coordinates": f"{lat},{lon}", "radius": radius, "limit": limit, "page": 1}
    try:
        response = await app.state.http.get(
            OPENAQ_URL + "/locations", params=params, headers=openaq_headers()
        )
        response.raise_for_status()
        payload = response.json()
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"OpenAQ returned HTTP {exc.response.status_code}.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f"OpenAQ locations request failed: {exc}") from exc
    locations = []
    for item in payload.get("results", []):
        coords = item.get("coordinates") or {}
        locations.append({
            "id": item.get("id"), "name": item.get("name"),
            "locality": item.get("locality"),
            "country": (item.get("country") or {}).get("name"),
            "latitude": coords.get("latitude"), "longitude": coords.get("longitude"),
            "is_monitor": item.get("isMonitor"), "is_mobile": item.get("isMobile"),
            "timezone": item.get("timezone"),
            "provider": (item.get("provider") or {}).get("name"),
            "owner": (item.get("owner") or {}).get("name"),
        })
    return {
        "source": "OpenAQ API v3", "retrieved_from": OPENAQ_URL + "/locations",
        "query": params, "count": len(locations), "locations": locations,
        "notice": "OpenAQ coverage is incomplete; an empty result does not mean clean air or no monitors exist.",
    }

@app.get("/api/ground/locations/{location_id}/latest")
async def latest_at_location(location_id: int) -> dict:
    try:
        response = await app.state.http.get(
            OPENAQ_URL + f"/locations/{location_id}/latest",
            params={"limit": 100}, headers=openaq_headers(),
        )
        response.raise_for_status()
        payload = response.json()
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"OpenAQ returned HTTP {exc.response.status_code}.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f"OpenAQ latest-measurements request failed: {exc}") from exc
    readings = []
    for item in payload.get("results", []):
        parameter = item.get("parameter") or {}
        period = item.get("period") or {}
        dt = period.get("datetimeTo") or period.get("datetimeFrom") or {}
        readings.append({
            "value": item.get("value"), "unit": item.get("unit"),
            "parameter": parameter.get("name"),
            "display_name": parameter.get("displayName"),
            "datetime_utc": dt.get("utc"),
            "sensor_id": item.get("sensorsId"), "location_id": item.get("locationsId"),
        })
    return {
        "source": "OpenAQ API v3", "location_id": location_id,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "count": len(readings), "readings": readings,
        "notice": "Latest sensor readings are not necessarily synchronous across pollutants or stations.",
    }

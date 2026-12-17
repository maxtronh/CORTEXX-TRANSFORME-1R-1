"""HTTP API for NEO Analytics, backed by the existing JPL clients."""

from typing import Any

from fastapi import FastAPI, HTTPException, Query

from ..client import CADClient, NEOAPIError, SBDBClient
from ..models.cad import CADRequest, CADResponse
from ..models.sbdb import SBDBRequest, SBDBResponse
from .persistence import router as persistence_router

app = FastAPI(
    title="NEO Analytics API",
    version="0.1.0",
    description="Scientific small-body data API backed by NASA/JPL SBDB and CAD.",
)


@app.get("/api/v1/health", tags=["system"])
def health() -> dict[str, str]:
    """Report process health; this does not imply upstream JPL availability."""
    return {"status": "ok", "service": "neo-analytics-api", "upstream": "not_checked"}


@app.get("/api/v1/sources", tags=["provenance"])
def sources() -> list[dict[str, str]]:
    """Describe authoritative upstream data sources used by this service."""
    return [
        {
            "id": "jpl-sbdb",
            "name": "NASA/JPL Small-Body Database API",
            "url": "https://ssd-api.jpl.nasa.gov/doc/sbdb.html",
            "purpose": "Small-body identifiers, orbital elements, and physical parameters",
        },
        {
            "id": "jpl-cad",
            "name": "NASA/JPL Close Approach Data API",
            "url": "https://ssd-api.jpl.nasa.gov/doc/cad.html",
            "purpose": "Published close-approach records and associated measurements",
        },
    ]


def _upstream_error(exc: NEOAPIError) -> HTTPException:
    """Translate upstream client errors without leaking response internals."""
    return HTTPException(
        status_code=502,
        detail={"code": "upstream_data_error", "message": exc.message},
    )


@app.get("/api/v1/objects/{designation}", response_model=SBDBResponse, tags=["objects"])
def get_object(designation: str) -> SBDBResponse:
    """Fetch a small-body record with physical and close-approach source fields."""
    try:
        request = SBDBRequest(sstr=designation, phys_par=True, ca=True)
        with SBDBClient() as client:
            return client.query(request)
    except NEOAPIError as exc:
        raise _upstream_error(exc) from exc


@app.get("/api/v1/approaches", response_model=CADResponse, tags=["approaches"])
def get_earth_approaches(
    date_min: str | None = Query(default=None, description="JPL CAD lower date bound"),
    date_max: str | None = Query(default=None, description="JPL CAD upper date bound"),
    dist_max: str | None = Query(default=None, description="Maximum nominal distance in CAD units"),
    limit: int = Query(default=25, ge=1, le=500),
    limit_from: int | None = Query(default=None, alias="limit-from", ge=1),
) -> CADResponse:
    """Fetch Earth close approaches; limit-from follows JPL's 1-based indexing."""
    try:
        request = CADRequest(
            body="Earth", date_min=date_min, date_max=date_max,
            dist_max=dist_max, limit=limit, limit_from=limit_from,
        )
        with CADClient() as client:
            return client.query(request)
    except NEOAPIError as exc:
        raise _upstream_error(exc) from exc


@app.get("/api/v1/metadata", tags=["provenance"])
def metadata() -> dict[str, Any]:
    """Expose service-level scientific and provenance conventions."""
    return {
        "data_sources": ["jpl-sbdb", "jpl-cad"],
        "uncertainty_policy": "Preserve source uncertainty fields; do not infer missing values.",
        "prediction_policy": "No impact probability or risk prediction is calculated by this API.",
        "provenance_fields": ["api_version", "request_timestamp", "request_params"],
    }


app.include_router(persistence_router)

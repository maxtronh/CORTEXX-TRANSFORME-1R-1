from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.schemas.health import HealthResponse
from app.settings import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Dashboard API liveness",
    description="Returns dashboard-api liveness. Not a scientific result. M1 offline.",
)
def health(
    _settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    # M1 dashboard-api is offline; contract is exactly {"status":"ok","offline":true}.
    # `_settings` injected via Annotated (no `Depends`-in-default; no scientific data).
    return HealthResponse(status="ok", offline=True)

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.schemas.overview import OverviewResponse
from app.services.overview import build_overview
from app.settings import Settings, get_settings

router = APIRouter(tags=["overview"])


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="Read-only dashboard overview",
    description=(
        "Composes repository, milestone-snapshot, governance, and dataset-registry facts. "
        "Optional sources degrade to null with explicit warnings. Not a scientific result."
    ),
)
def overview(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> OverviewResponse:
    response.headers["Cache-Control"] = "no-store"
    return build_overview(settings=settings)

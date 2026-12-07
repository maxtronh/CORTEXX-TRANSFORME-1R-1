from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Dashboard API liveness. Not a scientific result."""

    status: Literal["ok"] = "ok"
    offline: bool = True

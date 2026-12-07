from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class OverviewApiInfo(BaseModel):
    """Dashboard API identity and mode. Not a scientific result."""

    status: Literal["ok"] = "ok"
    version: str
    environment: str
    offline: bool


class OverviewRepositoryInfo(BaseModel):
    """Repository identity read from the local Git working tree."""

    source: Literal["git"] = "git"
    branch: str | None = None
    head: str | None = None
    head_short: str | None = None


class OverviewFreshness(BaseModel):
    """Snapshot freshness relative to the current repository HEAD."""

    state: Literal["current", "stale", "unknown"]
    current_head: str | None = None


class OverviewMilestone(BaseModel):
    """Whitelisted milestone fields only; notes, metrics, and evidence are excluded.

    ``pushed`` is tri-state: ``True``/``False`` only when the source records it;
    ``None`` means the source did not record a push state.
    """

    id: str
    title: str
    status: str
    verdict: str | None = None
    pushed: bool | None = None
    depends_on: list[str] = Field(default_factory=list)


class OverviewMilestoneCounts(BaseModel):
    total: int
    by_status: dict[str, int]


class OverviewMemoryInfo(BaseModel):
    """Milestone snapshot summary from PROJECT_MEMORY/TASK_GRAPH.json."""

    source: str
    schema_version: str | None = None
    updated_at: str | None = None
    snapshot_head: str | None = None
    freshness: OverviewFreshness
    milestones: list[OverviewMilestone] = Field(default_factory=list)
    counts: OverviewMilestoneCounts


class OverviewGovernanceInfo(BaseModel):
    """Whitelisted execution-policy fields. Lease identifiers are not exposed."""

    source: str
    sequence: list[str] = Field(default_factory=list)
    parallel_execution_allowed: bool
    active_lease: bool


class OverviewDatasetInfo(BaseModel):
    """Dataset registry counts using the exact source status strings."""

    source: str
    total: int
    by_status: dict[str, int]


class OverviewEngineInfo(BaseModel):
    """Configuration fact only; no engine adapter is imported or probed."""

    state: Literal["not_connected"] = "not_connected"
    queries_enabled: bool = False


class OverviewWarning(BaseModel):
    """Explicit degraded/unavailable source state. Never a fabricated value."""

    code: str
    source: str
    message: str


class OverviewResponse(BaseModel):
    """Read-only Overview payload. Optional sources may be null with warnings."""

    generated_at: datetime
    api: OverviewApiInfo
    repository: OverviewRepositoryInfo | None = None
    memory: OverviewMemoryInfo | None = None
    governance: OverviewGovernanceInfo | None = None
    datasets: OverviewDatasetInfo | None = None
    engine: OverviewEngineInfo = Field(default_factory=OverviewEngineInfo)
    warnings: list[OverviewWarning] = Field(default_factory=list)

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


class ProjectRegisterEntry(BaseModel):
    """Verbatim canonical project register fields plus render-only qualification."""

    project_id: str
    project_name: str
    scientific_domain: str
    objective: str
    scope: str
    historical_attribution: str
    wave: int
    owner_execution_mode: Literal["owner-led"]
    implementation_status: Literal["NOT_STARTED", "IMPLEMENTATION_IN_PROGRESS", "IMPLEMENTED"]
    dataset_audit_status: Literal["NOT_STARTED", "DATA_AUDIT_PENDING", "DATA_AUDITED", "BLOCKED"]
    baseline_status: Literal["NOT_STARTED", "IN_PROGRESS", "REPRODUCIBLE"]
    validation_status: Literal["NOT_STARTED", "IN_PROGRESS", "NOT_APPLICABLE"]
    uncertainty_status: Literal["NOT_STARTED", "IN_PROGRESS", "NOT_APPLICABLE"]
    test_status: Literal["NOT_STARTED", "PARTIAL", "TESTED", "BLOCKED"]
    api_status: Literal["NOT_STARTED", "PROTOTYPE", "VERIFIED"]
    dashboard_status: Literal["NOT_STARTED", "INTEGRATED", "VERIFIED"]
    docs_status: Literal["MINIMAL", "PARTIAL", "COMPLETE", "STALE"]
    review_status: Literal["NOT_STARTED", "IN_REVIEW", "REVIEWED"]
    pr_status: Literal["NONE", "OPEN", "CHANGES_REQUESTED", "APPROVED", "MERGED", "CLOSED"]
    merge_status: Literal["NOT_MERGED", "MERGED_TO_MAIN"]
    current_blocker: str
    next_task: str
    evidence_reference: str
    last_verified: str
    evidence_sources: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    scientific_validation: Literal[False] = False


class ProjectRegisterInfo(BaseModel):
    source: str
    total: int
    projects: list[ProjectRegisterEntry]


class DatasetRegisterEntry(BaseModel):
    """Verbatim canonical dataset register fields plus render-only qualification."""

    dataset_id: str
    project_id: str
    historical_attribution: str
    provider: str
    dataset_product: str
    version_collection: str
    official_url: str
    access_method: str
    access_status: Literal["open", "registration", "restricted", "unknown"]
    spatial_resolution: str
    temporal_resolution: str
    coverage: str
    variables_units: str
    format: str
    ground_truth_source: str
    ground_truth_available: Literal["yes", "no", "unknown"]
    usage_terms_citation: str
    license: str
    access_verified: Literal["yes", "no", "unknown"]
    sample_verified: Literal["yes", "no", "unknown"]
    license_verified: Literal["yes", "no", "unknown"]
    date_accessed: str
    last_verified: str
    provenance_reference: str
    notes: str
    status: Literal["candidate", "conditional", "no_go", "blocked", "retired"]
    provenance_sources: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)


class OverviewDatasetInfo(BaseModel):
    """Dataset registry counts + canonical rows using exact source status strings."""

    source: str
    total: int
    by_status: dict[str, int]
    records: list[DatasetRegisterEntry] = Field(default_factory=list)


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
    projects: ProjectRegisterInfo | None = None
    datasets: OverviewDatasetInfo | None = None
    engine: OverviewEngineInfo = Field(default_factory=OverviewEngineInfo)
    warnings: list[OverviewWarning] = Field(default_factory=list)

from __future__ import annotations

import csv
import json
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.schemas.overview import (
    DatasetRegisterEntry,
    OverviewApiInfo,
    OverviewDatasetInfo,
    OverviewFreshness,
    OverviewGovernanceInfo,
    OverviewMemoryInfo,
    OverviewMilestone,
    OverviewMilestoneCounts,
    OverviewRepositoryInfo,
    OverviewResponse,
    OverviewWarning,
    ProjectRegisterEntry,
    ProjectRegisterInfo,
)
from app.services.paths import (
    AGENT_STATE_RELATIVE,
    DATASET_REGISTER_RELATIVE,
    PROJECT_REGISTER_RELATIVE,
    TASK_GRAPH_RELATIVE,
    get_repo_root,
    resolve_repo_file,
)
from app.settings import Settings

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,254}$")
_GIT_TIMEOUT_SECONDS = 2

PROJECT_REGISTER_COLUMNS = [
    "project_id",
    "project_name",
    "scientific_domain",
    "objective",
    "scope",
    "historical_attribution",
    "wave",
    "owner_execution_mode",
    "implementation_status",
    "dataset_audit_status",
    "baseline_status",
    "validation_status",
    "uncertainty_status",
    "test_status",
    "api_status",
    "dashboard_status",
    "docs_status",
    "review_status",
    "pr_status",
    "merge_status",
    "current_blocker",
    "next_task",
    "evidence_reference",
    "last_verified",
]

DATASET_REGISTER_COLUMNS = [
    "dataset_id",
    "project_id",
    "historical_attribution",
    "provider",
    "dataset_product",
    "version_collection",
    "official_url",
    "access_method",
    "access_status",
    "spatial_resolution",
    "temporal_resolution",
    "coverage",
    "variables_units",
    "format",
    "ground_truth_source",
    "ground_truth_available",
    "usage_terms_citation",
    "license",
    "access_verified",
    "sample_verified",
    "license_verified",
    "date_accessed",
    "last_verified",
    "provenance_reference",
    "notes",
    "status",
]

SCIENTIFIC_DOMAINS = {"astronomy", "climate", "earth-observation", "energy", "hazard", "health", "urban"}
IMPLEMENTATION_STATUSES = {"NOT_STARTED", "IMPLEMENTATION_IN_PROGRESS", "IMPLEMENTED"}
DATASET_AUDIT_STATUSES = {"NOT_STARTED", "DATA_AUDIT_PENDING", "DATA_AUDITED", "BLOCKED"}
BASELINE_STATUSES = {"NOT_STARTED", "IN_PROGRESS", "REPRODUCIBLE"}
VALIDATION_STATUSES = {"NOT_STARTED", "IN_PROGRESS", "VALIDATED", "NOT_APPLICABLE"}
UNCERTAINTY_STATUSES = {"NOT_STARTED", "IN_PROGRESS", "QUANTIFIED", "NOT_APPLICABLE"}
TEST_STATUSES = {"NOT_STARTED", "PARTIAL", "TESTED", "BLOCKED"}
API_STATUSES = {"NOT_STARTED", "PROTOTYPE", "VERIFIED"}
DASHBOARD_STATUSES = {"NOT_STARTED", "INTEGRATED", "VERIFIED"}
DOCS_STATUSES = {"MINIMAL", "PARTIAL", "COMPLETE", "STALE"}
REVIEW_STATUSES = {"NOT_STARTED", "IN_REVIEW", "REVIEWED"}
PR_STATUSES = {"NONE", "OPEN", "CHANGES_REQUESTED", "APPROVED", "MERGED", "CLOSED"}
MERGE_STATUSES = {"NOT_MERGED", "MERGED_TO_MAIN"}
DATASET_STATUSES = {"candidate", "conditional", "no_go", "blocked", "retired"}
ACCESS_STATUSES = {"open", "registration", "restricted", "unknown"}
VERIFICATION_VALUES = {"yes", "no", "unknown"}

P07_DESCRIPTIVE_ONLY_BOUNDARY = (
    "P07 NEO is descriptive-only: it retrieves and reports SBDB/CAD fields and computed close approaches; "
    "it makes no impact-probability, warning, predictive, or operational claim."
)
P07_SENTRY_PHA_CAVEAT = (
    "JPL-source data only; no P07 impact-probability, warning, predictive, or operational claim."
)
NOT_SCIENTIFICALLY_VALIDATED = "Not scientifically validated"
P07_SENTRY_PHA_OUTPUTS = [
    "Sentry",
    "PHA",
    "Potentially Hazardous",
    "Sentry impact risk data",
    "IP",
    "TS",
    "PS",
    "sigma",
    "get_with_sentry",
    "get_pha_approaches",
    "SBDBSentry",
    "CADRequest.pha",
]
UNKNOWN_MARKERS = {"unknown", "VERIFY", "not selected", "product-specific", "not verified", "not inferred", "unverified"}


@dataclass(frozen=True)
class GitState:
    """Validated local Git identity."""

    branch: str | None
    head: str
    head_short: str


def _warning(code: str, source: str, message: str) -> OverviewWarning:
    return OverviewWarning(code=code, source=source, message=message)


def _short(sha: str) -> str:
    return sha[:7]


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _git_output(repo_root: Path, args: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip()
    return value or None


def read_git_state(repo_root: Path) -> GitState | None:
    """Read HEAD and branch with fixed Git arguments. Never raises to the API."""
    head = _git_output(repo_root, ["rev-parse", "HEAD"])
    if head is None or _SHA_RE.fullmatch(head) is None:
        return None
    branch = _git_output(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if branch is not None:
        if _BRANCH_RE.fullmatch(branch) is None:
            return None
        if branch == "HEAD":
            branch = None
    return GitState(branch=branch, head=head, head_short=_short(head))


def _freshness(snapshot_head: str | None, current_head: str | None) -> OverviewFreshness:
    if snapshot_head is None or current_head is None:
        return OverviewFreshness(state="unknown", current_head=current_head)
    state: Literal["current", "stale"] = "current" if snapshot_head == current_head else "stale"
    return OverviewFreshness(state=state, current_head=current_head)


def _parse_milestones(raw: Any) -> list[OverviewMilestone] | None:
    if not isinstance(raw, list):
        return None
    parsed: list[OverviewMilestone] = []
    for item in raw:
        if not isinstance(item, dict):
            return None
        milestone_id = item.get("id")
        title = item.get("title")
        status = item.get("status")
        if (
            not isinstance(milestone_id, str)
            or not milestone_id.strip()
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(status, str)
            or not status.strip()
        ):
            return None
        verdict = item.get("verdict")
        if verdict is not None and not isinstance(verdict, str):
            return None
        pushed = item.get("pushed")
        if pushed is not None and not isinstance(pushed, bool):
            return None
        depends_on = item.get("depends_on", [])
        if not isinstance(depends_on, list) or not all(isinstance(dep, str) for dep in depends_on):
            return None
        parsed.append(
            OverviewMilestone(
                id=milestone_id,
                title=title,
                status=status,
                verdict=verdict,
                pushed=pushed,
                depends_on=list(depends_on),
            )
        )
    return parsed


def _load_memory(
    repo_root: Path,
    current_head: str | None,
    warnings: list[OverviewWarning],
) -> OverviewMemoryInfo | None:
    path = resolve_repo_file(repo_root, TASK_GRAPH_RELATIVE)
    try:
        with path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        warnings.append(
            _warning("task_graph_missing", TASK_GRAPH_RELATIVE, "Milestone snapshot file is unavailable.")
        )
        return None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        warnings.append(
            _warning("task_graph_invalid", TASK_GRAPH_RELATIVE, "Milestone snapshot could not be read or parsed.")
        )
        return None

    if not isinstance(raw, dict):
        warnings.append(
            _warning("task_graph_invalid", TASK_GRAPH_RELATIVE, "Milestone snapshot has an unexpected shape.")
        )
        return None

    milestones = _parse_milestones(raw.get("milestones"))
    if milestones is None:
        warnings.append(
            _warning("task_graph_invalid", TASK_GRAPH_RELATIVE, "Milestone snapshot has an unexpected shape.")
        )
        return None

    repository = raw.get("repository")
    snapshot_head: str | None = None
    if isinstance(repository, dict):
        candidate = repository.get("head")
        if isinstance(candidate, str) and _SHA_RE.fullmatch(candidate):
            snapshot_head = candidate

    if snapshot_head is None:
        warnings.append(
            _warning(
                "snapshot_head_missing",
                TASK_GRAPH_RELATIVE,
                "Milestone snapshot does not record a valid repository HEAD.",
            )
        )

    freshness = _freshness(snapshot_head, current_head)
    if freshness.state == "stale" and snapshot_head is not None and current_head is not None:
        warnings.append(
            _warning(
                "stale_snapshot",
                TASK_GRAPH_RELATIVE,
                f"Snapshot head {_short(snapshot_head)} differs from repository head {_short(current_head)}.",
            )
        )

    counts = Counter(milestone.status for milestone in milestones)
    return OverviewMemoryInfo(
        source=TASK_GRAPH_RELATIVE,
        schema_version=_optional_string(raw.get("schema_version")),
        updated_at=_optional_string(raw.get("updated_at")),
        snapshot_head=snapshot_head,
        freshness=freshness,
        milestones=milestones,
        counts=OverviewMilestoneCounts(total=len(milestones), by_status=dict(sorted(counts.items()))),
    )


def _load_governance(
    repo_root: Path,
    warnings: list[OverviewWarning],
) -> OverviewGovernanceInfo | None:
    path = resolve_repo_file(repo_root, AGENT_STATE_RELATIVE)
    try:
        with path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        warnings.append(
            _warning("agent_state_missing", AGENT_STATE_RELATIVE, "Governance state file is unavailable.")
        )
        return None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        warnings.append(
            _warning("agent_state_invalid", AGENT_STATE_RELATIVE, "Governance state could not be read or parsed.")
        )
        return None

    policy = raw.get("execution_policy") if isinstance(raw, dict) else None
    if not isinstance(policy, dict):
        warnings.append(
            _warning("agent_state_invalid", AGENT_STATE_RELATIVE, "Governance state has an unexpected shape.")
        )
        return None

    sequence = policy.get("sequence")
    parallel = policy.get("parallel_execution_allowed")
    if not isinstance(sequence, list) or not all(
        isinstance(entry, str) and entry.strip() for entry in sequence
    ):
        warnings.append(
            _warning("agent_state_invalid", AGENT_STATE_RELATIVE, "Governance sequence is malformed.")
        )
        return None
    if not isinstance(parallel, bool):
        warnings.append(
            _warning(
                "agent_state_invalid",
                AGENT_STATE_RELATIVE,
                "Governance parallel-execution flag is malformed.",
            )
        )
        return None

    lease = policy.get("active_lease")
    if lease is None:
        active_lease = False
    elif isinstance(lease, bool):
        active_lease = lease
    elif isinstance(lease, str):
        active_lease = bool(lease.strip())
    elif isinstance(lease, dict):
        active_lease = bool(lease)
    else:
        warnings.append(
            _warning(
                "agent_state_invalid",
                AGENT_STATE_RELATIVE,
                "Governance lease value is malformed.",
            )
        )
        return None

    return OverviewGovernanceInfo(
        source=AGENT_STATE_RELATIVE,
        sequence=list(sequence),
        parallel_execution_allowed=parallel,
        active_lease=active_lease,
    )


def _invalid_register(
    register_name: str,
    code: str,
    message: str,
    warnings: list[OverviewWarning],
    source: str | None = None,
) -> None:
    warnings.append(_warning(code, source or register_name, message))


def _split_sources(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def _safe_repo_file(repo_root: Path, source: str) -> Path | None:
    if source == "" or source.strip() != source or source in {".", ".."}:
        return None
    if source.startswith(("/", "\\")) or "\\" in source or "\x00" in source:
        return None
    if "://" in source or ":" in source or "?" in source or "#" in source:
        return None
    parts = source.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z\d+.-]*:", source):
        return None

    try:
        root = repo_root.resolve()
        candidate = (root / source).resolve()
    except OSError:
        return None
    if candidate == root or root not in candidate.parents:
        return None
    return candidate


def _source_file_exists(repo_root: Path, source: str) -> bool:
    try:
        candidate = _safe_repo_file(repo_root, source)
        return candidate is not None and candidate.is_file()
    except OSError:
        return False


def _read_csv_register(
    path: Path,
    columns: list[str],
    source: str,
    register_name: str,
    warnings: list[OverviewWarning],
) -> list[dict[str, str]] | None:
    invalid_code = register_name + "_invalid"
    schema_code = register_name + "_schema_invalid"
    blank_code = register_name + "_blank"
    missing_code = register_name + "_missing"
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            fieldnames = reader.fieldnames
            if fieldnames != columns:
                _invalid_register(
                    register_name,
                    schema_code,
                    "Register header/order does not match required schema; `status` remains last when required.",
                    warnings,
                    source,
                )
                if source == DATASET_REGISTER_RELATIVE and (not fieldnames or "status" not in fieldnames):
                    _invalid_register(
                        register_name,
                        invalid_code,
                        "Dataset registry is missing the status column.",
                        warnings,
                        source,
                    )
                return None
            rows = list(reader)
    except FileNotFoundError:
        _invalid_register(register_name, missing_code, "Register file is unavailable.", warnings, source)
        return None
    except (OSError, UnicodeDecodeError, csv.Error):
        _invalid_register(register_name, invalid_code, "Register could not be read or parsed.", warnings, source)
        return None

    for row_number, row in enumerate(rows, start=2):
        for column in columns:
            value = row.get(column)
            if value is None or not isinstance(value, str) or value.strip() == "":
                _invalid_register(
                    register_name,
                    blank_code,
                    f"Row {row_number} has blank/missing `{column}`; no value was invented.",
                    warnings,
                    source,
                )
                return None
        if row.get(None):
            _invalid_register(register_name, invalid_code, f"Row {row_number} has extra cells.", warnings, source)
            return None

    return rows


def _project_qualifications(row: dict[str, str]) -> list[str]:
    qualifications = [
        NOT_SCIENTIFICALLY_VALIDATED,
        "Conditional/unknown/no states are not upgraded; historical attribution is not current assignment.",
        (
            "implementation, testing, data audit, review, integration, PR, merge, docs, baseline, validation, uncertainty, "
            "api, dashboard states remain separate; current-packet merge is not historical code delivery."
        ),
    ]
    if row["implementation_status"] == "IMPLEMENTED":
        qualifications.append("IMPLEMENTED means code exists, not scientifically validated.")
    if row["test_status"] == "TESTED":
        qualifications.append("TESTED is test evidence only, not scientific accuracy; scope shown in current_blocker.")
    if row["dataset_audit_status"] == "DATA_AUDITED":
        qualifications.append("DATA_AUDITED means documented conditional audit, not independent scientific validation.")
    if row["docs_status"] == "COMPLETE":
        qualifications.append("docs_status=COMPLETE means documentation coverage, not validation or implementation.")
    if row["review_status"] == "REVIEWED":
        qualifications.append("Review is workflow evidence only; it is not scientific validation.")
    if row["dashboard_status"] == "INTEGRATED":
        qualifications.append("Dashboard integration is not scientific validation.")
    if row["merge_status"] == "MERGED_TO_MAIN":
        qualifications.append("MERGED_TO_MAIN requires actual merge + ancestry; not scientific validation.")
    if row["pr_status"] == "MERGED":
        qualifications.append("PR merged is separate from scientific validation.")
    if row["project_id"] == "01":
        qualifications.append(
            "P01 conditional; implemented + offline tested; live FIRMS/full suite/independent reference/scientific "
            "validation not complete; synthetic test data; no forecast/incident/perimeter verification."
        )
    if row["project_id"] == "02":
        qualifications.append(
            "P02 conditional desk audit; candidate pilot; no crop-yield/field-level/model accuracy."
        )
    if row["project_id"] == "06":
        qualifications.append(
            "P06 historical Delhi NO-GO (2026-11-28) separated from current CONDITIONAL (2026-12-07); no pilot "
            "selected; historical NO-GO does not equal current CONDITIONAL; current CONDITIONAL does not erase history."
        )
    if row["project_id"] == "07":
        qualifications.append(P07_DESCRIPTIVE_ONLY_BOUNDARY)
        qualifications.append(
            "CONDITIONAL GO only reproducible descriptive API prototype; NO-GO impact-prediction/impact-risk; "
            "Sentry/PHA outputs only JPL-source + no P07 impact-probability/warning/predictive/operational claim."
        )
        qualifications.append(P07_SENTRY_PHA_CAVEAT)
    return qualifications


def _dataset_qualifications(row: dict[str, str]) -> list[str]:
    qualifications = [
        NOT_SCIENTIFICALLY_VALIDATED,
        "conditional on named gaps is not go; conditional is not scientific validation.",
        (
            "unknown = not recorded / not verified / cannot assess; no = no / not acquired / not verified as required; "
            "not selected, VERIFY, product-specific, not inferred, unverified remain explicit; no does not prove absence; "
            "unknown does not mean no; not verified isn't verified; not selected isn't not required."
        ),
        (
            "access_verified, sample_verified, license_verified, ground_truth_available, license, evidence, provenance, "
            "source, official_url, usage_terms, version, format, resolution, coverage, QA, units, matching are separate."
        ),
        (
            "last_verified and date_accessed aren't scientific validation; date_accessed=unknown isn't today; license=unknown; "
            "license not verified; ground truth not verified; no invented values."
        ),
    ]
    if row["status"] == "conditional":
        qualifications.append("conditional source status; no scientific validation inferred.")
    if row["project_id"] == "07":
        qualifications.append(P07_DESCRIPTIVE_ONLY_BOUNDARY)
        qualifications.append(P07_SENTRY_PHA_CAVEAT)
        qualifications.append("P07 Sentry/PHA outputs are retained only with explicit qualification; no warning.")
    return qualifications


def _unknown_fields(row: dict[str, str]) -> list[str]:
    unknown_fields: list[str] = []
    for field, value in row.items():
        if field is None or value is None:
            continue
        normalized = value.strip().lower()
        if (
            normalized in UNKNOWN_MARKERS
            or "verify" in normalized
            or "not selected" in normalized
            or "product-specific" in normalized
            or "not pinned" in normalized
        ):
            unknown_fields.append(field)
    return unknown_fields


def _load_projects(repo_root: Path, warnings: list[OverviewWarning]) -> ProjectRegisterInfo | None:
    source = PROJECT_REGISTER_RELATIVE
    path = resolve_repo_file(repo_root, source)
    raw_rows = _read_csv_register(path, PROJECT_REGISTER_COLUMNS, source, "project_register", warnings)
    if raw_rows is None:
        return None

    rows: list[dict[str, str]] = raw_rows
    ids = [row["project_id"] for row in rows]
    expected_ids = [f"{number:02d}" for number in range(1, 21)]
    if len(rows) != 20 or sorted(ids) != expected_ids or len(set(ids)) != len(ids):
        _invalid_register(
            "project_register",
            "project_register_id_invalid",
            "Expected unique project IDs 01-20 and 20 data rows.",
            warnings,
            source,
        )
        return None

    enum_fields = [
        ("scientific_domain", SCIENTIFIC_DOMAINS),
        ("implementation_status", IMPLEMENTATION_STATUSES),
        ("dataset_audit_status", DATASET_AUDIT_STATUSES),
        ("baseline_status", BASELINE_STATUSES),
        ("validation_status", VALIDATION_STATUSES),
        ("uncertainty_status", UNCERTAINTY_STATUSES),
        ("test_status", TEST_STATUSES),
        ("api_status", API_STATUSES),
        ("dashboard_status", DASHBOARD_STATUSES),
        ("docs_status", DOCS_STATUSES),
        ("review_status", REVIEW_STATUSES),
        ("pr_status", PR_STATUSES),
        ("merge_status", MERGE_STATUSES),
    ]
    for row in rows:
        project_id = row["project_id"]
        # P01-X02: the exact prohibited token must be detected before generic
        # enum rejection so the deterministic scientific-overclaim code wins.
        if any(value == "SCIENTIFICALLY_VALIDATED" for value in row.values()):
            _invalid_register(
                "project_register",
                "project_register_scientific_overclaim",
                f"{project_id} has forbidden SCIENTIFICALLY_VALIDATED.",
                warnings,
                source,
            )
            return None
        for field, allowed in enum_fields:
            if row[field] not in allowed:
                _invalid_register(
                    "project_register",
                    "project_register_enum_invalid",
                    f"{project_id} has invalid `{field}` value {row[field]!r}.",
                    warnings,
                    source,
                )
                return None
        if row["owner_execution_mode"] != "owner-led":
            _invalid_register(
                "project_register", "project_register_enum_invalid", f"{project_id} owner mode invalid.", warnings, source
            )
            return None
        try:
            wave = int(row["wave"])
        except ValueError:
            _invalid_register(
                "project_register", "project_register_enum_invalid", f"{project_id} wave invalid.", warnings, source
            )
            return None
        if wave < 1 or wave > 5 or str(wave) != row["wave"]:
            _invalid_register(
                "project_register", "project_register_enum_invalid", f"{project_id} wave must be 1-5.", warnings, source
            )
            return None
        if row["validation_status"] == "VALIDATED":
            _invalid_register(
                "project_register",
                "project_register_scientific_overclaim",
                f"{project_id} has VALIDATED without independently supported evidence.",
                warnings,
                source,
            )
            return None
        if row["uncertainty_status"] == "QUANTIFIED":
            _invalid_register(
                "project_register",
                "project_register_scientific_overclaim",
                f"{project_id} has QUANTIFIED without independently supported evidence.",
                warnings,
                source,
            )
            return None
        for evidence_source in _split_sources(row["evidence_reference"]):
            if not _source_file_exists(repo_root, evidence_source):
                _invalid_register(
                    "project_register",
                    "project_register_evidence_missing",
                    f"{project_id} evidence source is missing or not a safe repo-relative file: {evidence_source}.",
                    warnings,
                    source,
                )
                return None

    implemented = sorted(row["project_id"] for row in rows if row["implementation_status"] == "IMPLEMENTED")
    data_audited = sorted(row["project_id"] for row in rows if row["dataset_audit_status"] == "DATA_AUDITED")
    tested = sorted(row["project_id"] for row in rows if row["test_status"] == "TESTED")
    if implemented != ["01", "07"] or data_audited != ["01", "02", "06", "07"] or tested != ["01", "07"]:
        _invalid_register(
            "project_register",
            "project_register_scientific_overclaim",
            "P01/P02/P06/P07/P07-only status invariants failed; no scientific promotion.",
            warnings,
            source,
        )
        return None

    by_id = {row["project_id"]: row for row in rows}
    p06 = by_id["06"]
    if "Delhi" not in p06["current_blocker"] or "NO-GO" not in p06["current_blocker"] or "CONDITIONAL" not in p06[
        "current_blocker"
    ]:
        _invalid_register("project_register", "p06_status_split_missing", "P06 historical/current split missing.", warnings, source)
        return None
    # Exact whole-element membership: a suffix decoy such as `...md.evil` can
    # be an extra safe source but can never satisfy an approved Markdown path.
    p06_sources = _split_sources(p06["evidence_reference"])
    for evidence_source in [
        "submissions/air-quality-intelligence.md",
        "submissions/manoj-air-quality/DATA_AUDIT.md",
        "projects/06-air-quality/README.md",
    ]:
        if evidence_source not in p06_sources:
            _invalid_register("project_register", "p06_evidence_missing", evidence_source, warnings, source)
            return None

    p07 = by_id["07"]
    if "descriptive-only" not in p07["current_blocker"]:
        _invalid_register("project_register", "p07_boundary_missing", "P07 descriptive-only boundary missing.", warnings, source)
        return None

    # D-03 Option B: bounded contradiction list only. Matching is case-insensitive
    # and uses match-only NFKC/whitespace collapse; the stored value is untouched.
    import unicodedata

    normalized_blocker = " ".join(unicodedata.normalize("NFKC", p07["current_blocker"]).split())
    negation_pattern = re.compile(
        r"(?<![a-z0-9_-])(?:not(?:\s+really)?|no)\s+descriptive-only(?![a-z0-9_-])"
    )
    adversative_pattern = re.compile(
        r"(?<![a-z0-9_-])descriptive-only\s+(?:but\s+(?:predictive|operational)|with\s+warning)(?![a-z0-9_-])"
    )
    for clause in re.split(r"[,;.!?]", normalized_blocker.casefold()):
        if negation_pattern.search(clause) or adversative_pattern.search(clause):
            _invalid_register(
                "project_register",
                "p07_boundary_contradiction",
                "P07 descriptive-only boundary contradiction.",
                warnings,
                source,
            )
            return None
    if p07["validation_status"] != "NOT_STARTED" or p07["uncertainty_status"] != "NOT_STARTED":
        _invalid_register(
            "project_register",
            "project_register_scientific_overclaim",
            "P07 validation/uncertainty must remain NOT_STARTED; no scientific promotion.",
            warnings,
            source,
        )
        return None

    projects = [
        ProjectRegisterEntry(
            **{column: row[column] for column in PROJECT_REGISTER_COLUMNS if column != "wave"},
            wave=int(row["wave"]),
            evidence_sources=_split_sources(row["evidence_reference"]),
            qualifications=_project_qualifications(row),
            scientific_validation=False,
        )
        for row in rows
    ]
    return ProjectRegisterInfo(source=source, total=len(projects), projects=projects)


def _load_datasets(
    repo_root: Path,
    warnings: list[OverviewWarning],
    project_ids: set[str] | None = None,
) -> OverviewDatasetInfo | None:
    source = DATASET_REGISTER_RELATIVE
    path = resolve_repo_file(repo_root, source)
    raw_rows = _read_csv_register(path, DATASET_REGISTER_COLUMNS, source, "dataset_registry", warnings)
    if raw_rows is None:
        return None

    rows: list[dict[str, str]] = raw_rows
    if len(rows) != 8 or len({row["dataset_id"] for row in rows}) != len(rows):
        _invalid_register(
            "dataset_registry", "dataset_registry_id_invalid", "Expected 8 unique dataset_id rows.", warnings, source
        )
        return None
    if DATASET_REGISTER_COLUMNS[-1] != "status":
        _invalid_register("dataset_registry", "dataset_registry_schema_invalid", "`status` must remain last.", warnings, source)
        return None

    if project_ids is None:
        project_ids = set()
        project_register_path = resolve_repo_file(repo_root, PROJECT_REGISTER_RELATIVE)
        try:
            with project_register_path.open("r", encoding="utf-8-sig", newline="") as handle:
                project_ids = {
                    value
                    for row in csv.DictReader(handle)
                    if isinstance(value := row.get("project_id"), str) and value
                }
        except FileNotFoundError:
            _invalid_register(
                "project_register",
                "project_register_missing",
                "Cannot validate dataset foreign keys because project register is unavailable.",
                warnings,
                PROJECT_REGISTER_RELATIVE,
            )
            return None
        except (OSError, UnicodeDecodeError, csv.Error):
            _invalid_register(
                "project_register",
                "project_register_invalid",
                "Cannot validate dataset foreign keys because project register cannot be read or parsed.",
                warnings,
                PROJECT_REGISTER_RELATIVE,
            )
            return None

    for row in rows:
        dataset_id = row["dataset_id"]
        if row["project_id"] not in project_ids:
            _invalid_register(
                "dataset_registry",
                "dataset_registry_fk_invalid",
                f"{dataset_id} has invalid project_id {row['project_id']!r}.",
                warnings,
                source,
            )
            return None
        if row["access_status"] not in ACCESS_STATUSES:
            _invalid_register("dataset_registry", "dataset_registry_enum_invalid", dataset_id + " access_status.", warnings, source)
            return None
        for field in ["ground_truth_available", "access_verified", "sample_verified", "license_verified"]:
            if row[field] not in VERIFICATION_VALUES:
                _invalid_register(
                    "dataset_registry", "dataset_registry_enum_invalid", dataset_id + " invalid `" + field + "`.", warnings, source
                )
                return None
        if row["status"] == "go":
            _invalid_register(
                "dataset_registry",
                "dataset_registry_enum_invalid",
                f"{dataset_id} status=go is rejected under the no-go contract; not normalized.",
                warnings,
                source,
            )
            return None
        if row["status"] not in DATASET_STATUSES:
            _invalid_register("dataset_registry", "dataset_registry_enum_invalid", dataset_id + " status.", warnings, source)
            return None
        if any(value == "SCIENTIFICALLY_VALIDATED" for value in row.values()):
            _invalid_register("dataset_registry", "scientific_validation_violation", dataset_id, warnings, source)
            return None
        for provenance_source in _split_sources(row["provenance_reference"]):
            if not _source_file_exists(repo_root, provenance_source):
                _invalid_register(
                    "dataset_registry",
                    "dataset_registry_provenance_missing",
                    f"{dataset_id} provenance source missing or not a safe repo-relative file: {provenance_source}.",
                    warnings,
                    source,
                )
                return None

    counts: Counter[str] = Counter()
    missing_status = 0
    for row in rows:
        status = row.get("status")
        status_text = status.strip() if isinstance(status, str) else ""
        if status_text:
            counts[status_text] += 1
        else:
            missing_status += 1

    if missing_status:
        _invalid_register(
            "dataset_registry",
            "dataset_status_missing",
            f"{missing_status} registry row(s) have no status value and were excluded from status counts.",
            warnings,
            source,
        )

    records = [
        DatasetRegisterEntry(
            **{column: row[column] for column in DATASET_REGISTER_COLUMNS},
            provenance_sources=_split_sources(row["provenance_reference"]),
            qualifications=_dataset_qualifications(row),
            unknown_fields=_unknown_fields(row),
        )
        for row in rows
    ]
    return OverviewDatasetInfo(
        source=source,
        total=len(rows),
        by_status=dict(sorted(counts.items())),
        records=records,
    )


def build_overview(
    *,
    settings: Settings,
    repo_root: Path | None = None,
    now: datetime | None = None,
) -> OverviewResponse:
    """Compose the read-only Overview from fixed repository-relative sources."""
    root = get_repo_root() if repo_root is None else repo_root
    warnings: list[OverviewWarning] = []

    git_state = read_git_state(root)
    if git_state is None:
        warnings.append(
            _warning("git_unavailable", "git", "Repository HEAD could not be read; freshness is unknown.")
        )
    current_head = git_state.head if git_state is not None else None

    memory = _load_memory(root, current_head, warnings)
    governance = _load_governance(root, warnings)
    projects = _load_projects(root, warnings)
    project_ids = {project.project_id for project in projects.projects} if projects is not None else None
    datasets = _load_datasets(root, warnings, project_ids)

    repository = None
    if git_state is not None:
        repository = OverviewRepositoryInfo(
            branch=git_state.branch,
            head=git_state.head,
            head_short=git_state.head_short,
        )

    return OverviewResponse(
        generated_at=now if now is not None else datetime.now(UTC),
        api=OverviewApiInfo(
            version=settings.version,
            environment=settings.environment,
            offline=settings.offline,
        ),
        repository=repository,
        memory=memory,
        governance=governance,
        projects=projects,
        datasets=datasets,
        warnings=warnings,
    )

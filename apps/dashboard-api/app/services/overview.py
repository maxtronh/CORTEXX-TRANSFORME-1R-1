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
)
from app.services.paths import (
    AGENT_STATE_RELATIVE,
    DATASET_REGISTER_RELATIVE,
    TASK_GRAPH_RELATIVE,
    get_repo_root,
    resolve_repo_file,
)
from app.settings import Settings

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,254}$")
_GIT_TIMEOUT_SECONDS = 2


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


def _load_datasets(
    repo_root: Path,
    warnings: list[OverviewWarning],
) -> OverviewDatasetInfo | None:
    path = resolve_repo_file(repo_root, DATASET_REGISTER_RELATIVE)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames
            if not fieldnames or "status" not in fieldnames:
                warnings.append(
                    _warning(
                        "dataset_registry_invalid",
                        DATASET_REGISTER_RELATIVE,
                        "Dataset registry is missing the status column.",
                    )
                )
                return None
            rows = list(reader)
    except FileNotFoundError:
        warnings.append(
            _warning("dataset_registry_missing", DATASET_REGISTER_RELATIVE, "Dataset registry file is unavailable.")
        )
        return None
    except (OSError, UnicodeDecodeError, csv.Error):
        warnings.append(
            _warning(
                "dataset_registry_invalid",
                DATASET_REGISTER_RELATIVE,
                "Dataset registry could not be read or parsed.",
            )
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
        warnings.append(
            _warning(
                "dataset_status_missing",
                DATASET_REGISTER_RELATIVE,
                f"{missing_status} registry row(s) have no status value and were excluded from status counts.",
            )
        )

    return OverviewDatasetInfo(
        source=DATASET_REGISTER_RELATIVE,
        total=len(rows),
        by_status=dict(sorted(counts.items())),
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
    datasets = _load_datasets(root, warnings)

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
        datasets=datasets,
        warnings=warnings,
    )

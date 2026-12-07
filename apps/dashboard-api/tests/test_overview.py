from __future__ import annotations

import csv
import json
import re
import shutil
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import overview as overview_service
from app.services.overview import GitState, build_overview, read_git_state
from app.services.paths import get_repo_root, resolve_repo_file
from app.settings import Settings

client = TestClient(app)

CURRENT_HEAD = "376249e27dd53e8c38435277a13ba74bc47ab862"
OTHER_HEAD = "d1a2364924bd377a9ba57c7544da3ba6013f2e92"
FIXED_NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)

CSV_HEADER = (
    "project_id,owner,provider,dataset_product,version_collection,official_url,"
    "access_method,auth_required,spatial_resolution,temporal_resolution,coverage,"
    "variables_units,format,ground_truth_source,usage_terms_citation,date_accessed,"
    "notes,status"
)


def _settings() -> Settings:
    return Settings(version="test-version", environment="test", offline=True)


def _milestones() -> list[dict[str, object]]:
    return [
        {
            "id": "M2.4.17",
            "title": "Validator remediation",
            "status": "VERIFIED_COMPLETE",
            "verdict": "PASS",
            "pushed": False,
            "depends_on": [],
            "owner": "internal-agent",
            "notes": r"C:\secret\note",
            "evidence": [r"C:\secret\evidence.md"],
            "authorized_files": {"brain/secret.py": "deadbeef"},
            "metrics": {"secret_metric": 1},
        },
        {
            "id": "M2.4.18",
            "title": "Holdout evaluation",
            "status": "NOT_STARTED",
            "depends_on": ["M2.4.17"],
            "owner": "internal-agent",
        },
    ]


def _write_task_graph(
    root: Path,
    *,
    milestones: object | None = None,
    snapshot_head: str | None = CURRENT_HEAD,
    updated_at: str = "2026-12-06T20:57:23+05:30",
) -> None:
    payload = {
        "schema_version": "1.0.0",
        "repository": {"head": snapshot_head, "root": r"C:\secret\repo"},
        "updated_at": updated_at,
        "milestones": _milestones() if milestones is None else milestones,
    }
    (root / "PROJECT_MEMORY" / "TASK_GRAPH.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )


def _write_agent_state(
    root: Path,
    *,
    active_lease: object | None = None,
    policy: object | None = None,
) -> None:
    payload = {
        "schema_version": "1.0.0",
        "execution_policy": policy
        if policy is not None
        else {
            "sequence": ["antigravity", "opencode", "cline"],
            "parallel_execution_allowed": False,
            "active_lease": active_lease,
            "handover_status": "INTERNAL-HANDOVER-STATUS",
        },
        "ides": {
            "opencode": {
                "conversation_id": "620b430a-internal-conversation",
                "teamwork_lead_id": "ecb778da-internal-lead",
            }
        },
        "m2417_exclusive_ownership_history": ["internal"],
    }
    (root / "PROJECT_MEMORY" / "AGENT_STATE.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )


def _write_csv(
    root: Path,
    *,
    statuses: tuple[str, ...] = ("To audit", "To audit"),
    header: str = CSV_HEADER,
) -> None:
    lines = [header]
    for index, status in enumerate(statuses, start=1):
        lines.append(
            f"0{index},Owner,Provider,Product,VERIFY,https://example.test,API,No,"
            f"grid,daily,Global,units,JSON,reference,terms,,notes,{status}"
        )
    (root / "data_registry" / "DATASET_REGISTER.csv").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


@pytest.fixture()
def repo_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "PROJECT_MEMORY").mkdir()
    (tmp_path / "data_registry").mkdir()
    monkeypatch.setattr(overview_service, "read_git_state", lambda _root: None)
    _write_task_graph(tmp_path)
    _write_agent_state(tmp_path)
    _write_csv(tmp_path)
    return tmp_path


def _git_state(head: str) -> GitState:
    return GitState(branch="feat/test", head=head, head_short=head[:7])


def _walk_strings(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            found.append(str(key))
            found.extend(_walk_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_strings(item))
    elif isinstance(value, str):
        found.append(value)
    return found


def test_route_returns_contract_and_no_store() -> None:
    resp = client.get("/api/v1/overview")
    assert resp.status_code == 200
    assert resp.headers["cache-control"] == "no-store"
    assert resp.headers["content-type"].startswith("application/json")
    body = resp.json()
    assert set(body) == {
        "generated_at",
        "api",
        "repository",
        "memory",
        "governance",
        "datasets",
        "engine",
        "warnings",
    }
    assert body["api"]["status"] == "ok"
    assert body["engine"] == {"state": "not_connected", "queries_enabled": False}
    assert isinstance(body["warnings"], list)


def test_route_is_get_only() -> None:
    assert client.post("/api/v1/overview").status_code == 405


def test_route_openapi_exposes_overview() -> None:
    schema = client.get("/openapi.json").json()
    assert "/api/v1/overview" in schema["paths"]
    response = schema["paths"]["/api/v1/overview"]["get"]["responses"]["200"]
    assert "OverviewResponse" in json.dumps(response)


def test_route_reads_real_sources_at_runtime() -> None:
    root = get_repo_root()
    graph = json.loads((root / "PROJECT_MEMORY" / "TASK_GRAPH.json").read_text(encoding="utf-8"))
    with (root / "data_registry" / "DATASET_REGISTER.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))

    body = client.get("/api/v1/overview").json()
    memory = body["memory"]
    assert memory is not None
    assert [item["id"] for item in memory["milestones"]] == [
        item["id"] for item in graph["milestones"]
    ]
    assert [item["status"] for item in memory["milestones"]] == [
        item["status"] for item in graph["milestones"]
    ]
    assert memory["snapshot_head"] == graph["repository"]["head"]
    assert memory["updated_at"] == graph["updated_at"]
    assert memory["counts"]["total"] == len(graph["milestones"])

    expected_counts = Counter(row["status"].strip() for row in rows if row["status"].strip())
    assert body["datasets"]["total"] == len(rows)
    assert body["datasets"]["by_status"] == dict(sorted(expected_counts.items()))


def test_real_source_missing_pushed_values_remain_unknown() -> None:
    root = get_repo_root()
    graph_path = root / "PROJECT_MEMORY" / "TASK_GRAPH.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    expected_unknown = {
        "M2.4.12",
        "M2.4.13",
        "M2.4.14",
        "M2.4.15",
        "M2.4.16",
        "M2.4.18",
    }
    source_missing = {item["id"] for item in graph["milestones"] if "pushed" not in item}
    assert source_missing == expected_unknown

    body = client.get("/api/v1/overview").json()
    memory = body["memory"]
    assert memory is not None
    by_id = {item["id"]: item for item in memory["milestones"]}
    for milestone_id in expected_unknown:
        assert by_id[milestone_id]["pushed"] is None

    for item in graph["milestones"]:
        if "pushed" in item:
            assert by_id[item["id"]]["pushed"] is item["pushed"]


def test_route_does_not_leak_paths_or_internal_identifiers() -> None:
    body = client.get("/api/v1/overview").json()
    strings = _walk_strings(body)
    for value in strings:
        assert re.search(r"(?i)^[a-z]:[\\/]", value) is None
    text = json.dumps(body)
    for marker in (
        r"C:\\Users",
        r"E:\\CORTEXX",
        "conversation_id",
        "teamwork_lead_id",
        "handover_status",
        "authorized_files",
        "m2417_exclusive_ownership_history",
        "be77cad3",
        "620b430a",
        "ecb778da",
    ):
        assert marker not in text


def test_freshness_current(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_task_graph(repo_root, snapshot_head=CURRENT_HEAD)
    monkeypatch.setattr(
        overview_service, "read_git_state", lambda _root: _git_state(CURRENT_HEAD)
    )

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    assert result.memory.freshness.state == "current"
    assert result.memory.freshness.current_head == CURRENT_HEAD
    assert not [warning for warning in result.warnings if warning.code == "stale_snapshot"]
    assert result.repository is not None
    assert result.repository.branch == "feat/test"
    assert result.generated_at == FIXED_NOW


def test_freshness_stale_warns(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_task_graph(repo_root, snapshot_head=CURRENT_HEAD)
    monkeypatch.setattr(
        overview_service, "read_git_state", lambda _root: _git_state(OTHER_HEAD)
    )

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    assert result.memory.freshness.state == "stale"
    assert result.memory.freshness.current_head == OTHER_HEAD
    stale = [warning for warning in result.warnings if warning.code == "stale_snapshot"]
    assert len(stale) == 1
    assert CURRENT_HEAD[:7] in stale[0].message
    assert OTHER_HEAD[:7] in stale[0].message


def test_freshness_unknown_when_git_unavailable(repo_root: Path) -> None:
    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    assert result.memory.freshness.state == "unknown"
    assert result.memory.freshness.current_head is None
    assert result.repository is None
    assert [warning.code for warning in result.warnings] == ["git_unavailable"]


def test_freshness_unknown_when_snapshot_head_missing(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_task_graph(repo_root, snapshot_head=None)
    monkeypatch.setattr(
        overview_service, "read_git_state", lambda _root: _git_state(CURRENT_HEAD)
    )

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    assert result.memory.snapshot_head is None
    assert result.memory.freshness.state == "unknown"
    assert "snapshot_head_missing" in [warning.code for warning in result.warnings]


def test_missing_task_graph_degrades(repo_root: Path) -> None:
    (repo_root / "PROJECT_MEMORY" / "TASK_GRAPH.json").unlink()

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is None
    assert "task_graph_missing" in [warning.code for warning in result.warnings]
    assert result.datasets is not None
    assert result.governance is not None


def test_malformed_task_graph_degrades(repo_root: Path) -> None:
    (repo_root / "PROJECT_MEMORY" / "TASK_GRAPH.json").write_text(
        "{not valid json", encoding="utf-8"
    )

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is None
    assert "task_graph_invalid" in [warning.code for warning in result.warnings]


def test_task_graph_with_invalid_shape_degrades(repo_root: Path) -> None:
    _write_task_graph(repo_root, milestones={"not": "a list"})

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is None
    assert "task_graph_invalid" in [warning.code for warning in result.warnings]


def test_task_graph_untrusted_fields_are_dropped(repo_root: Path) -> None:
    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    dumped = result.memory.model_dump()
    assert {item["id"] for item in dumped["milestones"]} == {"M2.4.17", "M2.4.18"}
    assert {item["id"]: item["pushed"] for item in dumped["milestones"]} == {
        "M2.4.17": False,
        "M2.4.18": None,
    }
    for milestone in dumped["milestones"]:
        assert set(milestone) == {
            "id",
            "title",
            "status",
            "verdict",
            "pushed",
            "depends_on",
        }
    serialized = result.model_dump_json()
    for marker in ("internal-agent", "secret", "authorized_files", "metrics"):
        assert marker not in serialized


@pytest.mark.parametrize(
    ("pushed", "expected"),
    [(None, None), (False, False), (True, True)],
    ids=["missing", "false", "true"],
)
def test_task_graph_preserves_pushed_provenance(
    repo_root: Path, pushed: bool | None, expected: bool | None
) -> None:
    milestone: dict[str, object] = {
        "id": "M-pushed",
        "title": "Pushed provenance",
        "status": "COMPLETED",
    }
    if pushed is not None:
        milestone["pushed"] = pushed
    _write_task_graph(repo_root, milestones=[milestone])

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is not None
    assert result.memory.milestones[0].pushed is expected


def test_missing_dataset_registry_degrades(repo_root: Path) -> None:
    (repo_root / "data_registry" / "DATASET_REGISTER.csv").unlink()

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is None
    assert "dataset_registry_missing" in [warning.code for warning in result.warnings]


def test_dataset_registry_without_status_column_degrades(repo_root: Path) -> None:
    _write_csv(repo_root, header="project_id,owner,provider")

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is None
    assert "dataset_registry_invalid" in [warning.code for warning in result.warnings]


def test_blank_dataset_status_is_excluded_and_warned(repo_root: Path) -> None:
    _write_csv(repo_root, statuses=("To audit", ""))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is not None
    assert result.datasets.total == 2
    assert result.datasets.by_status == {"To audit": 1}
    assert "dataset_status_missing" in [warning.code for warning in result.warnings]


def test_exact_dataset_status_strings_are_preserved(repo_root: Path) -> None:
    _write_csv(repo_root, statuses=("To audit", "VERIFY", "To audit"))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is not None
    assert result.datasets.by_status == {"To audit": 2, "VERIFY": 1}


def test_missing_agent_state_degrades(repo_root: Path) -> None:
    (repo_root / "PROJECT_MEMORY" / "AGENT_STATE.json").unlink()

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is None
    assert "agent_state_missing" in [warning.code for warning in result.warnings]


def test_malformed_agent_state_degrades(repo_root: Path) -> None:
    _write_agent_state(repo_root, policy={"sequence": "not-a-list"})

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is None
    assert "agent_state_invalid" in [warning.code for warning in result.warnings]


def test_governance_is_whitelisted(repo_root: Path) -> None:
    _write_agent_state(repo_root, active_lease="lease-internal-identifier")

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is not None
    assert result.governance.active_lease is True
    assert result.governance.parallel_execution_allowed is False
    assert set(result.governance.model_dump()) == {
        "source",
        "sequence",
        "parallel_execution_allowed",
        "active_lease",
    }
    serialized = result.model_dump_json()
    assert "lease-internal-identifier" not in serialized
    assert "INTERNAL-HANDOVER-STATUS" not in serialized
    assert "conversation_id" not in serialized


def test_governance_null_lease_is_false(repo_root: Path) -> None:
    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is not None
    assert result.governance.active_lease is False


@pytest.mark.parametrize(
    ("lease", "expected"),
    [
        (False, False),
        (True, True),
        ("", False),
        ("lease-internal-identifier", True),
        ({}, False),
        ({"id": "lease-internal-identifier"}, True),
    ],
    ids=["false", "true", "empty-string", "string", "empty-object", "object"],
)
def test_governance_lease_presence_values(
    repo_root: Path, lease: object, expected: bool
) -> None:
    _write_agent_state(repo_root, active_lease=lease)

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is not None
    assert result.governance.active_lease is expected
    assert "lease-internal-identifier" not in result.model_dump_json()


def test_governance_malformed_lease_degrades(repo_root: Path) -> None:
    _write_agent_state(repo_root, active_lease=["lease"])

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.governance is None
    assert "agent_state_invalid" in [warning.code for warning in result.warnings]


def test_all_optional_sources_missing_still_composes(repo_root: Path) -> None:
    for relative in (
        "PROJECT_MEMORY/TASK_GRAPH.json",
        "PROJECT_MEMORY/AGENT_STATE.json",
        "data_registry/DATASET_REGISTER.csv",
    ):
        (repo_root / relative).unlink()

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is None
    assert result.governance is None
    assert result.datasets is None
    assert result.repository is None
    assert {warning.code for warning in result.warnings} == {
        "task_graph_missing",
        "agent_state_missing",
        "dataset_registry_missing",
        "git_unavailable",
    }


def test_resolve_repo_file_allows_fixed_path(repo_root: Path) -> None:
    assert resolve_repo_file(repo_root, "PROJECT_MEMORY/TASK_GRAPH.json").is_file()


def test_resolve_repo_file_rejects_escape(repo_root: Path) -> None:
    with pytest.raises(ValueError):
        resolve_repo_file(repo_root, "../outside.txt")


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_read_git_state_from_real_repository() -> None:
    state = read_git_state(get_repo_root())

    assert state is not None
    assert re.fullmatch(r"[0-9a-f]{40}", state.head) is not None
    assert state.head_short == state.head[:7]

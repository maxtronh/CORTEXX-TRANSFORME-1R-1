from __future__ import annotations

import csv
import io
import json
import re
import shutil
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.main import app
from app.services import overview as overview_service
from app.services.overview import (
    DATASET_REGISTER_COLUMNS,
    NOT_SCIENTIFICALLY_VALIDATED,
    GitState,
    build_overview,
    read_git_state,
)
from app.schemas.overview import DatasetRegisterEntry, ProjectRegisterEntry
from app.services.paths import get_repo_root, resolve_repo_file
from app.settings import Settings
from fastapi.testclient import TestClient

client = TestClient(app)

CURRENT_HEAD = "376249e27dd53e8c38435277a13ba74bc47ab862"
OTHER_HEAD = "d1a2364924bd377a9ba57c7544da3ba6013f2e92"
FIXED_NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)

CSV_HEADER = ",".join(DATASET_REGISTER_COLUMNS)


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


def _write_project_register(root: Path) -> None:
    source = get_repo_root() / "docs" / "PROJECT_REGISTER.csv"
    destination = root / "docs" / "PROJECT_REGISTER.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def _write_evidence_files(root: Path) -> None:
    sources: list[str] = []
    project_path = root / "docs" / "PROJECT_REGISTER.csv"
    with project_path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            sources.extend(part.strip() for part in (row.get("evidence_reference") or "").split(";") if part.strip())
    dataset_path = root / "data_registry" / "DATASET_REGISTER.csv"
    with dataset_path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            sources.extend(part.strip() for part in (row.get("provenance_reference") or "").split(";") if part.strip())
    for source in sources:
        if "://" in source or source.startswith("/"):
            continue
        destination = root / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            destination.write_text("", encoding="utf-8")


def _write_csv(
    root: Path,
    *,
    statuses: tuple[str, ...] | None = None,
    header: str = CSV_HEADER,
) -> None:
    (root / "data_registry").mkdir(parents=True, exist_ok=True)
    destination = root / "data_registry" / "DATASET_REGISTER.csv"
    if header != CSV_HEADER:
        destination.write_text(header + "\n", encoding="utf-8")
        return

    source = get_repo_root() / "data_registry" / "DATASET_REGISTER.csv"
    with source.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if statuses is not None:
        for index, status in enumerate(statuses):
            if index < len(rows):
                rows[index]["status"] = status
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=DATASET_REGISTER_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    _write_project_register(root)
    _write_evidence_files(root)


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
        "projects",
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


def test_blank_dataset_status_is_rejected(repo_root: Path) -> None:
    _write_csv(repo_root, statuses=("conditional", ""))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is None
    codes = [warning.code for warning in result.warnings]
    assert "dataset_registry_blank" in codes
    assert "dataset_status_missing" in codes or "dataset_registry_blank" in codes


def test_exact_dataset_status_strings_are_preserved(repo_root: Path) -> None:
    _write_csv(repo_root, statuses=("conditional", "conditional", "conditional", "conditional"))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is not None
    assert result.datasets.by_status == {"conditional": 8}
    assert len(result.datasets.records) == 8


def test_project_register_missing_evidence_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    warnings = []
    monkeypatch.setattr(overview_service, "_source_file_exists", lambda _root, _source: False)

    result = overview_service._load_projects(get_repo_root(), warnings)

    assert result is None
    assert "project_register_evidence_missing" in [warning.code for warning in warnings]


def test_dataset_registry_missing_provenance_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    warnings = []
    monkeypatch.setattr(overview_service, "_source_file_exists", lambda _root, _source: False)

    result = overview_service._load_datasets(
        get_repo_root(),
        warnings,
        project_ids={f"{number:02d}" for number in range(1, 21)},
    )

    assert result is None
    assert "dataset_registry_provenance_missing" in [warning.code for warning in warnings]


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
        "docs/PROJECT_REGISTER.csv",
        "data_registry/DATASET_REGISTER.csv",
    ):
        (repo_root / relative).unlink()

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.memory is None
    assert result.governance is None
    assert result.projects is None
    assert result.datasets is None
    assert result.repository is None
    assert {warning.code for warning in result.warnings} == {
        "task_graph_missing",
        "agent_state_missing",
        "project_register_missing",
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


# S2C42-T02: strict CSV parsing regression tests.

PROJECT_HEADER = ",".join(overview_service.PROJECT_REGISTER_COLUMNS)


def _project_row(**overrides: str) -> list[str]:
    values = ["x"] * len(overview_service.PROJECT_REGISTER_COLUMNS)
    values[0] = "01"
    for column, value in overrides.items():
        values[overview_service.PROJECT_REGISTER_COLUMNS.index(column)] = value
    return values


def _write_register(root: Path, relative: str, content: str | bytes) -> Path:
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        destination.write_bytes(content)
    else:
        destination.write_text(content, encoding="utf-8", newline="")
    return destination


def _read_project_register(root: Path) -> tuple[list[dict[str, str]] | None, list[str]]:
    warnings: list[overview_service.OverviewWarning] = []
    rows = overview_service._read_csv_register(
        root / "docs" / "PROJECT_REGISTER.csv",
        overview_service.PROJECT_REGISTER_COLUMNS,
        "docs/PROJECT_REGISTER.csv",
        "project_register",
        warnings,
    )
    return rows, [warning.code for warning in warnings]


@pytest.mark.parametrize(
    "row",
    [
        '01,"Wildfire Intelligence"x,hazard,' + ",".join(["x"] * 21),
        '01,"unterminated,hazard,' + ",".join(["x"] * 21),
    ],
)
def test_read_csv_register_rejects_malformed_quotes(tmp_path: Path, row: str) -> None:
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", PROJECT_HEADER + "\n" + row + "\n")

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_invalid"]


def test_read_csv_register_rejects_invalid_utf8(tmp_path: Path) -> None:
    content = PROJECT_HEADER.encode("utf-8") + b"\n" + b",".join([b"01", b"\xff\xfe"] + [b"x"] * 22) + b"\n"
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", content)

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_invalid"]


def test_read_csv_register_rejects_short_row(tmp_path: Path) -> None:
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", PROJECT_HEADER + "\n01,x\n")

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_blank"]


def test_read_csv_register_rejects_long_row(tmp_path: Path) -> None:
    _write_register(
        tmp_path,
        "docs/PROJECT_REGISTER.csv",
        PROJECT_HEADER + "\n" + ",".join(_project_row()) + ",extra\n",
    )

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_invalid"]


def test_read_csv_register_rejects_blank_cell(tmp_path: Path) -> None:
    _write_register(
        tmp_path,
        "docs/PROJECT_REGISTER.csv",
        PROJECT_HEADER + "\n" + ",".join(_project_row(project_name="   ")) + "\n",
    )

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_blank"]


@pytest.mark.parametrize(
    "header",
    [
        ",".join(overview_service.PROJECT_REGISTER_COLUMNS[:-1]),
        ",".join(overview_service.PROJECT_REGISTER_COLUMNS) + ",extra",
        ",".join(
            [overview_service.PROJECT_REGISTER_COLUMNS[1], overview_service.PROJECT_REGISTER_COLUMNS[1]]
            + overview_service.PROJECT_REGISTER_COLUMNS[2:]
        ),
        ",".join(
            [overview_service.PROJECT_REGISTER_COLUMNS[1], overview_service.PROJECT_REGISTER_COLUMNS[0]]
            + overview_service.PROJECT_REGISTER_COLUMNS[2:]
        ),
    ],
)
def test_read_csv_register_rejects_invalid_headers(tmp_path: Path, header: str) -> None:
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", header + "\n")

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_schema_invalid"]


def test_read_csv_register_rejects_empty_file(tmp_path: Path) -> None:
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", "")

    rows, codes = _read_project_register(tmp_path)

    assert rows is None
    assert codes == ["project_register_schema_invalid"]


def test_read_csv_register_accepts_well_formed_control(tmp_path: Path) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(overview_service.PROJECT_REGISTER_COLUMNS)
    writer.writerow(_project_row(project_name="Wildfire Intelligence, Desk"))
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", "\ufeff" + buffer.getvalue())

    rows, codes = _read_project_register(tmp_path)

    assert codes == []
    assert rows is not None
    assert len(rows) == 1
    assert rows[0]["project_name"] == "Wildfire Intelligence, Desk"


def test_read_csv_register_documents_header_only_boundary(tmp_path: Path) -> None:
    _write_register(tmp_path, "docs/PROJECT_REGISTER.csv", PROJECT_HEADER + "\n")

    rows, codes = _read_project_register(tmp_path)

    # Header-only input is not a parse error here; downstream ID-count checks reject it.
    assert rows == []
    assert codes == []


def test_read_csv_register_rejects_dataset_malformed_quote(tmp_path: Path) -> None:
    header = ",".join(DATASET_REGISTER_COLUMNS)
    row = 'P02-POWER-01,"Dataset Product"x,01,P02,' + ",".join(["x"] * 22)
    path = _write_register(tmp_path, "data_registry/DATASET_REGISTER.csv", header + "\n" + row + "\n")
    warnings: list[overview_service.OverviewWarning] = []

    rows = overview_service._read_csv_register(
        path,
        DATASET_REGISTER_COLUMNS,
        "data_registry/DATASET_REGISTER.csv",
        "dataset_registry",
        warnings,
    )

    assert rows is None
    assert [warning.code for warning in warnings] == ["dataset_registry_invalid"]


def test_read_csv_register_parses_canonical_registers() -> None:
    root = get_repo_root()
    project_warnings: list[overview_service.OverviewWarning] = []
    dataset_warnings: list[overview_service.OverviewWarning] = []

    projects = overview_service._read_csv_register(
        root / "docs" / "PROJECT_REGISTER.csv",
        overview_service.PROJECT_REGISTER_COLUMNS,
        "docs/PROJECT_REGISTER.csv",
        "project_register",
        project_warnings,
    )
    datasets = overview_service._read_csv_register(
        root / "data_registry" / "DATASET_REGISTER.csv",
        DATASET_REGISTER_COLUMNS,
        "data_registry/DATASET_REGISTER.csv",
        "dataset_registry",
        dataset_warnings,
    )

    assert project_warnings == []
    assert dataset_warnings == []
    assert projects is not None
    assert datasets is not None
    assert len(projects) == 20
    assert len(datasets) == 8


# S2C42-T03: exact P06 evidence membership and bounded P07 contradiction checks.

APPROVED_P06_SOURCES = (
    "submissions/air-quality-intelligence.md",
    "submissions/manoj-air-quality/DATA_AUDIT.md",
    "projects/06-air-quality/README.md",
)

P07_CANONICAL_BLOCKER = "Predictive and operational validation is undefined, so the project remains descriptive-only."
P07_BOUNDARY_TEXT = (
    "P07 NEO is descriptive-only: it retrieves and reports SBDB/CAD fields and computed close approaches; "
    "it makes no impact-probability, warning, predictive, or operational claim."
)
P07_PC3_FIXTURE = (
    "descriptive-only; no impact-probability; no warning; no predictive; no operational; "
    "NO-GO for impact prediction or impact risk."
)


def _rewrite_project_field(root: Path, project_id: str, field: str, value: str) -> None:
    path = root / "docs" / "PROJECT_REGISTER.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        rows = list(reader)
    for row in rows:
        if row["project_id"] == project_id:
            row[field] = value
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _load_projects_codes(root: Path) -> tuple[object | None, list[str]]:
    warnings: list[overview_service.OverviewWarning] = []
    info = overview_service._load_projects(root, warnings)
    return info, [warning.code for warning in warnings]


def test_t03_p06_canonical_evidence_membership_accepted(repo_root: Path) -> None:
    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []


def test_t03_p06_evil_suffix_cannot_satisfy_approved_path(repo_root: Path) -> None:
    decoy = repo_root / "submissions" / "air-quality-intelligence.md.evil"
    decoy.parent.mkdir(parents=True, exist_ok=True)
    decoy.write_text("", encoding="utf-8")
    assert overview_service._source_file_exists(repo_root, "submissions/air-quality-intelligence.md.evil")

    _rewrite_project_field(
        repo_root,
        "06",
        "evidence_reference",
        "; ".join(
            [
                "submissions/air-quality-intelligence.md.evil",
                *APPROVED_P06_SOURCES[1:],
            ]
        ),
    )

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["p06_evidence_missing"]


def test_t03_p06_extra_safe_source_allowed(repo_root: Path) -> None:
    extra = repo_root / "submissions" / "extra-safe.md"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_text("", encoding="utf-8")
    _rewrite_project_field(
        repo_root,
        "06",
        "evidence_reference",
        "; ".join([*APPROVED_P06_SOURCES, "submissions/extra-safe.md"]),
    )

    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []


def test_t03_p06_case_variant_cannot_satisfy_approved_path(repo_root: Path) -> None:
    variant_dir = repo_root / "Submissions"
    variant_dir.mkdir(parents=True, exist_ok=True)
    (variant_dir / "air-quality-intelligence.md").write_text("", encoding="utf-8")
    _rewrite_project_field(
        repo_root,
        "06",
        "evidence_reference",
        "; ".join(["Submissions/air-quality-intelligence.md", *APPROVED_P06_SOURCES[1:]]),
    )

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["p06_evidence_missing"]


def test_t03_p06_missing_approved_path_rejected(repo_root: Path) -> None:
    _rewrite_project_field(
        repo_root,
        "06",
        "evidence_reference",
        "; ".join(APPROVED_P06_SOURCES[:2]),
    )

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["p06_evidence_missing"]


@pytest.mark.parametrize(
    "blocker",
    [
        "not descriptive-only",
        "no descriptive-only",
        "not really descriptive-only",
        "descriptive-only but predictive",
        "descriptive-only but operational",
        "descriptive-only with warning",
    ],
)
def test_t03_p07_approved_contradiction_patterns_rejected(repo_root: Path, blocker: str) -> None:
    _rewrite_project_field(repo_root, "07", "current_blocker", blocker)

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["p07_boundary_contradiction"]


@pytest.mark.parametrize(
    "blocker",
    [
        "NOT descriptive-only",
        "\uff2e\uff2f\uff34  descriptive-only",  # fullwidth NOT + doubled space (NFKC/collapse)
        "descriptive-only, but predictive",  # different clause: not the approved adjacent pattern
        "no really descriptive-only",  # T03-R-01: not in the closed six-pattern list
    ],
)
def test_t03_p07_case_nfkc_whitespace_and_clause_boundary(repo_root: Path, blocker: str) -> None:
    _rewrite_project_field(repo_root, "07", "current_blocker", blocker)

    info, codes = _load_projects_codes(repo_root)
    if blocker in ("descriptive-only, but predictive", "no really descriptive-only"):
        assert info is not None and codes == []
    else:
        assert info is None and codes == ["p07_boundary_contradiction"]


@pytest.mark.parametrize("blocker", [P07_CANONICAL_BLOCKER, P07_BOUNDARY_TEXT, P07_PC3_FIXTURE])
def test_t03_p07_positive_controls_accepted(repo_root: Path, blocker: str) -> None:
    _rewrite_project_field(repo_root, "07", "current_blocker", blocker)

    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []


def test_t03_p07_missing_boundary_code_preserved(repo_root: Path) -> None:
    _rewrite_project_field(repo_root, "07", "current_blocker", "remains descriptive only")

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["p07_boundary_missing"]


def test_t03_p07_check_is_scoped_to_project_07(repo_root: Path) -> None:
    _rewrite_project_field(repo_root, "06", "next_task", "not descriptive-only")

    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []


def test_t03_duplicate_id_regression(repo_root: Path) -> None:
    _rewrite_project_field(repo_root, "03", "project_id", "02")

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["project_register_id_invalid"]


# S2C42-T04: approved P-01 scientific-status policy (C-MAJ-05 / C-MAJ-06).


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("validation_status", "VALIDATED"),
        ("uncertainty_status", "QUANTIFIED"),
        ("validation_status", "SCIENTIFICALLY_VALIDATED"),
        ("current_blocker", "SCIENTIFICALLY_VALIDATED"),
        ("review_status", "SCIENTIFICALLY_VALIDATED"),
    ],
)
def test_t04_prohibited_scientific_values_rejected(repo_root: Path, field: str, value: str) -> None:
    _rewrite_project_field(repo_root, "03", field, value)

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["project_register_scientific_overclaim"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("review_status", "REVIEWED"),
        ("dashboard_status", "INTEGRATED"),
        ("merge_status", "MERGED_TO_MAIN"),
        ("baseline_status", "REPRODUCIBLE"),
        ("api_status", "VERIFIED"),
        ("dashboard_status", "VERIFIED"),
        ("docs_status", "COMPLETE"),
        ("pr_status", "MERGED"),
        ("merge_status", "NOT_MERGED"),
        ("review_status", "NOT_STARTED"),
        ("validation_status", "NOT_APPLICABLE"),
    ],
)
def test_t04_approved_workflow_values_preserved(repo_root: Path, field: str, value: str) -> None:
    _rewrite_project_field(repo_root, "03", field, value)

    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []
    row = next(project for project in info.projects if project.project_id == "03")
    assert getattr(row, field) == value
    assert NOT_SCIENTIFICALLY_VALIDATED in row.qualifications


def test_t04_field_qualifications_are_exact(repo_root: Path) -> None:
    for field, value, qualification in [
        ("review_status", "REVIEWED", "Review is workflow evidence only; it is not scientific validation."),
        ("dashboard_status", "INTEGRATED", "Dashboard integration is not scientific validation."),
        (
            "merge_status",
            "MERGED_TO_MAIN",
            "MERGED_TO_MAIN requires actual merge + ancestry; not scientific validation.",
        ),
    ]:
        root = Path(str(repo_root) + "_" + field)
        shutil.copytree(repo_root, root, dirs_exist_ok=True)
        _rewrite_project_field(root, "03", field, value)
        info, codes = _load_projects_codes(root)
        assert info is not None and codes == []
        row = next(project for project in info.projects if project.project_id == "03")
        assert qualification in row.qualifications


def test_t04_dataset_go_rejected_not_normalized(repo_root: Path) -> None:
    _write_csv(repo_root, statuses=("go",))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is None
    codes = [warning.code for warning in result.warnings]
    assert "dataset_registry_enum_invalid" in codes
    assert any("status=go" in warning.message for warning in result.warnings)


@pytest.mark.parametrize("status", ["conditional", "no_go", "candidate", "blocked", "retired"])
def test_t04_dataset_preserved_statuses(repo_root: Path, status: str) -> None:
    _write_csv(repo_root, statuses=(status,))

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)

    assert result.datasets is not None
    assert result.datasets.records[0].status == status
    assert result.datasets.by_status[status] >= 1
    assert "conditional on named gaps is not go; conditional is not scientific validation." in (
        result.datasets.records[0].qualifications
    )


@pytest.mark.parametrize(("field", "value"), [("validation_status", "validated"), ("uncertainty_status", "quantified"), ("docs_status", "INVALID_VALUE")])
def test_t04_case_variant_scientific_values_fail_closed(repo_root: Path, field: str, value: str) -> None:
    _rewrite_project_field(repo_root, "03", field, value)

    info, codes = _load_projects_codes(repo_root)
    assert info is None and codes == ["project_register_enum_invalid"]


def test_t04_canonical_registers_have_no_prohibited_values(repo_root: Path) -> None:
    info, codes = _load_projects_codes(repo_root)
    assert info is not None and codes == []
    for project in info.projects:
        assert project.validation_status not in {"VALIDATED", "SCIENTIFICALLY_VALIDATED"}
        assert project.uncertainty_status not in {"QUANTIFIED", "SCIENTIFICALLY_VALIDATED"}
        assert project.scientific_validation is False

    result = build_overview(settings=_settings(), repo_root=repo_root, now=FIXED_NOW)
    assert result.datasets is not None
    assert result.datasets.by_status == {"conditional": 8}


def test_t04_schema_rejects_prohibited_literals() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        DatasetRegisterEntry(status="go", **{k: "x" for k in DATASET_REGISTER_COLUMNS if k != "status"})
    with pytest.raises(ValidationError):
        ProjectRegisterEntry(validation_status="VALIDATED", **{k: "x" for k in DATASET_REGISTER_COLUMNS})

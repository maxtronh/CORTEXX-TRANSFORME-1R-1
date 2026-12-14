from __future__ import annotations

from pathlib import Path

TASK_GRAPH_RELATIVE = "PROJECT_MEMORY/TASK_GRAPH.json"
AGENT_STATE_RELATIVE = "PROJECT_MEMORY/AGENT_STATE.json"
PROJECT_REGISTER_RELATIVE = "docs/PROJECT_REGISTER.csv"
DATASET_REGISTER_RELATIVE = "data_registry/DATASET_REGISTER.csv"


def get_repo_root() -> Path:
    """Resolve the repository root from this file, never from the process cwd."""
    return Path(__file__).resolve().parents[4]


def resolve_repo_file(repo_root: Path, relative_path: str) -> Path:
    """Resolve a fixed repository-relative path and reject path escapes."""
    root = repo_root.resolve()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("path escapes repository root")
    return candidate

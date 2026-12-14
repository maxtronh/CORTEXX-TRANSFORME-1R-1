"""Pytest path setup for the CORTEXX-TRANSFORMERS repository."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
WILDFIRE_PROJECT = REPO_ROOT / "projects" / "01-wildfire"
COASTAL_PROJECT = REPO_ROOT / "projects" / "04-coastal"

# Honor insertion order: each path is inserted at sys.path[0], so the
# wildfire project (listed last) stays first and its top-level
# ``pipeline`` module keeps resolving for the wildfire tests. Coastal
# tests load their pipeline by file path under a unique module name.
for path in (REPO_ROOT, COASTAL_PROJECT, WILDFIRE_PROJECT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def pytest_configure(config):
    config.addinivalue_line('markers', 'offline: marks tests as offline (no network)')

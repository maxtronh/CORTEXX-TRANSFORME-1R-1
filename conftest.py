"""Pytest path setup for the CORTEXX-TRANSFORMERS repository."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
WILDFIRE_PROJECT = REPO_ROOT / "projects" / "01-wildfire"

for path in (REPO_ROOT, WILDFIRE_PROJECT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def pytest_configure(config):
    config.addinivalue_line('markers', 'offline: marks tests as offline (no network)')

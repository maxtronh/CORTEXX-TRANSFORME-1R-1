"""Command-line interface for the scientific dataset quality report."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .validation import build_quality_report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Curated JPL CSV export")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    raw_bytes = args.input.read_bytes()
    report = build_quality_report(pd.read_csv(args.input), raw_bytes)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)  # noqa: T201
    if report["status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

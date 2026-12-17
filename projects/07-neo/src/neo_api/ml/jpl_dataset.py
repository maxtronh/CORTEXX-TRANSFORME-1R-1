"""Fetch a reproducible NEO training export from the official JPL SBDB Query API."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

API_URL = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"
SOURCE_NAME = "NASA/JPL Small-Body Database Query API"
SOURCE_DOC = "https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html"
API_FIELDS = (
    "spkid", "pdes", "full_name", "class", "neo", "pha", "moid", "epoch",
    "e", "a", "q", "i", "om", "w", "ma", "per", "H", "diameter",
)
NUMERIC_COLUMNS = {
    "moid": "moid_au",
    "epoch": "epoch_jd",
    "e": "eccentricity",
    "a": "semi_major_axis_au",
    "q": "perihelion_distance_au",
    "i": "inclination_deg",
    "om": "longitude_ascending_node_deg",
    "w": "argument_perihelion_deg",
    "ma": "mean_anomaly_deg",
    "per": "orbital_period_days",
    "H": "absolute_magnitude_h",
    "diameter": "diameter_km",
}
CSV_COLUMNS = (
    "spkid", "primary_designation", "full_name", "orbit_class", "is_neo", "is_pha",
    "semi_major_axis_au", "eccentricity", "inclination_deg",
    "longitude_ascending_node_deg", "argument_perihelion_deg", "mean_anomaly_deg",
    "perihelion_distance_au", "moid_au", "orbital_period_days",
    "absolute_magnitude_h", "diameter_km", "epoch_jd",
    "source_name", "source_url", "source_version", "fetched_at",
)


def _number(value: Any, field: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"JPL returned a non-numeric value for {field}: {value!r}") from exc


def normalize_page(
    fields: list[str], records: list[list[Any]], fetched_at: str, api_version: str
) -> list[dict[str, Any]]:
    """Convert JPL's positional field/data arrays into named CSV rows."""
    positions = {name: index for index, name in enumerate(fields)}
    required = set(API_FIELDS)
    missing = sorted(required.difference(positions))
    if missing:
        raise ValueError(f"JPL response omitted requested fields: {', '.join(missing)}")
    rows: list[dict[str, Any]] = []
    for record in records:
        if len(record) != len(fields):
            raise ValueError("JPL record length does not match its fields array")
        source = {name: record[index] for name, index in positions.items()}
        row: dict[str, Any] = {
            "spkid": str(source["spkid"]) if source["spkid"] is not None else None,
            "primary_designation": source["pdes"],
            "full_name": source["full_name"],
            "orbit_class": source["class"],
            "is_neo": source["neo"],
            "is_pha": source["pha"],
            "source_name": SOURCE_NAME,
            "source_url": API_URL,
            "source_version": api_version,
            "fetched_at": fetched_at,
        }
        for source_name, target_name in NUMERIC_COLUMNS.items():
            row[target_name] = _number(source[source_name], source_name)
        rows.append(row)
    return rows


def fetch_jpl_neo_dataset(output_dir: Path, page_size: int = 5000) -> dict[str, Any]:
    """Fetch NEO pages and preserve raw responses, CSV, and a checksum manifest."""
    if page_size < 1 or page_size > 10000:
        raise ValueError("page_size must be between 1 and 10000")
    output_dir.mkdir(parents=True, exist_ok=True)
    query = {
        "sb-group": "neo",
        "fields": ",".join(API_FIELDS),
        "limit": str(page_size),
        "full-prec": "true",
        "sort": "spkid",
    }
    started_at = datetime.now(UTC).isoformat()
    rows: list[dict[str, Any]] = []
    raw_pages: list[dict[str, Any]] = []
    api_version: str | None = None
    expected_count: int | None = None
    offset = 0

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        while True:
            params = {**query, "limit-from": str(offset)}
            response = client.get(API_URL, params=params)
            response.raise_for_status()
            payload = response.json()
            signature = payload.get("signature") or {}
            page_version = signature.get("version")
            if not page_version:
                raise ValueError("JPL response is missing signature.version")
            if api_version is not None and page_version != api_version:
                raise ValueError("JPL API version changed during pagination; export aborted")
            api_version = str(page_version)
            fields = payload.get("fields")
            data = payload.get("data")
            if not isinstance(fields, list) or not isinstance(data, list):
                raise ValueError(f"Unexpected JPL response shape: {payload.get('message', 'missing fields/data')}")
            page_time = datetime.now(UTC).isoformat()
            rows.extend(normalize_page(fields, data, page_time, api_version))
            raw_pages.append({
                "fetched_at": page_time,
                "raw_response_text": response.text,
                "request_params": params,
                "signature": signature,
                "fields": fields,
                "data": data,
            })
            if expected_count is None and payload.get("count") is not None:
                expected_count = int(payload["count"])
            offset += len(data)
            if not data or len(data) < page_size or (expected_count is not None and offset >= expected_count):
                break

    if not rows:
        raise ValueError("JPL returned no NEO rows; no dataset was written")
    finished_at = datetime.now(UTC).isoformat()
    csv_path = output_dir / "jpl-neo-training.csv"
    raw_path = output_dir / "jpl-sbdb-query-raw.json"
    manifest_path = output_dir / "jpl-neo-training.metadata.json"

    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    raw_archive = {
        "source": SOURCE_NAME,
        "documentation": SOURCE_DOC,
        "retrieval_started_at": started_at,
        "retrieval_finished_at": finished_at,
        "query": query,
        "pagination_note": "Pages are separate requests; the upstream database may change between requests.",
        "pages": raw_pages,
    }
    raw_path.write_text(json.dumps(raw_archive, indent=2), encoding="utf-8")
    csv_hash = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    raw_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    manifest = {
        "source_name": SOURCE_NAME,
        "source_url": API_URL,
        "documentation_url": SOURCE_DOC,
        "source_version": api_version,
        "retrieval_started_at": started_at,
        "retrieval_finished_at": finished_at,
        "query": query,
        "page_count": len(raw_pages),
        "rows_exported": len(rows),
        "upstream_count_reported": expected_count,
        "count_matches_export": expected_count is None or expected_count == len(rows),
        "dataset_sha256": csv_hash,
        "raw_archive_sha256": raw_hash,
        "csv_file": csv_path.name,
        "raw_file": raw_path.name,
        "limitations": [
            "The JPL database can change between paginated requests; this export is not an atomic database snapshot.",
            "Missing measurements remain blank and are not replaced in the source export.",
            "JPL orbit-class labels are source labels; this baseline evaluates label reproduction, not independent discovery.",
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/jpl-neo"))
    parser.add_argument("--page-size", type=int, default=5000)
    args = parser.parse_args()
    print(json.dumps(fetch_jpl_neo_dataset(args.output_dir, args.page_size), indent=2))  # noqa: T201


if __name__ == "__main__":
    main()

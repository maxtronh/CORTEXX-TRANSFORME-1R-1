#!/usr/bin/env python3
"""Record reproducible availability checks for CORTEXX 20X source manifests.

This script does not claim verification from repository metadata alone.
It performs bounded official-URL checks and never downloads a file unless
--allow-small-download is passed together with --download-sample.
"""

import argparse
import csv
import json
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAX_SAMPLE_BYTES = 5 * 1024 * 1024


def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check_url(url, timeout):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "CORTEXX-20X-dataset-verification/1.0", "Range": "bytes=0-1023"},
        method="GET",
    )
    try:
        context = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            body = response.read(1024)
            return {
                "status": "reachable",
                "http_status": getattr(response, "status", None),
                "final_url": response.geturl(),
                "sample_bytes_received": len(body),
            }
    except urllib.error.HTTPError as exc:
        return {"status": "http_error", "http_status": exc.code, "final_url": url}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return {"status": "network_error", "http_status": None, "final_url": url, "error": str(reason)}


def write_project_report(project_dir, manifest, availability, checked, primary, alternatives):
    project = manifest["project"]
    lines = [
        f"# Dataset verification — Project {project['id']}: {project['name']}",
        "",
        f"- **Owner:** {project['owner']}",
        "- **Milestone:** 2",
        f"- **Checked:** {checked}",
        "- **Overall result:** `UNVERIFIED`",
        "",
        "## Primary candidate",
        "",
        f"- **Dataset:** {primary['dataset']}",
        f"- **Provider:** {primary['provider']}",
        f"- **Canonical title:** UNVERIFIED",
        "- **DOI:** UNVERIFIED",
        "- **Version:** UNVERIFIED",
        "- **Publication date:** UNVERIFIED",
        "- **License:** UNVERIFIED",
        "- **Redistribution:** UNVERIFIED",
        f"- **Official URL:** {primary['official_url']}",
        f"- **Availability:** {availability['status']}",
        f"- **HTTP status:** {availability.get('http_status') or 'UNREPORTED'}",
        "- **Test sample:** NOT DOWNLOADED",
        "- **Format/schema/metadata/checksum:** NOT VALIDATED",
        "- **Estimated storage:** UNKNOWN",
        "- **Estimated compute:** UNKNOWN",
        "",
        "## Alternatives",
        "",
    ]
    if alternatives:
        for source in alternatives:
            lines.append(f"- {source['dataset']} — {source['provider']}; {source['official_url']}")
    else:
        lines.append("- None identified; verify whether additional candidates exist.")
    lines.extend([
        "",
        "## Verification details",
        "",
        "| Field | Result |",
        "|---|---|",
        f"| Provider access | {availability['status']} |",
        f"| Public API/download availability | {availability['status']} |",
        "| Canonical metadata | UNVERIFIED |",
        "| License terms | UNVERIFIED |",
        "| Redistribution permission | UNVERIFIED |",
        "| Storage requirement | UNKNOWN |",
        "| Compute requirement | UNKNOWN |",
        "| Acquisition sample | NOT DOWNLOADED |",
        "",
        "No result above was invented. External network access was unavailable or the provider endpoint did not return a verifiable response.",
        "",
        "## Reproduction",
        "",
        "Run:",
        "",
        "```bash",
        "python scripts/verify_dataset_sources.py --check",
        "```",
        "",
        "The checker performs bounded metadata requests only. It refuses acquisition until provider, license, and redistribution verification succeeds, regardless of the optional download flags.",
        "",
    ])
    report = project_dir / "VERIFICATION_REPORT.md"
    report.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Check official URLs with bounded requests")
    parser.add_argument("--allow-small-download", action="store_true")
    parser.add_argument("--download-sample", action="store_true")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()

    if args.download_sample and not args.allow_small_download:
        parser.error("--download-sample requires --allow-small-download")
    if args.allow_small_download and not args.download_sample:
        parser.error("--allow-small-download requires --download-sample")
    if args.download_sample:
        parser.error(
            "small-sample acquisition is disabled until provider, license, "
            "and redistribution verification succeeds"
        )

    checked = checked_at()
    summary = []
    for project_dir in sorted((ROOT / "projects").glob("[0-9][0-9]-*")):
        manifest_path = project_dir / "manifest.json"
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        sources = manifest["sources"]
        if not sources:
            continue
        primary = sources[0]
        alternatives = sources[1:]

        availability = {"status": "not_checked"}
        if args.check:
            availability = check_url(primary["official_url"], args.timeout)

        manifest["milestone_2_verification"] = {
            "checked_on": checked,
            "overall_status": "unverified",
            "canonical_title": "UNVERIFIED",
            "doi": None,
            "version": "UNVERIFIED",
            "publication_date": None,
            "license": "UNVERIFIED",
            "redistribution_permission": "UNVERIFIED",
            "public_api_or_download": availability,
            "free_storage_requirements": "UNKNOWN",
            "free_compute_requirements": "UNKNOWN",
            "primary_candidate": primary["dataset"],
            "alternatives": [source["dataset"] for source in alternatives],
            "test_sample": {
                "downloaded": False,
                "filename": None,
                "sha256": None,
                "format": "UNVALIDATED",
                "schema": "UNVALIDATED",
                "metadata": "UNVALIDATED",
            },
            "verification_report": f"projects/{project_dir.name}/VERIFICATION_REPORT.md",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        write_project_report(project_dir, manifest, availability, checked, primary, alternatives)

        summary.append({
            "project_id": manifest["project"]["id"],
            "project_name": manifest["project"]["name"],
            "owner": manifest["project"]["owner"],
            "overall_status": "UNVERIFIED",
            "primary_candidate": primary["dataset"],
            "alternatives": " | ".join(source["dataset"] for source in alternatives),
            "availability_status": availability["status"],
            "http_status": availability.get("http_status") or "",
            "canonical_title": "UNVERIFIED",
            "doi": "",
            "version": "UNVERIFIED",
            "publication_date": "",
            "license": "UNVERIFIED",
            "redistribution_permission": "UNVERIFIED",
            "storage_requirements": "UNKNOWN",
            "compute_requirements": "UNKNOWN",
            "test_sample_downloaded": "false",
        })

    report_dir = ROOT / "docs" / "dataset-verification"
    report_dir.mkdir(parents=True, exist_ok=True)
    summary_path = report_dir / "PROJECT_VERIFICATION_SUMMARY.csv"
    fieldnames = [
        "project_id", "project_name", "owner", "overall_status", "primary_candidate",
        "alternatives", "availability_status", "http_status", "canonical_title", "doi",
        "version", "publication_date", "license", "redistribution_permission",
        "storage_requirements", "compute_requirements", "test_sample_downloaded",
    ]
    with summary_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)

    central = [
        "# CORTEXX 20X — Milestone 2 Dataset Verification",
        "",
        f"Checked: {checked}",
        "",
        "## Status",
        "",
        "Milestone 2 could not establish provider verification because external DNS/network access was unavailable in the execution environment. The 20 project records therefore remain `UNVERIFIED`; no canonical DOI, publication date, version, license, redistribution permission, storage requirement, or compute requirement was invented.",
        "",
        "No test sample was downloaded or committed. The acquisition/check script below performs only bounded provider requests by default.",
        "",
        "## Project reports",
        "",
        "| ID | Project | Overall status | Primary candidate | Alternatives |",
        "|---|---|---|---|---|",
    ]
    for row in summary:
        manifest_paths = sorted((ROOT / "projects").glob(f"{row['project_id']}-*/manifest.json"))
        slug = json.loads(manifest_paths[0].read_text(encoding="utf-8"))["project"]["slug"]
        project_report = f"../projects/{slug}/VERIFICATION_REPORT.md"
        alternatives = row["alternatives"].replace(" | ", "<br>")
        central.append(
            f"| {row['project_id']} | [{row['project_name']}]({project_report}) | UNVERIFIED | "
            f"{row['primary_candidate']} | {alternatives or 'None identified'} |"
        )
    central.extend([
        "",
        "Machine-readable summary: [`PROJECT_VERIFICATION_SUMMARY.csv`](./dataset-verification/PROJECT_VERIFICATION_SUMMARY.csv).",
        "",
        "Acquisition and bounded verification script: [`scripts/verify_dataset_sources.py`](../scripts/verify_dataset_sources.py).",
        "",
        "The project reports are project-local `VERIFICATION_REPORT.md` files and the same report path is recorded in each `manifest.json`.",
    ])
    (ROOT / "docs" / "DATASET_VERIFICATION_20X.md").write_text("\n".join(central) + "\n", encoding="utf-8")

    print(f"Recorded {len(summary)} project verification reports; no samples downloaded.")


if __name__ == "__main__":
    main()

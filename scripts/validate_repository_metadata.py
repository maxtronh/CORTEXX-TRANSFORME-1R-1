"""Validate repository metadata and changed-file safety without network access."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

EXPECTED_PROJECT_IDS = {f"{number:02d}" for number in range(1, 21)}
REGISTER_COLUMNS = {
    "project_id",
    "project_name",
    "owner",
    "wave",
    "initial_scope",
    "first_candidate_data_sources",
    "status",
}
RAW_EXTENSIONS = {
    ".fits",
    ".grb",
    ".grib",
    ".h5",
    ".hdf",
    ".hdf4",
    ".hdf5",
    ".nc",
    ".nc4",
    ".parquet",
    ".tar",
    ".tif",
    ".tiff",
    ".zip",
    ".zarr",
    ".gz",
}
SECRET_PATTERNS = (
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(
        r"""(?i)\b["']?(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)["']?\s*[:=]\s*"""
        r"""["']?(?!\$\{|<|your_|example|placeholder|changeme|none|null)[A-Za-z0-9/+._=-]{16,}"""
    ),
)
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(((?:[^()]|\([^()]*\))*)\)")
MARKDOWN_REFERENCE = re.compile(r"(?m)^\s*\[[^\]]+\]:\s*(\S+)")
HTML_LINK = re.compile(r"""(?i)\b(?:href|src)=["']([^"']+)["']""")


class Validation:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.errors: list[str] = []
        self.counts: dict[str, int] = {}

    def error(self, message: str) -> None:
        self.errors.append(message)

    def tracked_files(self) -> list[Path]:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=self.root,
            check=True,
            capture_output=True,
        )
        return [
            self.root / item.decode()
            for item in result.stdout.split(b"\0")
            if item
        ]

    def changed_files(self, base_ref: str) -> set[Path]:
        names: set[str] = set()
        commands = [
            ["git", "diff", "--name-only", "-z", "--diff-filter=ACMRT", f"{base_ref}...HEAD"],
            ["git", "diff", "--name-only", "-z", "--diff-filter=ACMRT"],
            ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT"],
            ["git", "ls-files", "--others", "--exclude-standard", "-z"],
        ]
        for index, command in enumerate(commands):
            result = subprocess.run(
                command,
                cwd=self.root,
                check=False,
                capture_output=True,
            )
            if result.returncode != 0:
                diagnostic = result.stderr.decode("utf-8", errors="replace").strip()
                self.error(
                    f"Git changed-file discovery failed ({' '.join(command)}): "
                    f"{diagnostic or 'unknown Git error'}"
                )
                if index == 0:
                    return set(self.tracked_files())
                continue
            names.update(
                item.decode("utf-8", errors="surrogateescape")
                for item in result.stdout.split(b"\\0")
                if item
            )
        return {self.root / name for name in names}

    def validate_csv_and_json(self, files: list[Path]) -> None:
        csv_files = [path for path in files if path.suffix.lower() == ".csv" and path.is_file()]
        json_files = [
            path
            for path in files
            if path.suffix.lower() == ".json" and path.is_file()
        ]
        for path in csv_files:
            relative = path.relative_to(self.root)
            try:
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.reader(stream, strict=True)
                    rows = list(reader)
                if rows and len(set(rows[0])) != len(rows[0]):
                    self.error(f"{relative}: duplicate CSV column names")
            except (OSError, UnicodeError, csv.Error) as exc:
                self.error(f"{relative}: invalid CSV: {exc}")
        for path in json_files:
            relative = path.relative_to(self.root)
            try:
                with path.open(encoding="utf-8") as stream:
                    json.load(stream)
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                self.error(f"{relative}: invalid JSON: {exc}")
        self.counts["CSV files parsed"] = len(csv_files)
        self.counts["JSON files parsed"] = len(json_files)

    def validate_project_register(self) -> None:
        register_path = self.root / "docs" / "PROJECT_REGISTER.csv"
        if not register_path.is_file():
            self.error("docs/PROJECT_REGISTER.csv is missing")
            return
        try:
            with register_path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                fieldnames = set(reader.fieldnames or [])
                if not REGISTER_COLUMNS.issubset(fieldnames):
                    self.error(
                        "docs/PROJECT_REGISTER.csv is missing columns: "
                        + ", ".join(sorted(REGISTER_COLUMNS - fieldnames))
                    )
                    return
                rows = list(reader)
        except (OSError, UnicodeError, csv.Error) as exc:
            self.error(f"docs/PROJECT_REGISTER.csv: invalid CSV: {exc}")
            return

        ids = [(row.get("project_id") or "").strip() for row in rows]
        if len(ids) != len(set(ids)):
            self.error("docs/PROJECT_REGISTER.csv contains duplicate project IDs")
        if set(ids) != EXPECTED_PROJECT_IDS:
            missing = sorted(EXPECTED_PROJECT_IDS - set(ids))
            unexpected = sorted(set(ids) - EXPECTED_PROJECT_IDS)
            self.error(f"project IDs mismatch; missing={missing}, unexpected={unexpected}")
        if len(rows) != 20:
            self.error(f"expected 20 project register rows, found {len(rows)}")

        projects_path = self.root / "projects"
        if not projects_path.is_dir():
            self.error("projects/ directory is missing")
            return
        project_directories = [
            path.name
            for path in projects_path.iterdir()
            if path.is_dir() and re.match(r"^\d{2}-", path.name)
        ]
        directory_ids = [name[:2] for name in project_directories]
        if len(directory_ids) != len(set(directory_ids)):
            self.error("multiple project directories use the same project ID")
        if set(directory_ids) != EXPECTED_PROJECT_IDS:
            self.error(
                "project directories must map IDs 01–20; found "
                + ", ".join(sorted(directory_ids))
            )
        for row in rows:
            project_id = (row.get("project_id") or "").strip()
            if not (row.get("project_name") or "").strip() or not (row.get("owner") or "").strip():
                self.error(f"project {project_id}: name and owner must be nonempty")
        self.counts["project IDs validated"] = len(ids)

    def validate_manifests(self, files: list[Path]) -> None:
        manifests = [
            path
            for path in files
            if path.name == "manifest.json" and "projects" in path.relative_to(self.root).parts
        ]
        for path in manifests:
            relative = path.relative_to(self.root)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue  # The JSON parser already reports the syntax error.
            if not isinstance(data, dict):
                self.error(f"{relative}: expected a JSON object")
                continue
            project = data.get("project")
            if not isinstance(project, dict):
                self.error(f"{relative}: expected a project object")
                continue
            directory = path.parent.name
            expected_id = directory[:2]
            if project.get("id") != expected_id:
                self.error(
                    f"{relative}: project.id {project.get('id')!r} "
                    f"does not match directory ID {expected_id}"
                )
            if project.get("slug") and project["slug"] != directory:
                self.error(f"{relative}: project.slug does not match directory {directory}")
            self._validate_verified_claims(data, relative)
        self.counts["project manifests checked"] = len(manifests)

    def _validate_verified_claims(self, value: object, relative: Path) -> None:
        if isinstance(value, dict):
            status_fields = ("overall_status", "manifest_status", "verification_status")
            claims_verified = any(
                isinstance(value.get(field), str)
                and value[field].lower() == "verified"
                for field in status_fields
            )
            claims_verified = claims_verified or (
                isinstance(value.get("status"), str)
                and value["status"].lower() == "verified"
                and any(key in value for key in ("provider", "dataset", "canonical_title"))
            )
            if claims_verified:
                license_info = value.get("license")
                redistribution = value.get("redistribution_permission")
                checked = value.get("checked_on") or value.get("verification_timestamp")
                evidence = value.get("verification_evidence") or value.get("evidence_url")
                provider = value.get("provider")
                title = value.get("dataset") or value.get("canonical_title")
                source_url = value.get("official_url") or value.get("canonical_url")
                if isinstance(license_info, dict):
                    license_verified = str(license_info.get("status", "")).lower() == "verified"
                    license_verified = license_verified and bool(license_info.get("statement"))
                else:
                    license_verified = False
                redistribution_verified = redistribution is True or (
                    isinstance(redistribution, str)
                    and redistribution.lower() in {"verified", "permitted", "allowed", "yes"}
                )
                if (
                    not provider
                    or not title
                    or not isinstance(source_url, str)
                    or urlsplit(source_url).scheme not in {"http", "https"}
                    or not license_verified
                    or not redistribution_verified
                    or not checked
                    or not isinstance(evidence, str)
                    or urlsplit(evidence).scheme not in {"http", "https"}
                ):
                    self.error(
                        f"{relative}: VERIFIED claim lacks license, redistribution, "
                        "timestamp, or explicit evidence"
                    )
            for child in value.values():
                self._validate_verified_claims(child, relative)
        elif isinstance(value, list):
            for child in value:
                self._validate_verified_claims(child, relative)

    def validate_links(self, markdown_files: set[Path]) -> None:
        checked = 0
        for path in sorted(markdown_files):
            if not path.is_file() or path.suffix.lower() != ".md":
                continue
            relative = path.relative_to(self.root)
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                self.error(f"{relative}: cannot read Markdown: {exc}")
                continue
            destinations = (
                MARKDOWN_LINK.findall(text)
                + MARKDOWN_REFERENCE.findall(text)
                + HTML_LINK.findall(text)
            )
            for destination in destinations:
                destination = destination.strip()
                if destination.startswith("<") and ">" in destination:
                    target = destination[1 : destination.index(">")]
                else:
                    pieces = destination.split(maxsplit=1)
                    if not pieces:
                        continue
                    target = pieces[0]
                if not target:
                    continue
                parsed = urlsplit(target)
                if parsed.scheme or target.startswith(("//", "#")):
                    continue
                path_part = unquote(parsed.path)
                if not path_part:
                    continue
                candidate = (
                    self.root / path_part.lstrip("/")
                    if path_part.startswith("/")
                    else path.parent / path_part
                )
                resolved = candidate.resolve()
                try:
                    resolved.relative_to(self.root.resolve())
                except ValueError:
                    self.error(f"{relative}: link escapes repository: {target}")
                    continue
                if not resolved.exists():
                    self.error(f"{relative}: broken local link: {target}")
            checked += 1
        self.counts["Markdown files link-checked"] = checked

    def validate_repository_safety(self, tracked_files: list[Path], changed_files: set[Path]) -> None:
        gitignore = self.root / ".gitignore"
        ignore_lines = {
            line.strip()
            for line in (gitignore.read_text(encoding="utf-8").splitlines() if gitignore.is_file() else [])
            if line.strip() and not line.lstrip().startswith(("#", "!"))
        }
        required_rules = {
            "data/raw/": {"data/raw/", "/data/raw/"},
            "data/interim/": {"data/interim/", "/data/interim/"},
            ".env": {".env", ".env*"},
            "secrets/": {"secrets/", "/secrets/"},
            "credentials/": {"credentials/", "/credentials/"},
        }
        for required, accepted in required_rules.items():
            if not ignore_lines.intersection(accepted):
                self.error(f".gitignore is missing active exclusion {required!r}")

        repository_files = set(tracked_files) | changed_files
        for path in repository_files:
            if not path.is_file():
                continue
            relative = path.relative_to(self.root)
            parts = {part.lower() for part in relative.parts}
            if parts.intersection({"secrets", "credentials", "raw", "interim"}):
                self.error(f"tracked sensitive/raw-data path: {relative}")
            if relative.name.startswith(".env") and relative.name != ".env.example":
                self.error(f"tracked environment file is not allowed: {relative}")
            if path.suffix.lower() in RAW_EXTENSIONS or any(
                part.lower().endswith(".zarr") for part in relative.parts[:-1]
            ):
                self.error(f"tracked raw geospatial data file is not allowed: {relative}")

        scanned = 0
        for path in sorted(changed_files):
            if (
                not path.is_file()
                or path.suffix.lower() in RAW_EXTENSIONS
                or any(part.lower().endswith(".zarr") for part in path.relative_to(self.root).parts[:-1])
                or path.name.startswith(".env")
                and path.name != ".env.example"
            ):
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                if any(pattern.search(line) for pattern in SECRET_PATTERNS):
                    self.error(
                        f"{path.relative_to(self.root)}:{line_number}: "
                        "possible credential or private key detected"
                    )
            scanned += 1
        self.counts["changed text files secret-scanned"] = scanned
        self.counts["tracked and changed paths safety-checked"] = len(repository_files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help="check local links and secrets only in changed files",
    )
    parser.add_argument(
        "--base-ref",
        default="origin/main",
        help="base Git ref used with --changed-only (default: origin/main)",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    validation = Validation(root)
    tracked = validation.tracked_files()
    all_files = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and not any(part in {".git", ".venv", "venv", "node_modules", "__pycache__"} for part in path.parts)
    ]
    validation.validate_csv_and_json(all_files)
    validation.validate_project_register()
    validation.validate_manifests(all_files)

    if args.changed_only:
        changed = validation.changed_files(args.base_ref)
        markdown = changed
        security_scope = changed
    else:
        markdown = {path for path in all_files if path.suffix.lower() == ".md"}
        security_scope = set(all_files)
    validation.validate_links(markdown)
    validation.validate_repository_safety(tracked, security_scope)

    for label, count in validation.counts.items():
        print(f"{label}: {count}")
    if validation.errors:
        for error in validation.errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"Validation failed with {len(validation.errors)} error(s).", file=sys.stderr)
        return 1
    print("Repository metadata validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Project 04 Coastal — shoreline / tide CSV connector.

Offline connector for shoreline-change observations and supporting tide
records, modelled on the Project 01 FIRMS connector conventions
(``shared/data_ingestion/connectors/firms_connector.py``): parsing is
header-driven, ``#`` banner lines are skipped, and a banner containing
"synthetic" (case-insensitive) always forces the synthetic origin.

Origin handling is fail-closed. If neither a synthetic banner nor an
explicit ``synthetic=`` flag declares the data origin, parsing raises
``DataValidationError`` rather than silently labeling the data REAL.

Phase 1 has no network retrieval. There is deliberately no HTTP client
here; the ``fetch``/``fetch_tide`` stubs raise ``DataConfigError`` and
direct callers to the offline ``fetch_from_file``/``fetch_tide_from_file``
methods. Live Landsat/MODIS/tide acquisition is blocked pending the
dataset audit with access (see ``submissions/sumit-coastal/DATA_AUDIT.md``).
"""

import csv
import io
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from shared.data_ingestion.exceptions import (
    DataConfigError,
    DataFetchError,
    DataParseError,
    DataValidationError,
)


def _parse_csv_payload(
    text: str,
    *,
    required_fields: tuple[str, ...],
    schema_label: str,
    source: str,
    synthetic: bool | None,
) -> dict[str, Any]:
    """Parse CSV text with FIRMS-style banner/header handling.

    Shared by the shoreline and tide parsers so both apply the same
    banner-forced synthetic origin and fail-closed origin rule.

    Raises:
        DataParseError: If the payload is not text, contains no header
            row, or the header is not a recognized schema.
        DataValidationError: If the data origin is undeclared (no
            synthetic banner and no explicit ``synthetic=`` flag).
    """
    if not isinstance(text, str):
        raise DataParseError(f"{schema_label} CSV payload must be text", raw_data=text)

    kept_lines: list[str] = []
    banner_lines: list[str] = []
    for line in text.lstrip("\ufeff").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            banner_lines.append(stripped)
            continue
        kept_lines.append(line)

    if not kept_lines:
        raise DataParseError(
            f"{schema_label} CSV payload contains no header row",
            raw_data=text[:500],
        )

    reader = csv.DictReader(
        io.StringIO("\n".join(kept_lines)),
        skipinitialspace=True,
        restkey="_extra",
        restval=None,
    )
    try:
        raw_header = reader.fieldnames or []
        header = [(name or "").strip() for name in raw_header]
        reader.fieldnames = header

        # Duplicate header names would silently collapse in the
        # name-keyed record dicts below; reject them as a parse error.
        seen: set[str] = set()
        duplicates: list[str] = []
        for name in header:
            if name in seen and name not in duplicates:
                duplicates.append(name)
            seen.add(name)
        if duplicates:
            raise DataParseError(
                f"CSV header has duplicate field name(s) for {schema_label}: "
                f"{duplicates}",
                raw_data=text[:500],
                details={"duplicate_fields": duplicates, "header": header},
            )

        missing = [name for name in required_fields if name not in header]
        if missing:
            raise DataParseError(
                f"CSV header is not a recognized {schema_label} schema",
                raw_data=text[:500],
                details={"missing_fields": missing, "header": header},
            )

        records: list[dict[str, Any]] = []
        for row in reader:
            record: dict[str, Any] = {}
            for name in header:
                value = row.get(name)
                record[name] = value.strip() if isinstance(value, str) else value
            extra = row.get("_extra")
            if extra:
                record["_extra"] = [
                    value.strip() if isinstance(value, str) else value
                    for value in extra
                ]
            records.append(record)
    except csv.Error as exc:
        # e.g. a field exceeding csv's default size limit: surface as
        # the pipeline's parse-error type (caught by CLI main) instead
        # of an uncaught _csv.Error traceback. Size/streaming caps are
        # a Phase-2 gate; Phase 1 only converts the error type.
        raise DataParseError(
            f"{schema_label} CSV parse error: {exc}",
            raw_data=text[:500],
            details={"source": source, "error": str(exc)},
        ) from exc

    banner_mentions_synthetic = any(
        "synthetic" in line.lower() for line in banner_lines
    )
    if banner_mentions_synthetic:
        resolved_synthetic = True
    elif synthetic is not None:
        resolved_synthetic = bool(synthetic)
    else:
        # Origin not declared and no banner: fail closed instead of
        # labeling data as REAL by default.
        raise DataValidationError(
            f"Data origin not declared for {schema_label} input: the payload "
            "has no SYNTHETIC banner and no explicit synthetic/real origin "
            "was provided. Pass synthetic=True or synthetic=False (or "
            "--synthetic/--real on the CLI).",
            details={"source": source},
        )

    return {
        "records": records,
        "record_count": len(records),
        "format": "csv",
        "header": header,
        "source": source,
        "retrieval_timestamp": datetime.now(timezone.utc).isoformat(),
        "synthetic": resolved_synthetic,
    }


class ShorelineCSVConnector:
    """Offline CSV connector for Project 04 shoreline and tide records.

    The shoreline parser accepts rows whose header contains the required
    shoreline columns (additional optional columns are preserved verbatim
    for the pipeline). The tide parser applies the same header/banner
    logic to tide records. Validation of individual values (ranges,
    timezone awareness, duplicates) is the pipeline's job, mirroring the
    FIRMS connector/pipeline split.
    """

    # Columns a shoreline CSV header must provide to be recognized.
    # ``product``/``product_version`` columns must exist; blank or
    # VERIFY/unknown *values* are pipeline warnings, not parse errors.
    REQUIRED_FIELDS = (
        "transect_id",
        "observed_at",
        "latitude",
        "longitude",
        "sensor",
        "product",
        "product_version",
        "cross_shore_distance_m",
    )
    # Columns a tide CSV header must provide. ``product_version`` is
    # optional for tide records; ``tide_datum`` is carried verbatim.
    TIDE_REQUIRED_FIELDS = (
        "station_id",
        "observed_at",
        "tide_height_m",
        "tide_datum",
    )

    def parse_csv(
        self, text: str, *, synthetic: bool | None = None
    ) -> dict[str, Any]:
        """Parse shoreline CSV text into records without network I/O.

        Blank lines and ``#`` banner lines are skipped. Header names and
        values are stripped. Rows with missing values are preserved (with
        ``None`` for absent trailing columns) so validation can flag them.

        Args:
            text: Raw shoreline CSV text.
            synthetic: Explicit synthetic-data flag. A ``#`` banner
                containing "synthetic" (case-insensitive) always forces
                ``True``.

        Returns:
            Dictionary with records, record count, header, source
            metadata, retrieval timestamp, and the resolved synthetic
            flag (never ``None``: undeclared origin raises).

        Raises:
            DataParseError: If no header row remains or the header is
                not a recognized shoreline schema.
            DataValidationError: If the data origin is undeclared.
        """
        return _parse_csv_payload(
            text,
            required_fields=self.REQUIRED_FIELDS,
            schema_label="shoreline",
            source="ShorelineCSV",
            synthetic=synthetic,
        )

    def fetch_from_file(
        self,
        path: str | Path,
        *,
        synthetic: bool | None = None,
    ) -> dict[str, Any]:
        """Read and parse a shoreline CSV file. This is the offline path."""
        return self._read_and_parse(
            path,
            parser=self.parse_csv,
            label="shoreline",
            synthetic=synthetic,
        )

    def parse_tide_csv(
        self, text: str, *, synthetic: bool | None = None
    ) -> dict[str, Any]:
        """Parse tide CSV text with the same header/banner logic.

        Tide records are keyed by ``station_id`` and ``observed_at``;
        ``tide_datum`` is preserved verbatim for the pipeline (it is
        never converted between datums anywhere in Phase 1).
        """
        return _parse_csv_payload(
            text,
            required_fields=self.TIDE_REQUIRED_FIELDS,
            schema_label="tide",
            source="TideCSV",
            synthetic=synthetic,
        )

    def fetch_tide_from_file(
        self,
        path: str | Path,
        *,
        synthetic: bool | None = None,
    ) -> dict[str, Any]:
        """Read and parse a tide CSV file. This is the offline path."""
        return self._read_and_parse(
            path,
            parser=self.parse_tide_csv,
            label="tide",
            synthetic=synthetic,
        )

    def fetch(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Live shoreline retrieval is not implemented in Phase 1.

        Raises:
            DataConfigError: Always. Use :meth:`fetch_from_file` with a
                local CSV file for offline work.
        """
        raise DataConfigError(
            "Live network retrieval is not implemented in Phase 1 for "
            "Project 04 Coastal; use fetch_from_file() for offline data.",
            details={"offline_method": "fetch_from_file"},
        )

    def fetch_tide(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Live tide retrieval is not implemented in Phase 1.

        Raises:
            DataConfigError: Always. Use :meth:`fetch_tide_from_file`
                with a local CSV file for offline work.
        """
        raise DataConfigError(
            "Live network retrieval is not implemented in Phase 1 for "
            "Project 04 Coastal tide data; use fetch_tide_from_file() "
            "for offline data.",
            details={"offline_method": "fetch_tide_from_file"},
        )

    @staticmethod
    def _read_and_parse(path, *, parser, label, synthetic):
        file_path = Path(path)
        try:
            text = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise DataFetchError(
                f"Failed to read {label} file: {file_path.name}",
                details={"path": file_path.name, "error": str(exc)},
            ) from exc
        except UnicodeDecodeError as exc:
            raise DataParseError(
                f"{label.capitalize()} file is not valid UTF-8: {file_path.name}",
                details={"path": file_path.name, "error": str(exc)},
            ) from exc
        return parser(text, synthetic=synthetic)

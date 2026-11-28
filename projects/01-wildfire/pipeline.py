"""Project 01 Wildfire — data pipeline.

End-to-end offline pipeline for NASA FIRMS MODIS/VIIRS active fire detections.
The pipeline retrieves FIRMS-format CSV records, validates them, normalizes
valid records into timezone-aware detections, and writes JSON/CSV outputs plus
a provenance report.

The output describes active fire detections only. It is not a prediction,
forecast, spread model, or risk assessment.
"""

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_REPO_ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    # Direct script execution puts projects/01-wildfire on sys.path, not the
    # repository root. Add the root so shared.* imports resolve.
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))

from shared.data_ingestion.connectors.firms_connector import FIRESMODISVIIRSConnector
from shared.data_ingestion.exceptions import DataIngestionError, DataValidationError
from shared.data_ingestion.validation.engine import ValidationEngine
from shared.data_ingestion.validation.result import ValidationIssue


def _is_blank(value: Any) -> bool:
    """Return True for None or whitespace-only strings."""
    return value is None or (isinstance(value, str) and not value.strip())


def _issue(
    field: str | None,
    message: str,
    severity: str,
    code: str,
    value: Any = None,
) -> ValidationIssue:
    """Build a ValidationIssue with the project's standard shape."""
    return ValidationIssue(
        field=field,
        message=message,
        severity=severity,
        code=code,
        value=value,
    )


def _numeric_range_rule(min_value: float, max_value: float) -> Callable:
    """Build a rule that requires a finite numeric value within a range."""

    def rule(record: dict[str, Any], field_name: str | None, field_value: Any):
        if _is_blank(field_value):
            return []
        try:
            number = float(field_value)
        except (TypeError, ValueError):
            return [
                _issue(
                    field_name,
                    f"Value {field_value!r} is not numeric",
                    "error",
                    "not_numeric",
                    field_value,
                )
            ]
        if not math.isfinite(number):
            return [
                _issue(
                    field_name,
                    f"Value {field_value!r} is not finite",
                    "error",
                    "not_finite",
                    field_value,
                )
            ]
        if number < min_value or number > max_value:
            return [
                _issue(
                    field_name,
                    f"Value {number} is outside range [{min_value}, {max_value}]",
                    "error",
                    "out_of_range",
                    number,
                )
            ]
        return []

    return rule


def _brightness_rule(
    record: dict[str, Any],
    field_name: str | None,
    field_value: Any,
):
    """Validate the brightness column that the input header actually provides."""
    if _is_blank(field_value):
        return [
            _issue(
                field_name,
                "Brightness value is missing",
                "warning",
                "missing_brightness_value",
                field_value,
            )
        ]
    try:
        number = float(field_value)
    except (TypeError, ValueError):
        return [
            _issue(
                field_name,
                f"Brightness value {field_value!r} is not numeric",
                "error",
                "not_numeric",
                field_value,
            )
        ]
    if not math.isfinite(number):
        return [
            _issue(
                field_name,
                f"Brightness value {field_value!r} is not finite",
                "error",
                "not_finite",
                field_value,
            )
        ]
    if number <= 0:
        return [
            _issue(
                field_name,
                f"Brightness value {number} must be greater than zero",
                "error",
                "not_positive",
                number,
            )
        ]
    return []


def _brightness_presence_rule(brightness_field: str | None) -> Callable:
    """Warn when neither supported brightness column is present."""

    def rule(record: dict[str, Any], field_name: str | None, field_value: Any):
        if brightness_field is None:
            return [
                _issue(
                    None,
                    "No brightness column ('brightness' or 'bright_ti4') is present; "
                    "brightness was not validated",
                    "warning",
                    "missing_brightness_field",
                )
            ]
        return []

    return rule


def _acq_date_rule(
    record: dict[str, Any],
    field_name: str | None,
    field_value: Any,
):
    """Validate that acq_date is a parseable YYYY-MM-DD date."""
    if _is_blank(field_value):
        return []
    try:
        datetime.strptime(str(field_value).strip(), "%Y-%m-%d")
    except (TypeError, ValueError):
        return [
            _issue(
                field_name,
                f"acq_date {field_value!r} is not a valid YYYY-MM-DD date",
                "error",
                "invalid_date",
                field_value,
            )
        ]
    return []


def _parse_acq_time(value: Any) -> tuple[int, int, int]:
    """Parse a FIRMS integer HHMM value into (hour, minute, second).

    FIRMS does not zero-pad acq_time: ``1`` is 00:01, ``631`` is 06:31, and
    ``1425`` is 14:25.
    """
    text = str(value).strip()
    if not text.isdigit() or not 1 <= len(text) <= 4:
        raise ValueError("acq_time must be 1-4 digits in HHMM form (not zero-padded)")
    numeric = int(text)
    if numeric > 2359 or numeric % 100 >= 60:
        raise ValueError("acq_time must be a valid HHMM value between 0 and 2359")
    return numeric // 100, numeric % 100, 0


def _acq_time_rule(
    record: dict[str, Any],
    field_name: str | None,
    field_value: Any,
):
    """Validate a non-padded FIRMS HHMM acquisition time."""
    if _is_blank(field_value):
        return []
    try:
        _parse_acq_time(field_value)
    except ValueError as exc:
        return [
            _issue(
                field_name,
                str(exc),
                "error",
                "invalid_time",
                field_value,
            )
        ]
    return []


def _daynight_rule(
    record: dict[str, Any],
    field_name: str | None,
    field_value: Any,
):
    """Validate the FIRMS day/night flag."""
    if _is_blank(field_value):
        return []
    if str(field_value).strip().upper() not in {"D", "N"}:
        return [
            _issue(
                field_name,
                f"daynight must be 'D' or 'N'; got {field_value!r}",
                "error",
                "invalid_daynight",
                field_value,
            )
        ]
    return []


def _confidence_rule(
    record: dict[str, Any],
    field_name: str | None,
    field_value: Any,
):
    """Validate confidence against the instrument's encoding.

    MODIS uses an integer 0-100. VIIRS uses ``l``/``n``/``h``. Unrecognized
    values are warnings, not errors, because confidence is not a required
    measurement for a detection to be usable.
    """
    if _is_blank(field_value):
        return []

    text = str(field_value).strip()
    instrument = str(record.get("instrument") or "").strip().upper()

    if "MODIS" in instrument:
        if text.isdigit() and 0 <= int(text) <= 100:
            return []
        return [
            _issue(
                field_name,
                f"MODIS confidence must be an integer 0-100; got {field_value!r}",
                "warning",
                "unrecognized_confidence",
                field_value,
            )
        ]

    if "VIIRS" in instrument:
        if text.lower() in {"l", "n", "h"}:
            return []
        return [
            _issue(
                field_name,
                f"VIIRS confidence must be 'l', 'n', or 'h'; got {field_value!r}",
                "warning",
                "unrecognized_confidence",
                field_value,
            )
        ]

    return [
        _issue(
            field_name,
            f"Confidence encoding could not be checked because instrument is "
            f"{record.get('instrument')!r}",
            "warning",
            "unknown_instrument",
            field_value,
        )
    ]


class WildfirePipeline:
    """Offline FIRMS active fire detection pipeline."""

    PIPELINE_NAME = "01-wildfire"
    DETECTION_FIELDS = (
        "latitude",
        "longitude",
        "brightness",
        "brightness_field",
        "confidence",
        "acq_date",
        "acq_time",
        "acq_time_utc",
        "observed_at",
        "satellite",
        "instrument",
        "version",
        "scan",
        "track",
        "bright_t31",
        "bright_ti5",
        "frp",
        "daynight",
        "source",
        "synthetic",
        "source_label",
    )

    def __init__(self, output_dir: Path | str | None = None):
        self.output_dir = (
            Path(output_dir)
            if output_dir is not None
            else _REPO_ROOT / "data" / "outputs" / "01-wildfire"
        )

    def run_from_text(
        self,
        csv_text: str,
        *,
        synthetic: bool | None = None,
        source_label: str,
    ) -> dict[str, Any]:
        """Run the pipeline on in-memory FIRMS CSV text."""
        connector = FIRESMODISVIIRSConnector()
        retrieval = connector.parse_csv(csv_text, synthetic=synthetic)
        return self._run(retrieval, source_label=source_label)

    def run_from_file(
        self,
        path: Path | str,
        *,
        synthetic: bool | None = None,
        source_label: str | None = None,
    ) -> dict[str, Any]:
        """Run the pipeline on a FIRMS CSV file without network access."""
        connector = FIRESMODISVIIRSConnector()
        retrieval = connector.fetch_from_file(path, synthetic=synthetic)
        label = source_label if source_label is not None else str(path)
        return self._run(retrieval, source_label=label)

    def _run(self, retrieval: dict[str, Any], *, source_label: str) -> dict[str, Any]:
        run_timestamp = datetime.now(timezone.utc).isoformat()
        records = retrieval["records"]
        header = retrieval["header"]
        synthetic = retrieval["synthetic"]
        if synthetic is None:
            raise DataValidationError(
                "Data origin not declared: the input has no SYNTHETIC banner and "
                "no explicit synthetic/real origin was provided. Pass "
                "synthetic=True or synthetic=False (or --synthetic/--real on the "
                "CLI).",
                details={"source_label": source_label},
            )
        synthetic = bool(synthetic)
        data_origin = "SYNTHETIC" if synthetic else "REAL"

        brightness_field = next(
            (
                name
                for name in FIRESMODISVIIRSConnector.BRIGHTNESS_FIELDS
                if name in header
            ),
            None,
        )

        stages: list[dict[str, Any]] = [
            {
                "name": "retrieval",
                "status": "success",
                "record_count": len(records),
                "format": retrieval["format"],
            }
        ]

        validator = self._build_validator(brightness_field)
        dataset = validator.validate_batch(records)

        validation_records: list[dict[str, Any]] = []
        error_count = 0
        warning_count = 0
        for index, result in enumerate(dataset.results):
            for issue in result.issues:
                if issue.is_error():
                    error_count += 1
                else:
                    warning_count += 1
            validation_records.append(
                {
                    "record_index": index,
                    "is_valid": result.is_valid,
                    "issues": [self._issue_to_dict(issue) for issue in result.issues],
                    "record": records[index],
                }
            )

        stages.append(
            {
                "name": "validation",
                "status": "success",
                "valid_records": dataset.valid_records,
                "invalid_records": dataset.invalid_records,
                "errors": error_count,
                "warnings": warning_count,
            }
        )

        detections: list[dict[str, Any]] = []
        for index, result in enumerate(dataset.results):
            if result.is_valid:
                detections.append(
                    self._normalize_detection(
                        records[index],
                        index,
                        synthetic=synthetic,
                        source_label=source_label,
                        brightness_field=brightness_field,
                    )
                )

        stages.append(
            {
                "name": "processing",
                "status": "success",
                "detections": len(detections),
            }
        )

        self.output_dir.mkdir(parents=True, exist_ok=True)
        detections_json = self.output_dir / "detections.json"
        detections_csv = self.output_dir / "detections.csv"
        validation_json = self.output_dir / "validation_report.json"
        pipeline_json = self.output_dir / "pipeline_report.json"

        self._write_json(
            detections_json,
            {
                "pipeline": self.PIPELINE_NAME,
                "run_timestamp": run_timestamp,
                "data_origin": data_origin,
                "source_label": source_label,
                "analysis_type": "active_fire_detections",
                "is_forecast": False,
                "count": len(detections),
                "detections": detections,
            },
        )
        self._write_detections_csv(detections_csv, detections)
        self._write_json(
            validation_json,
            {
                "pipeline": self.PIPELINE_NAME,
                "run_timestamp": run_timestamp,
                "data_origin": data_origin,
                "source_label": source_label,
                "summary": {
                    "total_records": len(records),
                    "valid_records": dataset.valid_records,
                    "invalid_records": dataset.invalid_records,
                    "errors": error_count,
                    "warnings": warning_count,
                },
                "records": validation_records,
            },
        )

        stages.append(
            {
                "name": "output",
                "status": "success",
                "files": [
                    detections_json.name,
                    detections_csv.name,
                    validation_json.name,
                    pipeline_json.name,
                ],
            }
        )

        limitations = [
            "This pipeline retrieves, validates, normalizes, and reports active "
            "fire detections only; it does not model fire spread, risk, or forecasts.",
            "FIRMS active fire detections can include false positives and are not "
            "a complete inventory of fires.",
            "Confidence encoding is instrument-specific: MODIS uses integer 0-100; "
            "VIIRS uses l/n/h.",
            "acq_time is an integer HHMM that is not zero-padded; the pipeline "
            "normalizes it to HH:MM:SS UTC.",
        ]
        if synthetic:
            limitations.insert(
                0,
                "All records in this run are synthetic fixture data, not real "
                "NASA observations.",
            )

        stages.append(
            {
                "name": "report",
                "status": "success",
                "file": pipeline_json.name,
            }
        )

        report = {
            "pipeline": self.PIPELINE_NAME,
            "run_timestamp": run_timestamp,
            "data_origin": data_origin,
            "source_label": source_label,
            "record_counts": {
                "retrieved": len(records),
                "valid": dataset.valid_records,
                "invalid": dataset.invalid_records,
                "output": len(detections),
            },
            "stages": stages,
            "validation_summary": {
                "errors": error_count,
                "warnings": warning_count,
            },
            "provenance": {
                "connector": "FIRESMODISVIIRSConnector",
                "source": source_label,
                "synthetic": synthetic,
                "retrieval_timestamp": retrieval["retrieval_timestamp"],
                "format": retrieval["format"],
                "brightness_field": brightness_field,
            },
            "analysis_type": "active_fire_detections",
            "is_forecast": False,
            "disclaimer": (
                "This report contains active fire detections only. Detections are "
                "satellite observations, not predictions, forecasts, or risk "
                "assessments. Synthetic fixture data must not be used for "
                "scientific or operational decisions."
            ),
            "limitations": limitations,
            "outputs": {
                "detections_json": detections_json.name,
                "detections_csv": detections_csv.name,
                "validation_report_json": validation_json.name,
                "pipeline_report_json": pipeline_json.name,
            },
        }
        self._write_json(pipeline_json, report)
        return report

    def _build_validator(self, brightness_field: str | None) -> ValidationEngine:
        engine = ValidationEngine(name="wildfire-firms")

        def required_fields(
            record: dict[str, Any],
            field_name: str | None,
            field_value: Any,
        ):
            issues = []
            for name in FIRESMODISVIIRSConnector.REQUIRED_FIELDS:
                value = record.get(name)
                if _is_blank(value):
                    issues.append(
                        _issue(
                            name,
                            f"Required field '{name}' is missing or empty",
                            "error",
                            "missing_required_field",
                            value,
                        )
                    )
            return issues

        engine.add_global_rule("required_fields", required_fields)
        engine.add_global_rule(
            "brightness_presence",
            _brightness_presence_rule(brightness_field),
        )
        engine.add_field_rule(
            "latitude",
            "latitude_range",
            _numeric_range_rule(-90.0, 90.0),
        )
        engine.add_field_rule(
            "longitude",
            "longitude_range",
            _numeric_range_rule(-180.0, 180.0),
        )
        if brightness_field is not None:
            engine.add_field_rule(
                brightness_field,
                "brightness_value",
                _brightness_rule,
            )
        engine.add_field_rule("acq_date", "acq_date_parseable", _acq_date_rule)
        engine.add_field_rule("acq_time", "acq_time_hhmm", _acq_time_rule)
        engine.add_field_rule("daynight", "daynight_flag", _daynight_rule)
        engine.add_field_rule("confidence", "confidence_encoding", _confidence_rule)
        return engine

    def _normalize_detection(
        self,
        record: dict[str, Any],
        index: int,
        *,
        synthetic: bool,
        source_label: str,
        brightness_field: str | None,
    ) -> dict[str, Any]:
        try:
            latitude = float(record["latitude"])
            longitude = float(record["longitude"])
            acq_date = str(record["acq_date"]).strip()
            acq_time = str(record["acq_time"]).strip()
            hour, minute, second = _parse_acq_time(acq_time)
            observed_at = datetime.strptime(acq_date, "%Y-%m-%d").replace(
                hour=hour,
                minute=minute,
                second=second,
                tzinfo=timezone.utc,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise DataValidationError(
                f"Validated record {index} could not be normalized: {exc}",
                details={"record_index": index, "record": record},
            ) from exc

        brightness = None
        if brightness_field is not None and not _is_blank(record.get(brightness_field)):
            try:
                brightness = float(record[brightness_field])
            except (TypeError, ValueError) as exc:
                raise DataValidationError(
                    f"Validated record {index} has a non-numeric brightness: {exc}",
                    details={"record_index": index, "record": record},
                ) from exc

        return {
            "latitude": latitude,
            "longitude": longitude,
            "brightness": brightness,
            "brightness_field": brightness_field,
            "confidence": record.get("confidence"),
            "acq_date": record.get("acq_date"),
            "acq_time": record.get("acq_time"),
            "acq_time_utc": f"{hour:02d}:{minute:02d}:{second:02d}",
            "observed_at": observed_at.isoformat(),
            "satellite": record.get("satellite"),
            "instrument": record.get("instrument"),
            "version": record.get("version"),
            "scan": record.get("scan"),
            "track": record.get("track"),
            "bright_t31": record.get("bright_t31"),
            "bright_ti5": record.get("bright_ti5"),
            "frp": record.get("frp"),
            "daynight": str(record.get("daynight")).strip().upper(),
            "source": "FIRMS",
            "synthetic": synthetic,
            "source_label": source_label,
        }

    @staticmethod
    def _issue_to_dict(issue: ValidationIssue) -> dict[str, Any]:
        return {
            "field": issue.field,
            "severity": issue.severity,
            "code": issue.code,
            "message": issue.message,
            "value": issue.value,
        }

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def _write_detections_csv(
        self,
        path: Path,
        detections: list[dict[str, Any]],
    ) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=self.DETECTION_FIELDS,
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(detections)


def main(argv: list[str] | None = None) -> int:
    """Run the offline pipeline from the command line."""
    parser = argparse.ArgumentParser(
        description="Run the Project 01 Wildfire offline FIRMS pipeline.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to a FIRMS-format CSV file.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: data/outputs/01-wildfire).",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="Mark the input as synthetic fixture data.",
    )
    parser.add_argument(
        "--real",
        action="store_true",
        help="Mark the input as real (non-synthetic) observation data.",
    )
    parser.add_argument(
        "--source-label",
        default=None,
        help="Human-readable source label recorded in the report.",
    )
    args = parser.parse_args(argv)

    if args.synthetic and args.real:
        print("ERROR: --synthetic and --real are mutually exclusive", file=sys.stderr)
        return 2
    synthetic = True if args.synthetic else (False if args.real else None)

    source_label = args.source_label or f"file:{args.input}"
    pipeline = WildfirePipeline(output_dir=args.output_dir)

    try:
        report = pipeline.run_from_file(
            args.input,
            synthetic=synthetic,
            source_label=source_label,
        )
    except DataIngestionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    counts = report["record_counts"]
    print(f"Pipeline: {report['pipeline']} ({report['data_origin']})")
    print(
        "Retrieved: {retrieved} | Valid: {valid} | Invalid: {invalid} | "
        "Output: {output}".format(**counts)
    )
    print(f"Output directory: {pipeline.output_dir}")
    print(
        "Files: detections.json, detections.csv, validation_report.json, "
        "pipeline_report.json"
    )
    return 0 if counts["valid"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Project 04 Coastal — data pipeline.

End-to-end offline pipeline for shoreline-change observations. The
pipeline retrieves shoreline CSV records (and optional supporting tide
CSV records), validates them, normalizes valid records into
timezone-aware observations, attaches nearest-in-time tide context
without any tide correction, computes per-transect endpoint change
indicators, and writes JSON/CSV outputs plus provenance reports.

The output describes shoreline observations and measured endpoint
change over the observed span only. It is not an erosion forecast,
prediction, or risk assessment. ``cross_shore_distance_m`` uses the
sign convention positive = seaward of the transect origin.
"""

import argparse
import bisect
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROJECT_DIR = Path(__file__).resolve().parent
if __package__ in (None, ""):
    # Direct script execution puts projects/04-coastal on sys.path, not
    # necessarily the repository root (or vice versa when imported by
    # file path). Add both so shared.* and the sibling connector resolve.
    for _path in (_REPO_ROOT, _PROJECT_DIR):
        if str(_path) not in sys.path:
            sys.path.insert(0, str(_path))

from connector import ShorelineCSVConnector

from shared.data_ingestion.exceptions import (
    DataConfigError,
    DataIngestionError,
    DataValidationError,
)
from shared.data_ingestion.validation.engine import ValidationEngine
from shared.data_ingestion.validation.result import ValidationIssue

# A Julian year, used only to express an endpoint span as a rate.
DAYS_PER_YEAR = 365.25
# Cloud cover above this percentage is a warning (not an error); values
# outside [0, 100] are errors.
HIGH_CLOUD_COVER_PCT = 50.0
DEFAULT_MAX_TIDE_DELTA_MINUTES = 60.0
# Plausible physical bounds (validation errors outside these ranges):
# cross-shore distances beyond 100 km and tide heights beyond 30 m are
# not credible observations. Bounding them also prevents non-finite
# endpoint rates from unbounded magnitudes (e.g. 1e308) reaching JSON.
MAX_ABS_CROSS_SHORE_DISTANCE_M = 100000.0
MAX_ABS_TIDE_HEIGHT_M = 30.0


class _CodedValueError(ValueError):
    """Value parse failure carrying the validation issue code to report."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _parse_tz_aware(value: Any) -> datetime:
    """Parse an ISO-8601 timestamp that must carry a timezone offset.

    Returns the instant normalized to UTC. Naive timestamps raise
    ``_CodedValueError`` with code ``naive_timestamp``; unparseable
    values raise it with code ``invalid_timestamp``.
    """
    text = str(value).strip()
    candidate = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        parsed = datetime.fromisoformat(candidate)
    except (TypeError, ValueError) as exc:
        raise _CodedValueError(
            "invalid_timestamp",
            f"observed_at {value!r} is not a valid ISO-8601 timestamp",
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _CodedValueError(
            "naive_timestamp",
            f"observed_at {value!r} has no timezone offset; "
            "a tz-aware ISO-8601 timestamp is required",
        )
    return parsed.astimezone(timezone.utc)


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


def _escape_csv_formula_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection in a CSV string cell.

    Per OWASP, a cell whose first significant character is one of
    ``= + - @`` is prefixed with a single quote so spreadsheets treat
    it as text. Leading whitespace and control characters (< 0x20) are
    skipped when looking for that first character, so control-led
    variants such as a tab- or control-prefixed formula are caught too.
    Non-strings and safe strings are returned unchanged. Applied only
    at CSV write time; JSON output keeps the raw value.
    """
    if not isinstance(value, str) or not value:
        return value
    index = 0
    while index < len(value) and (
        value[index].isspace() or ord(value[index]) < 0x20
    ):
        index += 1
    if index < len(value) and value[index] in "=+-@":
        return "'" + value
    if ord(value[0]) < 0x20:
        return "'" + value
    return value


def _to_finite_float(field_value: Any) -> float:
    """Convert a value to a finite float or raise ValueError with a code."""
    try:
        number = float(field_value)
    except (TypeError, ValueError) as exc:
        raise _CodedValueError(
            "not_numeric", f"Value {field_value!r} is not numeric"
        ) from exc
    if not math.isfinite(number):
        raise _CodedValueError(
            "not_finite", f"Value {field_value!r} is not finite"
        )
    return number


def _numeric_range_rule(min_value: float, max_value: float) -> Callable:
    """Build a rule that requires a finite numeric value within a range."""

    def rule(record: dict[str, Any], field_name: str | None, field_value: Any):
        if _is_blank(field_value):
            return []
        try:
            number = _to_finite_float(field_value)
        except _CodedValueError as exc:
            return [_issue(field_name, str(exc), "error", exc.code, field_value)]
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


def _non_negative_rule(
    record: dict[str, Any], field_name: str | None, field_value: Any
):
    """Require a finite numeric value >= 0 when present (optional fields)."""
    if _is_blank(field_value):
        return []
    try:
        number = _to_finite_float(field_value)
    except _CodedValueError as exc:
        return [_issue(field_name, str(exc), "error", exc.code, field_value)]
    if number < 0:
        return [
            _issue(
                field_name,
                f"Value {number} must be greater than or equal to zero",
                "error",
                "negative_value",
                number,
            )
        ]
    return []


def _cloud_cover_rule(
    record: dict[str, Any], field_name: str | None, field_value: Any
):
    """Validate cloud_cover_pct: out of [0, 100] is an error, high is a warning."""
    if _is_blank(field_value):
        return []
    try:
        number = _to_finite_float(field_value)
    except _CodedValueError as exc:
        return [_issue(field_name, str(exc), "error", exc.code, field_value)]
    if number < 0.0 or number > 100.0:
        return [
            _issue(
                field_name,
                f"Value {number} is outside range [0.0, 100.0] for cloud_cover_pct",
                "error",
                "out_of_range",
                number,
            )
        ]
    if number > HIGH_CLOUD_COVER_PCT:
        return [
            _issue(
                field_name,
                f"cloud_cover_pct {number} is high (above {HIGH_CLOUD_COVER_PCT}); "
                "the observation is retained but may be unreliable",
                "warning",
                "high_cloud_cover",
                number,
            )
        ]
    return []


def _observed_at_rule(
    record: dict[str, Any], field_name: str | None, field_value: Any
):
    """Validate that observed_at is a tz-aware ISO-8601 timestamp."""
    if _is_blank(field_value):
        return []
    try:
        _parse_tz_aware(field_value)
    except _CodedValueError as exc:
        return [_issue(field_name, str(exc), "error", exc.code, field_value)]
    return []


def _unverified_value_rule(
    label: str, blank_code: str, unverified_code: str
) -> Callable:
    """Warn (never error) on blank/VERIFY/unknown product identity values.

    The product columns are required in the header, but an unpinned
    identity (blank, ``VERIFY``, or ``unknown``) does not invalidate the
    observation itself, so this is a warning in the FIRMS-brightness
    style rather than a hard error.
    """

    def rule(record: dict[str, Any], field_name: str | None, field_value: Any):
        if _is_blank(field_value):
            return [
                _issue(
                    field_name,
                    f"{label} value is blank; product identity is unverified",
                    "warning",
                    blank_code,
                    field_value,
                )
            ]
        if str(field_value).strip().upper() in {"VERIFY", "UNKNOWN"}:
            return [
                _issue(
                    field_name,
                    f"{label} value {field_value!r} is unverified (VERIFY/unknown)",
                    "warning",
                    unverified_code,
                    field_value,
                )
            ]
        return []

    return rule


def _duplicate_rule_factory() -> Callable:
    """Build a stateful cross-record rule for duplicate observation keys.

    The key is ``(transect_id, observed_at, sensor, scene_id)`` with
    ``observed_at`` normalized to UTC when parseable. The first
    occurrence is kept as-is; each later occurrence is an error. Rows
    missing the transect/timestamp/sensor are left to the required-field
    rule and are not additionally flagged as duplicates.
    """
    seen: set[tuple[str, str, str, str]] = set()

    def rule(record: dict[str, Any], field_name: str | None, field_value: Any):
        transect_id = str(record.get("transect_id") or "").strip()
        sensor = str(record.get("sensor") or "").strip()
        observed_raw = record.get("observed_at")
        if not transect_id or not sensor or _is_blank(observed_raw):
            return []
        try:
            observed_key = _parse_tz_aware(observed_raw).isoformat()
        except _CodedValueError:
            observed_key = str(observed_raw).strip()
        scene_id = str(record.get("scene_id") or "").strip()
        key = (transect_id, observed_key, sensor, scene_id)
        if key in seen:
            return [
                _issue(
                    None,
                    "Duplicate observation for "
                    f"(transect_id, observed_at, sensor, scene_id)={key!r}",
                    "error",
                    "duplicate_record",
                    "|".join(key),
                )
            ]
        seen.add(key)
        return []

    return rule


def _extra_fields_rule(
    record: dict[str, Any], field_name: str | None, field_value: Any
):
    """Warn (never error) when a row has surplus trailing fields.

    The connector preserves fields beyond the header as ``_extra``; such
    rows stay valid (P01-parity leniency) but the surplus is surfaced
    instead of being silently ignored.
    """
    extra = record.get("_extra")
    if extra:
        return [
            _issue(
                "_extra",
                f"Row has surplus trailing field(s) not in header: {extra!r}",
                "warning",
                "extra_fields",
                extra,
            )
        ]
    return []


class CoastalPipeline:
    """Offline shoreline-change pipeline (observations, not forecasts)."""

    PIPELINE_NAME = "04-coastal"
    ANALYSIS_TYPE = "shoreline_change_measurement"
    OBSERVATION_FIELDS = (
        "record_type",
        "transect_id",
        "observed_at",
        "latitude",
        "longitude",
        "sensor",
        "product",
        "product_version",
        "cross_shore_distance_m",
        "scene_id",
        "cloud_cover_pct",
        "confidence",
        "quality_flag",
        "uncertainty_m",
        "station_id",
        "tide_station_id",
        "tide_height_m",
        "tide_datum",
        "tide_delta_minutes",
        "tide_context_status",
        "data_origin",
        "synthetic",
        "source_label",
        "is_forecast",
    )

    def __init__(
        self,
        output_dir: Path | str | None = None,
        *,
        max_tide_delta_minutes: float = DEFAULT_MAX_TIDE_DELTA_MINUTES,
    ):
        self.output_dir = (
            Path(output_dir)
            if output_dir is not None
            else _REPO_ROOT / "data" / "outputs" / "04-coastal"
        )
        self.max_tide_delta_minutes = max_tide_delta_minutes

    def run_from_text(
        self,
        csv_text: str,
        *,
        synthetic: bool | None = None,
        source_label: str,
        tide_text: str | None = None,
        tide_source_label: str | None = None,
    ) -> dict[str, Any]:
        """Run the pipeline on in-memory shoreline (and optional tide) text."""
        connector = ShorelineCSVConnector()
        retrieval = connector.parse_csv(csv_text, synthetic=synthetic)
        tide_retrieval = None
        tide_label = None
        if tide_text is not None:
            tide_retrieval = connector.parse_tide_csv(
                tide_text, synthetic=synthetic
            )
            tide_label = tide_source_label if tide_source_label is not None else source_label
        return self._run(
            retrieval,
            source_label=source_label,
            tide_retrieval=tide_retrieval,
            tide_source_label=tide_label,
            requested_synthetic=synthetic,
        )

    def run_from_file(
        self,
        path: Path | str,
        *,
        synthetic: bool | None = None,
        source_label: str | None = None,
        tide_path: Path | str | None = None,
        tide_source_label: str | None = None,
    ) -> dict[str, Any]:
        """Run the pipeline on shoreline/tide CSV files without network access."""
        connector = ShorelineCSVConnector()
        retrieval = connector.fetch_from_file(path, synthetic=synthetic)
        label = source_label if source_label is not None else Path(path).name
        tide_retrieval = None
        tide_label = None
        if tide_path is not None:
            tide_retrieval = connector.fetch_tide_from_file(
                tide_path, synthetic=synthetic
            )
            tide_label = (
                tide_source_label
                if tide_source_label is not None
                else Path(tide_path).name
            )
        return self._run(
            retrieval,
            source_label=label,
            tide_retrieval=tide_retrieval,
            tide_source_label=tide_label,
            requested_synthetic=synthetic,
        )

    def _run(
        self,
        retrieval: dict[str, Any],
        *,
        source_label: str,
        tide_retrieval: dict[str, Any] | None = None,
        tide_source_label: str | None = None,
        requested_synthetic: bool | None = None,
    ) -> dict[str, Any]:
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
        # Provenance convention: ``origin_requested`` is "REAL"/"SYNTHETIC"
        # as explicitly requested (None when no origin was requested, in
        # which case a banner may still have resolved it), and
        # ``origin_override`` is always present -- "banner" only when an
        # explicit --real/synthetic=False request was overridden by a
        # SYNTHETIC banner, otherwise None (JSON null). The banner pin is
        # fail-safe: --real never overrides it, but the override is never
        # silent.
        origin_requested = (
            None
            if requested_synthetic is None
            else ("SYNTHETIC" if requested_synthetic else "REAL")
        )
        origin_override: str | None = None
        if requested_synthetic is False and synthetic:
            origin_override = "banner"
            print(
                "WARNING: banner forced SYNTHETIC origin; --real ignored",
                file=sys.stderr,
            )
        if tide_retrieval is not None and tide_retrieval.get("synthetic") is None:
            raise DataValidationError(
                "Tide data origin not declared: the tide input has no "
                "SYNTHETIC banner and no explicit synthetic/real origin "
                "was provided.",
                details={"tide_source_label": tide_source_label},
            )
        tide_synthetic: bool | None = None
        tide_data_origin: str | None = None
        if tide_retrieval is not None:
            tide_synthetic = bool(tide_retrieval.get("synthetic"))
            tide_data_origin = "SYNTHETIC" if tide_synthetic else "REAL"
            if tide_synthetic != synthetic:
                # Fail closed: never label observations REAL (or
                # SYNTHETIC) while attaching tide context of the
                # opposite origin. Raised before any output is written.
                raise DataValidationError(
                    "Tide/shoreline origin mismatch: shoreline "
                    f"data_origin is {data_origin} (synthetic={synthetic}) "
                    f"but tide data_origin is {tide_data_origin} "
                    f"(synthetic={tide_synthetic}); tide and shoreline "
                    "inputs must share the same declared origin",
                    details={
                        "source_label": source_label,
                        "tide_source_label": tide_source_label,
                        "shoreline_data_origin": data_origin,
                        "tide_data_origin": tide_data_origin,
                    },
                )
        max_delta = self._validated_max_tide_delta()

        stages: list[dict[str, Any]] = [
            {
                "name": "retrieval",
                "status": "success",
                "record_count": len(records),
                "format": retrieval["format"],
            }
        ]

        validator = self._build_validator()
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

        observations: list[dict[str, Any]] = []
        for index, result in enumerate(dataset.results):
            if result.is_valid:
                observations.append(
                    self._normalize_observation(
                        records[index],
                        index,
                        synthetic=synthetic,
                        source_label=source_label,
                        data_origin=data_origin,
                    )
                )

        stages.append(
            {
                "name": "processing",
                "status": "success",
                "observations": len(observations),
            }
        )

        tide_valid, tide_invalid, tide_invalid_details = (
            self._validate_tide_records(
                tide_retrieval["records"] if tide_retrieval is not None else []
            )
        )
        matched, missing = self._apply_tide_context(
            observations, tide_valid, max_delta
        )
        stages.append(
            {
                "name": "tide_context",
                "status": "success",
                "tide_records": len(tide_valid),
                "tide_records_invalid": tide_invalid,
                "tide_records_invalid_details": tide_invalid_details,
                "matched": matched,
                "missing": missing,
                "warnings": missing,
                "max_tide_delta_minutes": max_delta,
            }
        )

        indicators, excluded_transects = self._build_change_indicators(
            observations,
            synthetic=synthetic,
            source_label=source_label,
            data_origin=data_origin,
        )
        stages.append(
            {
                "name": "change_analysis",
                "status": "success",
                "change_indicators": len(indicators),
                "excluded_transects": excluded_transects,
            }
        )

        self.output_dir.mkdir(parents=True, exist_ok=True)
        observations_json = self.output_dir / "observations.json"
        observations_csv = self.output_dir / "observations.csv"
        validation_json = self.output_dir / "validation_report.json"
        change_json = self.output_dir / "shoreline_change.json"
        pipeline_json = self.output_dir / "pipeline_report.json"

        self._write_json(
            observations_json,
            {
                "pipeline": self.PIPELINE_NAME,
                "run_timestamp": run_timestamp,
                "data_origin": data_origin,
                "source_label": source_label,
                "analysis_type": self.ANALYSIS_TYPE,
                "is_forecast": False,
                "count": len(observations),
                "observations": observations,
            },
        )
        self._write_observations_csv(observations_csv, observations)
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
                "tide_records_invalid_details": tide_invalid_details,
            },
        )
        self._write_json(
            change_json,
            {
                "pipeline": self.PIPELINE_NAME,
                "run_timestamp": run_timestamp,
                "data_origin": data_origin,
                "source_label": source_label,
                "analysis_type": self.ANALYSIS_TYPE,
                "is_forecast": False,
                "count": len(indicators),
                "indicators": indicators,
                "change_indicators": indicators,
            },
        )

        stages.append(
            {
                "name": "output",
                "status": "success",
                "files": [
                    observations_json.name,
                    observations_csv.name,
                    validation_json.name,
                    change_json.name,
                    pipeline_json.name,
                ],
            }
        )

        limitations = [
            "This pipeline reports shoreline observations and endpoint "
            "change measured over the observed span only; it is not an "
            "erosion forecast, prediction, or risk assessment.",
            "Rates are endpoint displacement divided by the observed "
            "time span (Julian year = 365.25 days), not a regression and "
            "not adjusted for measurement uncertainty.",
            "Tide context is the nearest tide record within the "
            "configured delta; no tide correction is applied and "
            "tide_height_m is never converted between datums "
            "(tide_datum is preserved verbatim).",
            "Tide context is joined by nearest time only and is not "
            "matched by station_id; multi-station tide files may attach "
            "a different station's record.",
            "Transects with fewer than two valid epochs are retained as "
            "observations but excluded from change indicators.",
            "Beach nourishment, inlet migration, storms, and other "
            "confounders are not modeled; endpoint change must not be "
            "attributed to a single cause from this output alone.",
            "Confidence and quality_flag values are preserved verbatim "
            "from the input; no numeric confidence is invented.",
        ]
        if synthetic:
            limitations.insert(
                0,
                "All shoreline records in this run are synthetic fixture "
                "data, not real satellite observations.",
            )

        stages.append(
            {
                "name": "report",
                "status": "success",
                "file": pipeline_json.name,
            }
        )

        tide_datums = sorted(
            {record["tide_datum"] for record in tide_valid if record.get("tide_datum")}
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
                "output": len(observations),
                "change_indicators": len(indicators),
            },
            "stages": stages,
            "validation_summary": {
                "errors": error_count,
                "warnings": warning_count,
            },
            "provenance": {
                "connector": "ShorelineCSVConnector",
                "source": source_label,
                "source_label": source_label,
                "synthetic": synthetic,
                "origin_requested": origin_requested,
                "origin_override": origin_override,
                "retrieval_timestamp": retrieval["retrieval_timestamp"],
                "format": retrieval["format"],
                "shoreline_header": header,
                "tide_source_label": tide_source_label,
                "tide_data_origin": tide_data_origin,
                "tide_record_count": len(tide_valid),
                "tide_datums": tide_datums,
                "max_tide_delta_minutes": max_delta,
            },
            "analysis_type": self.ANALYSIS_TYPE,
            "is_forecast": False,
            "disclaimer": (
                "This report contains shoreline observations and measured "
                "endpoint change only. Indicators are observations over "
                "the observed span, not erosion forecasts, predictions, "
                "or risk assessments. Synthetic fixture data must not be "
                "used for scientific or operational decisions."
            ),
            "limitations": limitations,
            "outputs": {
                "observations_json": observations_json.name,
                "observations_csv": observations_csv.name,
                "validation_report_json": validation_json.name,
                "shoreline_change_json": change_json.name,
                "pipeline_report_json": pipeline_json.name,
            },
        }
        self._write_json(pipeline_json, report)
        return report

    def _validated_max_tide_delta(self) -> float:
        try:
            value = float(self.max_tide_delta_minutes)
        except (TypeError, ValueError) as exc:
            raise DataConfigError(
                f"max_tide_delta_minutes must be numeric: "
                f"{self.max_tide_delta_minutes!r}",
                details={"max_tide_delta_minutes": self.max_tide_delta_minutes},
            ) from exc
        if not math.isfinite(value) or value < 0:
            raise DataConfigError(
                "max_tide_delta_minutes must be finite and >= 0: "
                f"{self.max_tide_delta_minutes!r}",
                details={"max_tide_delta_minutes": self.max_tide_delta_minutes},
            )
        return value

    def _build_validator(self) -> ValidationEngine:
        engine = ValidationEngine(name="coastal-shoreline")

        # product/product_version columns are header-required (enforced
        # by the connector); blank/VERIFY/unknown values are warnings
        # via _unverified_value_rule, so they are not hard-required here.
        hard_required = (
            "transect_id",
            "observed_at",
            "latitude",
            "longitude",
            "sensor",
            "cross_shore_distance_m",
        )

        def required_fields(
            record: dict[str, Any],
            field_name: str | None,
            field_value: Any,
        ):
            issues = []
            for name in hard_required:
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
        engine.add_global_rule("duplicate_record", _duplicate_rule_factory())
        engine.add_global_rule("extra_fields", _extra_fields_rule)
        engine.add_field_rule(
            "latitude", "latitude_range", _numeric_range_rule(-90.0, 90.0)
        )
        engine.add_field_rule(
            "longitude", "longitude_range", _numeric_range_rule(-180.0, 180.0)
        )
        engine.add_field_rule(
            "cross_shore_distance_m",
            "cross_shore_range",
            _numeric_range_rule(
                -MAX_ABS_CROSS_SHORE_DISTANCE_M, MAX_ABS_CROSS_SHORE_DISTANCE_M
            ),
        )
        engine.add_field_rule(
            "observed_at", "observed_at_tz_aware", _observed_at_rule
        )
        engine.add_field_rule(
            "product",
            "product_unverified",
            _unverified_value_rule("product", "missing_product", "unverified_product"),
        )
        engine.add_field_rule(
            "product_version",
            "product_version_unverified",
            _unverified_value_rule(
                "product_version",
                "missing_product_version",
                "unverified_product_version",
            ),
        )
        engine.add_field_rule(
            "cloud_cover_pct", "cloud_cover_range", _cloud_cover_rule
        )
        engine.add_field_rule(
            "uncertainty_m", "uncertainty_non_negative", _non_negative_rule
        )
        return engine

    def _normalize_observation(
        self,
        record: dict[str, Any],
        index: int,
        *,
        synthetic: bool,
        source_label: str,
        data_origin: str,
    ) -> dict[str, Any]:
        try:
            latitude = float(record["latitude"])
            longitude = float(record["longitude"])
            cross_shore = float(record["cross_shore_distance_m"])
            observed_at = _parse_tz_aware(record["observed_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise DataValidationError(
                f"Validated record {index} could not be normalized: {exc}",
                details={"record_index": index, "record": record},
            ) from exc

        return {
            "record_type": "OBSERVATION",
            "transect_id": record.get("transect_id"),
            "observed_at": observed_at.isoformat(),
            "latitude": latitude,
            "longitude": longitude,
            "sensor": record.get("sensor"),
            "product": record.get("product"),
            "product_version": record.get("product_version"),
            "cross_shore_distance_m": cross_shore,
            "scene_id": record.get("scene_id"),
            "cloud_cover_pct": self._optional_float(
                record, "cloud_cover_pct", index
            ),
            "confidence": record.get("confidence"),
            "quality_flag": record.get("quality_flag"),
            "uncertainty_m": self._optional_float(record, "uncertainty_m", index),
            "station_id": record.get("station_id"),
            "tide_station_id": None,
            "tide_height_m": None,
            "tide_datum": None,
            "tide_delta_minutes": None,
            "tide_context_status": "MISSING",
            "data_origin": data_origin,
            "synthetic": synthetic,
            "source_label": source_label,
            "is_forecast": False,
        }

    @staticmethod
    def _optional_float(
        record: dict[str, Any], field_name: str, index: int
    ) -> float | None:
        value = record.get(field_name)
        if _is_blank(value):
            return None
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise DataValidationError(
                f"Validated record {index} has a non-numeric {field_name}: {exc}",
                details={"record_index": index, "record": record},
            ) from exc

    @staticmethod
    def _validate_tide_records(
        records: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
        """Normalize valid tide rows; invalid rows are excluded and counted.

        Tide validity mirrors the shoreline rules that matter for a
        join: station and datum present, tz-aware timestamp, finite
        height. ``tide_datum`` is preserved verbatim, never converted.
        Invalid rows are returned (as record summary + reason) in the
        third element so the reason reaches an output file instead of
        being discarded.
        """
        valid: list[dict[str, Any]] = []
        invalid = 0
        invalid_details: list[dict[str, Any]] = []
        for index, record in enumerate(records):
            try:
                station_id = record.get("station_id")
                tide_datum = record.get("tide_datum")
                if _is_blank(station_id) or _is_blank(tide_datum):
                    raise ValueError("station_id and tide_datum are required")
                observed_at = _parse_tz_aware(record.get("observed_at"))
                tide_height = _to_finite_float(record.get("tide_height_m"))
                if abs(tide_height) > MAX_ABS_TIDE_HEIGHT_M:
                    raise ValueError(
                        f"tide_height_m {tide_height} is outside range "
                        f"[{-MAX_ABS_TIDE_HEIGHT_M}, {MAX_ABS_TIDE_HEIGHT_M}]"
                    )
            except (TypeError, ValueError) as exc:
                invalid += 1
                invalid_details.append(
                    {
                        "record_index": index,
                        "record": dict(record),
                        "reason": str(exc),
                    }
                )
                continue
            valid.append(
                {
                    "station_id": station_id,
                    "observed_at_dt": observed_at,
                    "tide_height_m": tide_height,
                    "tide_datum": tide_datum,
                    "product_version": record.get("product_version"),
                }
            )
        valid.sort(key=lambda item: item["observed_at_dt"])
        return valid, invalid, invalid_details

    @staticmethod
    def _apply_tide_context(
        observations: list[dict[str, Any]],
        tide_valid: list[dict[str, Any]],
        max_delta_minutes: float,
    ) -> tuple[int, int]:
        """Attach the nearest tide record within the delta to each observation.

        ``tide_delta_minutes`` is signed: tide time minus observation
        time. On a miss the tide fields stay null, the status is
        ``MISSING``, and the observation is retained.
        """
        matched = 0
        missing = 0
        if not tide_valid:
            return 0, len(observations)
        tide_times = [record["observed_at_dt"] for record in tide_valid]
        for observation in observations:
            observed_at = datetime.fromisoformat(observation["observed_at"])
            index = bisect.bisect_left(tide_times, observed_at)
            candidates = [
                tide_valid[i] for i in (index - 1, index) if 0 <= i < len(tide_valid)
            ]
            if not candidates:
                missing += 1
                continue
            # Nearest by absolute delta; ties go to the earlier tide record.
            nearest = min(
                candidates,
                key=lambda r: (
                    abs((r["observed_at_dt"] - observed_at).total_seconds()),
                    r["observed_at_dt"],
                ),
            )
            delta_minutes = (
                nearest["observed_at_dt"] - observed_at
            ).total_seconds() / 60.0
            if abs(delta_minutes) > max_delta_minutes:
                missing += 1
                continue
            observation["tide_station_id"] = nearest["station_id"]
            observation["tide_height_m"] = nearest["tide_height_m"]
            observation["tide_datum"] = nearest["tide_datum"]
            observation["tide_delta_minutes"] = delta_minutes
            observation["tide_context_status"] = "MATCHED"
            matched += 1
        return matched, missing

    @staticmethod
    def _build_change_indicators(
        observations: list[dict[str, Any]],
        *,
        synthetic: bool,
        source_label: str,
        data_origin: str,
    ) -> tuple[list[dict[str, Any]], int]:
        """Endpoint change per transect with at least two valid epochs."""
        grouped: dict[str, list[dict[str, Any]]] = {}
        for observation in observations:
            grouped.setdefault(str(observation.get("transect_id")), []).append(
                observation
            )

        indicators: list[dict[str, Any]] = []
        excluded = 0
        for transect_id in sorted(grouped):
            rows = grouped[transect_id]
            if len(rows) < 2:
                excluded += 1
                continue
            ordered = sorted(
                rows, key=lambda r: datetime.fromisoformat(r["observed_at"])
            )
            first, last = ordered[0], ordered[-1]
            first_at = datetime.fromisoformat(first["observed_at"])
            last_at = datetime.fromisoformat(last["observed_at"])
            displacement = (
                float(last["cross_shore_distance_m"])
                - float(first["cross_shore_distance_m"])
            )
            span_seconds = (last_at - first_at).total_seconds()
            if span_seconds > 0:
                rate = displacement / (span_seconds / (DAYS_PER_YEAR * 86400.0))
            else:
                rate = None
            indicators.append(
                {
                    "record_type": "INDICATOR",
                    "transect_id": transect_id,
                    "n_observations": len(ordered),
                    "first_observed_at": first["observed_at"],
                    "last_observed_at": last["observed_at"],
                    "first_cross_shore_distance_m": float(
                        first["cross_shore_distance_m"]
                    ),
                    "last_cross_shore_distance_m": float(
                        last["cross_shore_distance_m"]
                    ),
                    "displacement_m": displacement,
                    "rate_m_per_year": rate,
                    "sensor_mix": sorted(
                        {
                            str(row.get("sensor"))
                            for row in ordered
                            if not _is_blank(row.get("sensor"))
                        }
                    ),
                    "tide_status_counts": {
                        "matched": sum(
                            1
                            for row in ordered
                            if row.get("tide_context_status") == "MATCHED"
                        ),
                        "missing": sum(
                            1
                            for row in ordered
                            if row.get("tide_context_status") == "MISSING"
                        ),
                    },
                    "data_origin": data_origin,
                    "synthetic": synthetic,
                    "source_label": source_label,
                    "is_forecast": False,
                }
            )
        return indicators, excluded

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
        # allow_nan=False: fail closed instead of emitting non-strict
        # JSON Infinity/NaN if an unbounded magnitude ever slips past
        # validation bounds.
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)
            + "\n",
            encoding="utf-8",
        )

    def _write_observations_csv(
        self,
        path: Path,
        observations: list[dict[str, Any]],
    ) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=self.OBSERVATION_FIELDS,
                extrasaction="ignore",
            )
            writer.writeheader()
            # CSV-only formula-injection escaping (OWASP): string cells
            # starting with = + - @ are quote-prefixed at write time.
            # JSON output keeps the raw values.
            writer.writerows(
                {
                    key: _escape_csv_formula_cell(value)
                    for key, value in observation.items()
                }
                for observation in observations
            )


def main(argv: list[str] | None = None) -> int:
    """Run the offline pipeline from the command line."""
    parser = argparse.ArgumentParser(
        description="Run the Project 04 Coastal offline shoreline pipeline.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to a shoreline-format CSV file.",
    )
    parser.add_argument(
        "--tide-input",
        type=Path,
        default=None,
        help="Optional path to a tide-format CSV file for tide context.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: data/outputs/04-coastal).",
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
    parser.add_argument(
        "--tide-source-label",
        default=None,
        help="Human-readable label for the tide input, recorded in provenance.",
    )
    parser.add_argument(
        "--max-tide-delta-minutes",
        type=float,
        default=DEFAULT_MAX_TIDE_DELTA_MINUTES,
        help="Maximum |tide time - observation time| for a tide match (default: 60).",
    )
    args = parser.parse_args(argv)

    if args.synthetic and args.real:
        print("ERROR: --synthetic and --real are mutually exclusive", file=sys.stderr)
        return 2
    synthetic = True if args.synthetic else (False if args.real else None)

    source_label = args.source_label or args.input.name
    pipeline = CoastalPipeline(
        output_dir=args.output_dir,
        max_tide_delta_minutes=args.max_tide_delta_minutes,
    )

    try:
        report = pipeline.run_from_file(
            args.input,
            synthetic=synthetic,
            source_label=source_label,
            tide_path=args.tide_input,
            tide_source_label=args.tide_source_label,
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
        "Output: {output} | Change indicators: {change_indicators}".format(**counts)
    )
    print(f"Output directory: {pipeline.output_dir}")
    print(
        "Files: observations.json, observations.csv, validation_report.json, "
        "shoreline_change.json, pipeline_report.json"
    )
    return 0 if counts["valid"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Validation result structures for the validation engine.

Defines validation results at the field, record, and dataset levels,
with support for severity classification (warning vs error).
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ValidationIssue:
    """A single validation issue found during validation."""

    field: str | None
    message: str
    severity: str  # "warning" or "error"
    code: str | None = None
    value: Any = None

    def is_error(self) -> bool:
        """Return True if this issue is an error (not a warning)."""
        return self.severity == "error"


@dataclass
class ValidationResult:
    """Result of validating a single data record."""

    is_valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    record_id: str | None = None
    record_index: int | None = None

    @property
    def errors(self) -> list[ValidationIssue]:
        """Return only error-level issues."""
        return [issue for issue in self.issues if issue.is_error()]

    @property
    def warnings(self) -> list[ValidationIssue]:
        """Return only warning-level issues."""
        return [issue for issue in self.issues if not issue.is_error()]

    def add_issue(
        self,
        message: str,
        field: str | None = None,
        severity: str = "error",
        code: str | None = None,
        value: Any = None,
    ) -> None:
        """Add an issue to this result."""
        self.issues.append(
            ValidationIssue(
                field=field,
                message=message,
                severity=severity,
                code=code,
                value=value,
            )
        )
        if severity == "error":
            self.is_valid = False


@dataclass
class DatasetValidationResult:
    """Result of validating an entire dataset."""

    is_valid: bool
    total_records: int = 0
    valid_records: int = 0
    invalid_records: int = 0
    results: list[ValidationResult] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)

    @property
    def error_count(self) -> int:
        """Return the total number of error issues across all results."""
        return sum(len(r.issues) for r in self.results if r.is_valid is False)

    @property
    def warning_count(self) -> int:
        """Return the total number of warning issues across all results."""
        return sum(len(r.warnings) for r in self.results)

    def add_result(self, result: ValidationResult) -> None:
        """Add a validation result to this dataset result."""
        self.results.append(result)
        self.total_records += 1
        if result.is_valid:
            self.valid_records += 1
        else:
            self.invalid_records += 1
        self.is_valid = self.is_valid and result.is_valid
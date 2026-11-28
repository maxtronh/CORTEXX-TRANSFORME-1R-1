"""Validation engine for validating ingested scientific data.

Provides a rule-based validation system that can be configured per dataset
and supports custom validation rules.
"""

from typing import Any, Callable
from datetime import datetime
from .result import ValidationResult, ValidationIssue


class ValidationEngine:
    """Validation engine for validating ingested scientific data.

    Uses a rule-based approach where each rule is a callable that takes a
    record and returns a list of ValidationIssue objects. Rules can be
    registered per field or applied globally to all records.
    """

    def __init__(self, name: str = "default"):
        self.name = name
        self._global_rules: list[tuple[str, Callable]] = []
        self._field_rules: dict[str, list[tuple[str, Callable]]] = {}

    def add_global_rule(self, name: str, rule: Callable) -> None:
        """Add a global validation rule applied to all records.

        Args:
            name: Name of the rule for identification.
            rule: Callable taking (record, field_name, field_value) and
                  returning list[ValidationIssue].
        """
        self._global_rules.append((name, rule))

    def add_field_rule(
        self, field_name: str, rule_name: str, rule: Callable
    ) -> None:
        """Add a field-specific validation rule.

        Args:
            field_name: Name of the field to validate.
            rule_name: Name of the rule for identification.
            rule: Callable taking (record, field_name, field_value) and
                  returning list[ValidationIssue].
        """
        if field_name not in self._field_rules:
            self._field_rules[field_name] = []
        self._field_rules[field_name].append((rule_name, rule))

    def validate(self, record: dict[str, Any]) -> ValidationResult:
        """Validate a single record against all registered rules.

        Args:
            record: Dictionary representing a single data record.

        Returns:
            ValidationResult with any issues found.
        """
        result = ValidationResult(
            is_valid=True,
            record_id=record.get("des") or record.get("id"),
            record_index=None,
        )

        # Apply global rules
        for rule_name, rule_func in self._global_rules:
            try:
                issues = rule_func(record, None, None)
                for issue in issues:
                    result.add_issue(
                        message=issue.message,
                        field=issue.field,
                        severity=issue.severity,
                        code=issue.code,
                        value=issue.value,
                    )
            except Exception as e:
                result.add_issue(
                    message=f"Rule '{rule_name}' failed: {e}",
                    field=None,
                    severity="error",
                    code="rule_error",
                )

        # Apply field-specific rules
        for field_name, field_value in record.items():
            if field_name in self._field_rules:
                for rule_name, rule_func in self._field_rules[field_name]:
                    try:
                        issues = rule_func(record, field_name, field_value)
                        for issue in issues:
                            result.add_issue(
                                message=issue.message,
                                field=field_name,
                                severity=issue.severity,
                                code=issue.code,
                                value=issue.value,
                            )
                    except Exception as e:
                        result.add_issue(
                            message=f"Rule '{rule_name}' on field '{field_name}' failed: {e}",
                            field=field_name,
                            severity="error",
                            code="rule_error",
                        )

        return result

    def validate_batch(self, records: list[dict[str, Any]]) -> ValidationResult:
        """Validate multiple records.

        Args:
            records: List of record dictionaries.

        Returns:
            DatasetValidationResult with all results aggregated.
        """
        from .result import DatasetValidationResult

        result = DatasetValidationResult(is_valid=True)

        for idx, record in enumerate(records):
            record_result = self.validate(record)
            record_result.record_index = idx
            result.add_result(record_result)

        return result


def not_none(value: Any) -> bool:
    """Check if a value is not None."""
    return value is not None


def is_positive(value: Any) -> bool:
    """Check if a value is a positive number."""
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def is_non_negative(value: Any) -> bool:
    """Check if a value is non-negative."""
    try:
        return float(value) >= 0
    except (TypeError, ValueError):
        return False


def is_valid_date(value: Any) -> bool:
    """Check if a value is a valid date string."""
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except (ValueError, TypeError):
        return False


def is_within_range(min_val: float, max_val: float):
    """Return a rule function that checks if a value is within range."""

    def rule(record: dict[str, Any], field_name: str, field_value: Any):
        issues = []
        try:
            val = float(field_value)
            if val < min_val or val > max_val:
                issues.append(
                    ValidationIssue(
                        field=field_name,
                        message=f"Value {val} is outside range [{min_val}, {max_val}]",
                        severity="error",
                        code="out_of_range",
                        value=val,
                    )
                )
        except (TypeError, ValueError):
            issues.append(
                ValidationIssue(
                    field=field_name,
                    message=f"Cannot convert {field_value} to float for range check",
                    severity="warning",
                    code="conversion_error",
                    value=field_value,
                )
            )
        return issues

    return rule
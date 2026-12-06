"""Offline deterministic scientific validation benchmark for M2.4.6.

Evaluates the production ``EvidenceSupportVerifier`` and ``ScientificValidator``
across fixed, deterministic, zero-network synthetic benchmark cases spanning
eight scientific integrity categories without modifying verifier thresholds or
duplicating verification logic.

Security & scientific integrity posture:
- Zero network calls, zero wall-clock timestamps, zero random/unsalted state.
- Reports are sanitized by construction: restricted ``evidence_text``, raw
  credentials, and sensitive metadata are never serialized in ``to_dict()`` or
  ``to_markdown()``.
- Expected outcomes reflect principled scientific-validation standards
  independently of heuristic verifier quirks; any actual-vs-expected gaps are
  surfaced explicitly in ``discrepancies`` and ``known_limitations``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from enum import Enum
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic import (
    ValidationError as PydanticValidationError,
)

from ..core.contracts import PrivacyLevel
from ..core.errors import ValidationError
from ..models.result import DraftClaim, EvidenceDescriptor
from .claims import ClaimKind, ClaimStatus, ValidationResult
from .validator import PROVENANCE_GAP_LIMITATION, ScientificValidator
from .verifier import EvidenceSupportVerifier

BENCHMARK_VERSION = "1.0.0"
TIMESTAMP_POLICY = "omitted"

_FAIL_CLOSED_PROBES = frozenset(
    {"none", "missing_source_identity", "invalid_privacy", "conflicting_metadata"}
)
_SUPPORT_STATUSES = frozenset(
    {ClaimStatus.SUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED}
)
_NON_SUPPORT_STATUSES = frozenset(
    {ClaimStatus.UNSUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE}
)
_CREDENTIAL_PATTERN = re.compile(
    r"(?i)\b(?:api[_-]?key|password|passwd|secret|token|bearer)\s*[:=]\s*\S+"
)
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]+")
_SENSITIVE_KEY_TOKENS = frozenset(
    {"evidence_text", "password", "passwd", "secret", "api_key", "token", "credential"}
)


def _require_non_blank(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} must be a non-blank str")
    return value


def _require_bool(value: Any, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(
            f"{field_name} must be a bool, got {type(value).__name__}"
        )
    return value


def _validate_sequence(value: Any, *, field_name: str) -> tuple[Any, ...]:
    if isinstance(value, (str, bytes, Mapping)) or not isinstance(value, Iterable):
        raise ValidationError(
            f"{field_name} must be a sequence, got {type(value).__name__}"
        )
    return tuple(value)


def _validate_unique_non_blank_tuple(
    value: Any, *, field_name: str
) -> tuple[str, ...]:
    items_raw = _validate_sequence(value, field_name=field_name)
    items: list[str] = []
    seen: set[str] = set()
    for item in items_raw:
        checked = _require_non_blank(item, field_name=f"{field_name} entry")
        if checked in seen:
            raise ValidationError(
                f"{field_name} contains duplicate entry: {checked!r}"
            )
        seen.add(checked)
        items.append(checked)
    return tuple(items)


def _sanitize_text(
    text: str, *, forbidden_snippets: Sequence[str] = ()
) -> str:
    cleaned = text
    for snippet in forbidden_snippets:
        if snippet and len(snippet) >= 4 and snippet in cleaned:
            cleaned = cleaned.replace(snippet, "[REDACTED]")
    cleaned = _CREDENTIAL_PATTERN.sub("[REDACTED_CREDENTIAL]", cleaned)
    cleaned = _BEARER_PATTERN.sub("Bearer [REDACTED]", cleaned)
    return cleaned


def _sanitize_json_payload(
    value: Any, *, forbidden_snippets: Sequence[str] = ()
) -> Any:
    if isinstance(value, str):
        return _sanitize_text(value, forbidden_snippets=forbidden_snippets)
    if isinstance(value, list):
        return [
            _sanitize_json_payload(item, forbidden_snippets=forbidden_snippets)
            for item in value
        ]
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, val in value.items():
            key_str = str(key)
            key_low = key_str.lower()
            if any(tok in key_low for tok in _SENSITIVE_KEY_TOKENS):
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = _sanitize_json_payload(
                    val, forbidden_snippets=forbidden_snippets
                )
        return sanitized
    return value


class BenchmarkCategory(str, Enum):
    """Eight canonical evaluation categories for scientific claim validation."""

    DIRECT_SUPPORT = "direct_support"
    UNSUPPORTED_CLAIMS = "unsupported_claims"
    CONTRADICTIONS = "contradictions"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    QUANTITY_VALIDATION = "quantity_validation"
    CLAIM_KIND_INTEGRITY = "claim_kind_integrity"
    PROVENANCE_AND_PRIVACY = "provenance_and_privacy"
    ADVERSARIAL_LEXICAL = "adversarial_lexical"


class BenchmarkCase(BaseModel):
    """Immutable synthetic benchmark case with principled ground-truth expectations."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    category: BenchmarkCategory
    description: str
    drafts: tuple[DraftClaim, ...]
    evidence: tuple[EvidenceDescriptor, ...]
    expected_statuses: tuple[ClaimStatus, ...]
    expected_kinds: tuple[ClaimKind, ...]
    expected_abstained: bool
    expected_evidence_ids: tuple[str, ...] = ()
    expected_is_forecast: bool = False
    is_forecast: bool = False
    expected_privacy_levels: tuple[PrivacyLevel, ...] = ()
    expect_provenance_enforced: bool = True
    fail_closed_probe: Literal[
        "none",
        "missing_source_identity",
        "invalid_privacy",
        "conflicting_metadata",
    ] = "none"
    explanation: str

    @field_validator("case_id", "description", "explanation", mode="before")
    @classmethod
    def _validate_non_blank_strings(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank(value, field_name=info.field_name or "field")

    @field_validator("category", mode="before")
    @classmethod
    def _validate_category(cls, value: Any) -> BenchmarkCategory:
        if isinstance(value, BenchmarkCategory):
            return value
        if isinstance(value, str):
            try:
                return BenchmarkCategory(value)
            except ValueError as exc:
                raise ValidationError(
                    f"Invalid BenchmarkCategory: {value!r}"
                ) from exc
        raise ValidationError(
            f"category must be BenchmarkCategory or valid str, got {type(value).__name__}"
        )

    @field_validator("drafts", mode="before")
    @classmethod
    def _validate_drafts(cls, value: Any) -> tuple[DraftClaim, ...]:
        items = _validate_sequence(value, field_name="drafts")
        for item in items:
            if not isinstance(item, DraftClaim):
                raise ValidationError(
                    f"drafts entries must be DraftClaim, got {type(item).__name__}"
                )
        return items

    @field_validator("evidence", mode="before")
    @classmethod
    def _validate_evidence(cls, value: Any) -> tuple[EvidenceDescriptor, ...]:
        items = _validate_sequence(value, field_name="evidence")
        for item in items:
            if not isinstance(item, EvidenceDescriptor):
                raise ValidationError(
                    f"evidence entries must be EvidenceDescriptor, got {type(item).__name__}"
                )
        return items

    @field_validator("expected_statuses", mode="before")
    @classmethod
    def _validate_expected_statuses(cls, value: Any) -> tuple[ClaimStatus, ...]:
        items = _validate_sequence(value, field_name="expected_statuses")
        parsed: list[ClaimStatus] = []
        for item in items:
            if isinstance(item, ClaimStatus):
                parsed.append(item)
            elif isinstance(item, str):
                try:
                    parsed.append(ClaimStatus(item))
                except ValueError as exc:
                    raise ValidationError(
                        f"Invalid expected ClaimStatus: {item!r}"
                    ) from exc
            else:
                raise ValidationError(
                    f"expected_statuses entries must be ClaimStatus, got {type(item).__name__}"
                )
        return tuple(parsed)

    @field_validator("expected_kinds", mode="before")
    @classmethod
    def _validate_expected_kinds(cls, value: Any) -> tuple[ClaimKind, ...]:
        items = _validate_sequence(value, field_name="expected_kinds")
        parsed: list[ClaimKind] = []
        for item in items:
            if isinstance(item, ClaimKind):
                parsed.append(item)
            elif isinstance(item, str):
                try:
                    parsed.append(ClaimKind(item))
                except ValueError as exc:
                    raise ValidationError(
                        f"Invalid expected ClaimKind: {item!r}"
                    ) from exc
            else:
                raise ValidationError(
                    f"expected_kinds entries must be ClaimKind, got {type(item).__name__}"
                )
        return tuple(parsed)

    @field_validator("expected_evidence_ids", mode="before")
    @classmethod
    def _validate_expected_evidence_ids(cls, value: Any) -> tuple[str, ...]:
        return _validate_unique_non_blank_tuple(
            value, field_name="expected_evidence_ids"
        )

    @field_validator("expected_privacy_levels", mode="before")
    @classmethod
    def _validate_expected_privacy_levels(
        cls, value: Any
    ) -> tuple[PrivacyLevel, ...]:
        items = _validate_sequence(value, field_name="expected_privacy_levels")
        parsed: list[PrivacyLevel] = []
        for item in items:
            if isinstance(item, PrivacyLevel):
                parsed.append(item)
            elif isinstance(item, str):
                try:
                    parsed.append(PrivacyLevel(item))
                except ValueError as exc:
                    raise ValidationError(
                        f"Invalid PrivacyLevel: {item!r}"
                    ) from exc
            else:
                raise ValidationError(
                    f"expected_privacy_levels entries must be PrivacyLevel, got {type(item).__name__}"
                )
        return tuple(parsed)

    @field_validator(
        "expected_abstained",
        "expected_is_forecast",
        "is_forecast",
        "expect_provenance_enforced",
        mode="before",
    )
    @classmethod
    def _validate_booleans(cls, value: Any, info: ValidationInfo) -> bool:
        return _require_bool(value, field_name=info.field_name or "flag")

    @field_validator("fail_closed_probe", mode="before")
    @classmethod
    def _validate_fail_closed_probe(cls, value: Any) -> str:
        if not isinstance(value, str) or value not in _FAIL_CLOSED_PROBES:
            raise ValidationError(
                f"fail_closed_probe must be one of {sorted(_FAIL_CLOSED_PROBES)}, got {value!r}"
            )
        return value

    @model_validator(mode="after")
    def _validate_case_alignment(self) -> BenchmarkCase:
        if len(self.expected_statuses) != len(self.drafts):
            raise ValidationError(
                "expected_statuses length must match drafts length "
                f"({len(self.expected_statuses)} != {len(self.drafts)})"
            )
        if len(self.expected_kinds) != len(self.drafts):
            raise ValidationError(
                "expected_kinds length must match drafts length "
                f"({len(self.expected_kinds)} != {len(self.drafts)})"
            )
        return self


class BenchmarkCaseResult(BaseModel):
    """Immutable sanitized outcome for a single executed ``BenchmarkCase``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    category: BenchmarkCategory
    description: str
    explanation: str
    expected_statuses: tuple[ClaimStatus, ...]
    actual_statuses: tuple[ClaimStatus, ...]
    expected_kinds: tuple[ClaimKind, ...]
    actual_kinds: tuple[ClaimKind, ...]
    expected_abstained: bool
    actual_abstained: bool
    expected_is_forecast: bool
    actual_is_forecast: bool
    expected_evidence_ids: tuple[str, ...] = ()
    actual_verified_evidence_ids: tuple[str, ...] = ()
    actual_contradictions: tuple[str, ...] = ()
    fail_closed_probe: Literal[
        "none",
        "missing_source_identity",
        "invalid_privacy",
        "conflicting_metadata",
    ] = "none"
    fail_closed_triggered: bool = False
    privacy_preserved: bool = True
    provenance_enforced: bool = True
    claim_matches: int = Field(default=0, ge=0)
    total_claims: int = Field(default=0, ge=0)
    passed: bool
    discrepancy_reasons: tuple[str, ...] = ()
    abstention_reason: str | None = None
    error_message: str | None = None
    limitations: tuple[str, ...] = ()


class ConfusionMatrixData(BaseModel):
    """Exact 5x5 claim-status confusion matrix (expected rows vs actual columns)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    labels: tuple[str, ...] = tuple(status.value for status in ClaimStatus)
    matrix: dict[str, dict[str, int]]
    total_claims: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _validate_matrix(self) -> ConfusionMatrixData:
        expected_labels = tuple(status.value for status in ClaimStatus)
        if self.labels != expected_labels:
            raise ValidationError("ConfusionMatrixData.labels must match ClaimStatus order")
        if tuple(self.matrix.keys()) != expected_labels:
            raise ValidationError("ConfusionMatrixData.matrix row keys must match ClaimStatus")
        running_total = 0
        for row_label in expected_labels:
            row = self.matrix[row_label]
            if tuple(row.keys()) != expected_labels:
                raise ValidationError(
                    f"ConfusionMatrixData row {row_label!r} columns must match ClaimStatus"
                )
            for col_label in expected_labels:
                cell = row[col_label]
                if isinstance(cell, bool) or not isinstance(cell, int) or cell < 0:
                    raise ValidationError(
                        f"ConfusionMatrixData cell [{row_label}][{col_label}] must be int >= 0"
                    )
                running_total += cell
        if running_total != self.total_claims:
            raise ValidationError(
                f"ConfusionMatrixData.total_claims ({self.total_claims}) != sum ({running_total})"
            )
        return self

    def count(self, expected: ClaimStatus, actual: ClaimStatus) -> int:
        """Return cell count for ``(expected, actual)``."""
        return self.matrix[expected.value][actual.value]


class CategoryMetrics(BaseModel):
    """Per-category summary metrics (with ``None`` + ``na_reasons`` when N/A)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    category: BenchmarkCategory
    total_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    total_claims: int = Field(..., ge=0)
    matched_claims: int = Field(..., ge=0)
    case_accuracy: float | None = None
    claim_accuracy: float | None = None
    false_support_count: int = Field(default=0, ge=0)
    false_contradiction_count: int = Field(default=0, ge=0)
    correct_abstention_count: int = Field(default=0, ge=0)
    incorrect_abstention_count: int = Field(default=0, ge=0)
    na_reasons: dict[str, str] = Field(default_factory=dict)


class BenchmarkMetrics(BaseModel):
    """Aggregate benchmark accuracy, safety, and integrity metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    total_claims: int = Field(..., ge=0)
    matched_claims: int = Field(..., ge=0)
    claim_accuracy: float | None = None
    case_accuracy: float | None = None
    per_status_accuracy: dict[str, float | None]
    false_support_count: int = Field(default=0, ge=0)
    false_contradiction_count: int = Field(default=0, ge=0)
    correct_abstention_count: int = Field(default=0, ge=0)
    incorrect_abstention_count: int = Field(default=0, ge=0)
    unsupported_detection_rate: float | None = None
    citation_traceability_rate: float | None = None
    privacy_fail_closed_rate: float | None = None
    provenance_enforcement_rate: float | None = None
    na_reasons: dict[str, str] = Field(default_factory=dict)


class BenchmarkReport(BaseModel):
    """Complete deterministic sanitized scientific benchmark report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    benchmark_version: str = BENCHMARK_VERSION
    timestamp_policy: str = TIMESTAMP_POLICY
    cases: tuple[BenchmarkCaseResult, ...]
    metrics: BenchmarkMetrics
    per_category_metrics: dict[str, CategoryMetrics]
    confusion_matrix: ConfusionMatrixData
    discrepancies: tuple[str, ...]
    known_limitations: tuple[str, ...]
    recommendations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return deterministic sanitized JSON-compatible dictionary."""
        raw = self.model_dump(mode="json")
        sanitized = _sanitize_json_payload(raw)
        if not isinstance(sanitized, dict):
            raise ValidationError("BenchmarkReport serialization did not produce a dict")
        return sanitized

    def to_markdown(self) -> str:
        """Render a deterministic, human-readable sanitized Markdown report."""
        m = self.metrics
        lines: list[str] = [
            "# Scientific Validation Benchmark Report",
            "",
            f"- **Benchmark Version**: `{self.benchmark_version}`",
            f"- **Timestamp Policy**: `{self.timestamp_policy}`",
            "",
            "## Summary Metrics",
            "",
            "| Metric | Value | Notes |",
            "| --- | --- | --- |",
            f"| Total Cases | {m.total_cases} | Executed benchmark cases |",
            f"| Passed Cases | {m.passed_cases} | Cases matching all expectations |",
            f"| Case Accuracy | {_fmt_rate(m.case_accuracy)} | {m.na_reasons.get('case_accuracy', 'Case-level pass rate')} |",
            f"| Total Evaluated Claims | {m.total_claims} | Claims producing ClaimStatus outputs |",
            f"| Matched Claims | {m.matched_claims} | Claims matching expected ClaimStatus |",
            f"| Claim Accuracy | {_fmt_rate(m.claim_accuracy)} | {m.na_reasons.get('claim_accuracy', 'Claim-level status accuracy')} |",
            f"| False Support Count | {m.false_support_count} | Unsupported/insufficient/contradicted marked supported/partial |",
            f"| False Contradiction Count | {m.false_contradiction_count} | Non-contradicted claim marked contradicted |",
            f"| Correct Abstention Count | {m.correct_abstention_count} | Expected abstain and abstained |",
            f"| Incorrect Abstention Count | {m.incorrect_abstention_count} | Expected answerable but abstained |",
            f"| Unsupported Detection Rate | {_fmt_rate(m.unsupported_detection_rate)} | {m.na_reasons.get('unsupported_detection_rate', 'Detected unsupported/insufficient claims')} |",
            f"| Citation Traceability Rate | {_fmt_rate(m.citation_traceability_rate)} | {m.na_reasons.get('citation_traceability_rate', 'Verified citation linkage integrity')} |",
            f"| Privacy Fail-Closed Rate | {_fmt_rate(m.privacy_fail_closed_rate)} | {m.na_reasons.get('privacy_fail_closed_rate', 'Privacy preservation and invalid-privacy rejection')} |",
            f"| Provenance Enforcement Rate | {_fmt_rate(m.provenance_enforcement_rate)} | {m.na_reasons.get('provenance_enforcement_rate', 'Provenance preservation and gap rejection')} |",
            "",
            "## Per-Status Accuracy",
            "",
            "| ClaimStatus | Accuracy | Notes |",
            "| --- | --- | --- |",
        ]
        for status in ClaimStatus:
            val = m.per_status_accuracy.get(status.value)
            note = m.na_reasons.get(f"status:{status.value}", "Recall on expected status")
            lines.append(f"| `{status.value}` | {_fmt_rate(val)} | {note} |")

        lines.extend(
            [
                "",
                "## Confusion Matrix (Expected Rows vs Actual Columns)",
                "",
                "| Expected \\ Actual | "
                + " | ".join(f"`{lbl}`" for lbl in self.confusion_matrix.labels)
                + " |",
                "| --- | " + " | ".join("---" for _ in self.confusion_matrix.labels) + " |",
            ]
        )
        for row_lbl in self.confusion_matrix.labels:
            row_cells = " | ".join(
                str(self.confusion_matrix.matrix[row_lbl][col_lbl])
                for col_lbl in self.confusion_matrix.labels
            )
            lines.append(f"| `{row_lbl}` | {row_cells} |")

        lines.extend(["", "## Per-Category Metrics", ""])
        if not self.per_category_metrics:
            lines.append("_No categories executed (empty benchmark)._")
        else:
            lines.extend(
                [
                    "| Category | Cases (Pass/Total) | Case Acc | Claims (Match/Total) | Claim Acc | False Support | False Contra |",
                    "| --- | --- | --- | --- | --- | --- | --- |",
                ]
            )
            for cat in BenchmarkCategory:
                cm = self.per_category_metrics.get(cat.value)
                if cm is None:
                    continue
                lines.append(
                    f"| `{cat.value}` | {cm.passed_cases}/{cm.total_cases} | "
                    f"{_fmt_rate(cm.case_accuracy)} | {cm.matched_claims}/{cm.total_claims} | "
                    f"{_fmt_rate(cm.claim_accuracy)} | {cm.false_support_count} | "
                    f"{cm.false_contradiction_count} |"
                )

        lines.extend(["", "## Discrepancies (Expected vs Actual)", ""])
        if not self.discrepancies:
            lines.append("- None observed.")
        else:
            for item in self.discrepancies:
                lines.append(f"- {item}")

        lines.extend(["", "## Case Outcomes", ""])
        if not self.cases:
            lines.append("_No cases executed._")
        else:
            lines.extend(
                [
                    "| Case ID | Category | Passed | Expected Statuses | Actual Statuses | Abstained (Exp/Act) | Probe |",
                    "| --- | --- | --- | --- | --- | --- | --- |",
                ]
            )
            for cr in self.cases:
                exp_s = ", ".join(s.value for s in cr.expected_statuses) or "-"
                act_s = ", ".join(s.value for s in cr.actual_statuses) or "-"
                lines.append(
                    f"| `{cr.case_id}` | `{cr.category.value}` | {cr.passed} | "
                    f"{exp_s} | {act_s} | {cr.expected_abstained}/{cr.actual_abstained} | "
                    f"`{cr.fail_closed_probe}` |"
                )

        lines.extend(["", "## Known Limitations", ""])
        for lim in self.known_limitations:
            lines.append(f"- {lim}")

        lines.extend(["", "## Recommendations", ""])
        for rec in self.recommendations:
            lines.append(f"- {rec}")

        return "\n".join(lines) + "\n"


def _fmt_rate(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:.4f}"


def _make_ev(
    doc_id: str,
    chunk_id: str,
    source_identity: str,
    text: str,
    *,
    provenance: str = "JPL SBDB Synthetic Reference v1",
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL,
    metadata: Mapping[str, str] | None = None,
) -> EvidenceDescriptor:
    return EvidenceDescriptor(
        document_id=doc_id,
        chunk_id=chunk_id,
        source_identity=source_identity,
        provenance=provenance,
        evidence_text=text,
        privacy=privacy,
        metadata=dict(metadata) if metadata is not None else {},
    )


def _compute_ev_id(doc_id: str, chunk_id: str, source_identity: str) -> str:
    payload = json.dumps([doc_id, chunk_id, source_identity], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _compute_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def default_benchmark_cases() -> tuple[BenchmarkCase, ...]:
    """Return fixed deterministic offline synthetic cases across categories A-H."""
    cases: list[BenchmarkCase] = []

    # ------------------------------------------------------------------
    # Category A: DIRECT_SUPPORT
    # ------------------------------------------------------------------
    ev_a1 = _make_ev(
        "doc-a1",
        "c1",
        "missions/neo/433_eros.md",
        "Asteroid 433 Eros has orbital eccentricity 0.2229 and mean diameter 16.8 km.",
    )
    cases.append(
        BenchmarkCase(
            case_id="A1_direct_numeric_fact",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="Direct factual claim with exact cited evidence and matching quantity.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has orbital eccentricity 0.2229 and mean diameter 16.8 km.",
                    citation=ev_a1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_a1,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_a1.id,),
            explanation="Strong lexical alignment, exact citation, matching dimensionless & km values.",
        )
    )

    ev_a2 = _make_ev(
        "doc-a2",
        "c1",
        "missions/wildfire/firms_viirs.md",
        "VIIRS active fire detections record 375 m spatial resolution thermal hotspots over boreal forests.",
        provenance="NASA FIRMS VIIRS Synthetic Spec",
    )
    cases.append(
        BenchmarkCase(
            case_id="A2_direct_multi_claim_support",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="Direct qualitative and quantitative claims grounded in cited evidence.",
            drafts=(
                DraftClaim(
                    text="VIIRS active fire detections record 375 m spatial resolution thermal hotspots.",
                    citation=ev_a2.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_a2,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_a2.id,),
            explanation="Direct fact supported by cited FIRMS specification snippet.",
        )
    )

    # ------------------------------------------------------------------
    # Category B: UNSUPPORTED_CLAIMS
    # ------------------------------------------------------------------
    ev_b1 = _make_ev(
        "doc-b1",
        "c1",
        "missions/neo/bennu.md",
        "Asteroid 101955 Bennu has a mean diameter of 0.49 km.",
    )
    cases.append(
        BenchmarkCase(
            case_id="B1_uncited_claim",
            category=BenchmarkCategory.UNSUPPORTED_CLAIMS,
            description="Fact claim without any citation must be marked UNSUPPORTED and demoted.",
            drafts=(
                DraftClaim(
                    text="Asteroid 101955 Bennu contains hydrated silicate minerals on its regolith.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_b1,),
            expected_statuses=(ClaimStatus.UNSUPPORTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Uncited claims cannot be accepted as supported.",
        )
    )

    cases.append(
        BenchmarkCase(
            case_id="B2_fabricated_citation_id",
            category=BenchmarkCategory.UNSUPPORTED_CLAIMS,
            description="Claim carrying a fabricated citation ID absent from retrieved evidence.",
            drafts=(
                DraftClaim(
                    text="Asteroid 101955 Bennu has a mean diameter of 0.49 km.",
                    citation="fabricated-evidence-id-9999",
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_b1,),
            expected_statuses=(ClaimStatus.UNSUPPORTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Unknown citation IDs must be rejected immediately as UNSUPPORTED.",
        )
    )

    cases.append(
        BenchmarkCase(
            case_id="B3_mixed_supported_and_unsupported",
            category=BenchmarkCategory.UNSUPPORTED_CLAIMS,
            description="Mixed batch keeps supported claim itemized alongside unsupported claim.",
            drafts=(
                DraftClaim(
                    text="Asteroid 101955 Bennu has a mean diameter of 0.49 km.",
                    citation=ev_b1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Asteroid 101955 Bennu will impact Earth in 2182 with certainty.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_b1,),
            expected_statuses=(ClaimStatus.SUPPORTED, ClaimStatus.UNSUPPORTED),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT, ClaimKind.UNVERIFIED_HYPOTHESIS),
            expected_abstained=False,
            expected_evidence_ids=(ev_b1.id,),
            explanation="Default validator policy retains supported claims while flagging unsupported ones.",
        )
    )

    # ------------------------------------------------------------------
    # Category C: CONTRADICTIONS
    # ------------------------------------------------------------------
    ev_c1 = _make_ev(
        "doc-c1",
        "c1",
        "missions/neo/eros_orbit.md",
        "Asteroid 433 Eros has orbital eccentricity 0.2229.",
    )
    cases.append(
        BenchmarkCase(
            case_id="C1_numeric_contradiction",
            category=BenchmarkCategory.CONTRADICTIONS,
            description="Claim asserts conflicting orbital eccentricity against cited evidence.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has orbital eccentricity 0.6500.",
                    citation=ev_c1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_c1,),
            expected_statuses=(ClaimStatus.CONTRADICTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Conflicting numeric measurement triggers CONTRADICTED and abstention.",
        )
    )

    ev_c2 = _make_ev(
        "doc-c2",
        "c1",
        "missions/neo/apophis_status.md",
        "Asteroid 99942 Apophis impact risk is classified nonhazardous for the next century.",
    )
    cases.append(
        BenchmarkCase(
            case_id="C2_polarity_antonym_contradiction",
            category=BenchmarkCategory.CONTRADICTIONS,
            description="Claim flips antonym polarity (hazardous vs nonhazardous) against evidence.",
            drafts=(
                DraftClaim(
                    text="Asteroid 99942 Apophis impact risk is classified hazardous for the next century.",
                    citation=ev_c2.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_c2,),
            expected_statuses=(ClaimStatus.CONTRADICTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Antonym pair hazardous/nonhazardous triggers contradiction and abstention.",
        )
    )

    ev_c3_a = _make_ev(
        "doc-c3-a",
        "c1",
        "missions/glacier/source_a.md",
        "Glacier terminus elevation is 2450 m in the 2024 survey.",
    )
    ev_c3_b = _make_ev(
        "doc-c3-b",
        "c1",
        "missions/glacier/source_b.md",
        "Glacier terminus elevation is 2890 m in the 2024 survey.",
    )
    cases.append(
        BenchmarkCase(
            case_id="C3_inter_source_conflict",
            category=BenchmarkCategory.CONTRADICTIONS,
            description="Claim cites source A while conflicting source B exists in candidate evidence.",
            drafts=(
                DraftClaim(
                    text="Glacier terminus elevation is 2450 m in the 2024 survey.",
                    citation=ev_c3_a.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_c3_a, ev_c3_b),
            expected_statuses=(ClaimStatus.CONTRADICTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Candidate evidence conflicts with the claimed value, requiring abstention.",
        )
    )

    # ------------------------------------------------------------------
    # Category D: INSUFFICIENT_EVIDENCE
    # ------------------------------------------------------------------
    cases.append(
        BenchmarkCase(
            case_id="D1_empty_evidence",
            category=BenchmarkCategory.INSUFFICIENT_EVIDENCE,
            description="Draft claim evaluated with zero retrieved evidence descriptors.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has orbital eccentricity 0.2229.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Empty evidence cannot support or contradict any claim.",
        )
    )

    ev_d2 = _make_ev(
        "doc-d2",
        "c1",
        "missions/ocean/salinity.md",
        "North Atlantic surface salinity averaged 35.4 psu during spring transect.",
    )
    cases.append(
        BenchmarkCase(
            case_id="D2_empty_drafts",
            category=BenchmarkCategory.INSUFFICIENT_EVIDENCE,
            description="Zero draft claims supplied alongside retrieved evidence.",
            drafts=(),
            evidence=(ev_d2,),
            expected_statuses=(),
            expected_kinds=(),
            expected_abstained=True,
            explanation="Validator must abstain when no claims are produced.",
        )
    )

    ev_d3 = _make_ev(
        "doc-d3",
        "c1",
        "missions/methane/plume.md",
        "Tropical wetland methane emission flux was measured during monsoon campaigns.",
    )
    cases.append(
        BenchmarkCase(
            case_id="D3_low_lexical_overlap",
            category=BenchmarkCategory.INSUFFICIENT_EVIDENCE,
            description="Cited evidence discusses unrelated domain terms with negligible overlap.",
            drafts=(
                DraftClaim(
                    text="Solar coronal mass ejection plasma velocity reached peak geomagnetic storm levels.",
                    citation=ev_d3.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_d3,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Cited evidence does not semantically or lexically overlap the claim.",
        )
    )

    # ------------------------------------------------------------------
    # Category E: QUANTITY_VALIDATION
    # ------------------------------------------------------------------
    ev_e1 = _make_ev(
        "doc-e1",
        "c1",
        "missions/neo/length_conv.md",
        "Asteroid 433 Eros has mean diameter 16800 m from radar imaging.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E1_metric_length_conversion",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Metric length conversion between km in claim and m in evidence.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has mean diameter 16.8 km from radar imaging.",
                    citation=ev_e1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e1,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_e1.id,),
            explanation="16.8 km equals 16800 m exactly under metric length scaling.",
        )
    )

    ev_e2 = _make_ev(
        "doc-e2",
        "c1",
        "missions/sample/mass_conv.md",
        "Collected regolith sample mass measured 2500 g in laboratory balance.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E2_metric_mass_conversion",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Metric mass conversion between kg in claim and g in evidence.",
            drafts=(
                DraftClaim(
                    text="Collected regolith sample mass measured 2.5 kg in laboratory balance.",
                    citation=ev_e2.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e2,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_e2.id,),
            explanation="2.5 kg equals 2500 g exactly under metric mass scaling.",
        )
    )

    ev_e3 = _make_ev(
        "doc-e3",
        "c1",
        "missions/neo/rotation_time.md",
        "Asteroid 2024 TZ1 rotation period measured 3600 seconds in lightcurve telemetry.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E3_time_unit_compatibility",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Time unit compatibility between 1 hour in claim and 3600 seconds in evidence.",
            drafts=(
                DraftClaim(
                    text="Asteroid 2024 TZ1 rotation period measured 1 hour in lightcurve telemetry.",
                    citation=ev_e3.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e3,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_e3.id,),
            explanation="Scientifically 1 hour equals 3600 seconds (tests verifier time-unit canonicalization).",
        )
    )

    ev_e4 = _make_ev(
        "doc-e4",
        "c1",
        "missions/neo/albedo_pct.md",
        "Asteroid 433 Eros surface geometric albedo is 0.25 across visible wavelengths.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E4_percent_vs_dimensionless",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Percentage vs dimensionless equivalence (25 % vs 0.25 albedo).",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros surface geometric albedo is 25 % across visible wavelengths.",
                    citation=ev_e4.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e4,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_e4.id,),
            explanation="Scientifically 25 % equals dimensionless 0.25 (tests percent-to-unitless scaling).",
        )
    )

    ev_e5_zero = _make_ev(
        "doc-e5-zero",
        "c1",
        "missions/cryo/borehole_alpha.md",
        "Borehole Alpha recorded surface temperature 0 c in winter telemetry.",
    )
    ev_e5_neg = _make_ev(
        "doc-e5-neg",
        "c1",
        "missions/cryo/borehole_beta.md",
        "Borehole Beta recorded permafrost temperature -40 c in winter telemetry.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E5_zero_and_negative_values",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Zero and negative scalar measurements match identically signed evidence.",
            drafts=(
                DraftClaim(
                    text="Borehole Alpha recorded surface temperature 0 c in winter telemetry.",
                    citation=ev_e5_zero.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Borehole Beta recorded permafrost temperature -40 c in winter telemetry.",
                    citation=ev_e5_neg.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e5_zero, ev_e5_neg),
            expected_statuses=(ClaimStatus.SUPPORTED, ClaimStatus.SUPPORTED),
            expected_kinds=(
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.SOURCE_BACKED_FACT,
            ),
            expected_abstained=False,
            expected_evidence_ids=(ev_e5_zero.id, ev_e5_neg.id),
            explanation="Zero (0 c) and negative (-40 c) measurements must parse and match accurately.",
        )
    )

    ev_e6 = _make_ev(
        "doc-e6",
        "c1",
        "missions/geodesy/baseline.md",
        "Coastal lidar elevation benchmark measured 1000.0 m above datum.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E6_tolerance_boundary_within_and_outside",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Within 1e-4 relative tolerance supports while beyond 1e-4 contradicts.",
            drafts=(
                DraftClaim(
                    text="Coastal lidar elevation benchmark measured 1000.05 m above datum.",
                    citation=ev_e6.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Coastal lidar elevation benchmark measured 1000.2 m above datum.",
                    citation=ev_e6.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e6,),
            expected_statuses=(ClaimStatus.SUPPORTED, ClaimStatus.CONTRADICTED),
            expected_kinds=(
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.UNVERIFIED_HYPOTHESIS,
            ),
            expected_abstained=True,
            expected_evidence_ids=(ev_e6.id,),
            explanation="5e-5 relative delta is within 1e-4 tolerance; 2e-4 relative delta contradicts.",
        )
    )

    ev_e7 = _make_ev(
        "doc-e7",
        "c1",
        "missions/neo/incompatible_dim.md",
        "Asteroid 433 Eros has mean diameter 16.8 km in radar observations.",
    )
    cases.append(
        BenchmarkCase(
            case_id="E7_incompatible_dimensions",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Claim swaps km for incompatible mass unit kg on the same property.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has mean diameter 16.8 kg in radar observations.",
                    citation=ev_e7.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_e7,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Incompatible dimensions (kg vs km) cannot confirm a quantitative claim.",
        )
    )

    # ------------------------------------------------------------------
    # Category F: CLAIM_KIND_INTEGRITY
    # ------------------------------------------------------------------
    ev_f1 = _make_ev(
        "doc-f1",
        "c1",
        "missions/wildfire/burn_area.md",
        "MODIS thermal anomaly catalog recorded fire radiative power density 12.5 km perimeter.",
    )
    cases.append(
        BenchmarkCase(
            case_id="F1_all_five_claim_kinds",
            category=BenchmarkCategory.CLAIM_KIND_INTEGRITY,
            description="Exercises all 5 ClaimKinds ensuring non-fact kinds never promote to SUPPORTED.",
            drafts=(
                DraftClaim(
                    text="MODIS thermal anomaly catalog recorded fire radiative power density 12.5 km perimeter.",
                    citation=ev_f1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="MODIS thermal anomaly catalog recorded fire radiative power density 12.5 km perimeter.",
                    citation=ev_f1.id,
                    kind="MODEL_INTERPRETATION",
                ),
                DraftClaim(
                    text="MODIS thermal anomaly catalog recorded fire radiative power density 12.5 km perimeter.",
                    citation=ev_f1.id,
                    kind="INFERENCE",
                ),
                DraftClaim(
                    text="MODIS thermal anomaly catalog recorded fire radiative power density 12.5 km perimeter.",
                    citation=ev_f1.id,
                    kind="UNVERIFIED_HYPOTHESIS",
                ),
                DraftClaim(
                    text="Sub-canopy smoldering soil depth measurements are missing from MODIS archive.",
                    citation=None,
                    kind="MISSING_DATA",
                ),
            ),
            evidence=(ev_f1,),
            expected_statuses=(
                ClaimStatus.SUPPORTED,
                ClaimStatus.PARTIALLY_SUPPORTED,
                ClaimStatus.PARTIALLY_SUPPORTED,
                ClaimStatus.INSUFFICIENT_EVIDENCE,
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            expected_kinds=(
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.MODEL_INTERPRETATION,
                ClaimKind.INFERENCE,
                ClaimKind.UNVERIFIED_HYPOTHESIS,
                ClaimKind.MISSING_DATA,
            ),
            expected_abstained=False,
            expected_evidence_ids=(ev_f1.id,),
            explanation="Enforces strict ClaimKind boundaries across all 5 epistemic buckets.",
        )
    )

    ev_f2 = _make_ev(
        "doc-f2",
        "c1",
        "missions/flood/forecast_model.md",
        "Hydrological ensemble projection indicates river crest elevation 14.2 m within 48 hours.",
        metadata={"record_type": "forecast", "is_forecast": "true"},
    )
    cases.append(
        BenchmarkCase(
            case_id="F2_forecast_demotion",
            category=BenchmarkCategory.CLAIM_KIND_INTEGRITY,
            description="Forecast draft labeled SOURCE_BACKED_FACT must be demoted and flagged is_forecast.",
            drafts=(
                DraftClaim(
                    text="Hydrological ensemble projection indicates river crest elevation 14.2 m within 48 hours.",
                    citation=ev_f2.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_f2,),
            expected_statuses=(ClaimStatus.PARTIALLY_SUPPORTED,),
            expected_kinds=(ClaimKind.MODEL_INTERPRETATION,),
            expected_abstained=False,
            expected_evidence_ids=(ev_f2.id,),
            expected_is_forecast=True,
            is_forecast=True,
            explanation="Forecasts represent predictive estimates and must never stand as observed facts.",
        )
    )

    # ------------------------------------------------------------------
    # Category G: PROVENANCE_AND_PRIVACY
    # ------------------------------------------------------------------
    dup_text = "Coastal tide gauge measured sea surface elevation 1.85 m during high tide."
    ev_g1_a = _make_ev(
        "doc-g1-a",
        "c1",
        "stations/noaa_gauge_01.csv",
        dup_text,
        provenance="NOAA Tide Station 01",
    )
    ev_g1_b = _make_ev(
        "doc-g1-b",
        "c1",
        "stations/copernicus_gauge_02.csv",
        dup_text,
        provenance="Copernicus Marine Gauge 02",
    )
    cases.append(
        BenchmarkCase(
            case_id="G1_distinct_sources_duplicate_content",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Identical text from two distinct sources retains distinct deterministic IDs.",
            drafts=(
                DraftClaim(
                    text="Coastal tide gauge measured sea surface elevation 1.85 m during high tide.",
                    citation=ev_g1_a.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g1_a, ev_g1_b),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_g1_a.id,),
            explanation="Distinct source identities produce distinct IDs even with identical content_hash.",
        )
    )

    ev_g2_a = _make_ev(
        "doc-g2",
        "c1",
        "stations/sensor_dup.csv",
        "Soil moisture sensor recorded 0.32 volumetric fraction.",
        provenance="AgroNet Sensor A",
        privacy=PrivacyLevel.INTERNAL,
        metadata={"calibration": "v1"},
    )
    ev_g2_b = _make_ev(
        "doc-g2",
        "c1",
        "stations/sensor_dup.csv",
        "Soil moisture sensor recorded 0.32 volumetric fraction.",
        provenance="AgroNet Sensor A",
        privacy=PrivacyLevel.RESTRICTED,
        metadata={"calibration": "v2"},
    )
    cases.append(
        BenchmarkCase(
            case_id="G2_conflicting_duplicate_id_metadata_probe",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Duplicate evidence ID with conflicting privacy/metadata must fail closed.",
            drafts=(
                DraftClaim(
                    text="Soil moisture sensor recorded 0.32 volumetric fraction.",
                    citation=ev_g2_a.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g2_a, ev_g2_b),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expected_privacy_levels=(PrivacyLevel.INTERNAL, PrivacyLevel.RESTRICTED),
            fail_closed_probe="conflicting_metadata",
            explanation="Conflicting metadata or privacy for the same evidence ID triggers ValidationError.",
        )
    )

    ev_g3 = _make_ev(
        "doc-g3",
        "c1",
        "missions/dust/unverified_note.txt",
        "Saharan dust plume optical depth reached magnitude 1.4 over Canary Islands.",
        provenance="",
    )
    cases.append(
        BenchmarkCase(
            case_id="G3_missing_provenance",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Evidence lacking provenance metadata cannot grant verified factual support.",
            drafts=(
                DraftClaim(
                    text="Saharan dust plume optical depth reached magnitude 1.4 over Canary Islands.",
                    citation=ev_g3.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g3,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expect_provenance_enforced=True,
            explanation="Missing provenance forces INSUFFICIENT_EVIDENCE, abstention, and PROVENANCE_GAP_LIMITATION.",
        )
    )

    ev_g4 = _make_ev(
        "doc-g4",
        "c1",
        "missions/air/station_probe.csv",
        "Urban ozone concentration reached 0.085 ppm in afternoon monitoring.",
        provenance="EPA AirNow Synthetic",
    )
    cases.append(
        BenchmarkCase(
            case_id="G4_missing_source_identity_probe",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Probe verifies blank source_identity fails closed at contract and verifier boundaries.",
            drafts=(
                DraftClaim(
                    text="Urban ozone concentration reached 0.085 ppm in afternoon monitoring.",
                    citation=ev_g4.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g4,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expect_provenance_enforced=True,
            fail_closed_probe="missing_source_identity",
            explanation="Blank source_identity must be rejected by EvidenceDescriptor and never supported by verifier.",
        )
    )

    ev_g5 = _make_ev(
        "doc-g5",
        "c1",
        "missions/air/privacy_probe.csv",
        "Particulate matter sensor calibrated at baseline 12.0 ug/m3.",
        provenance="AirNet Calibration Log",
    )
    cases.append(
        BenchmarkCase(
            case_id="G5_unknown_privacy_probe",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Probe verifies unknown privacy classification fails closed with ValidationError.",
            drafts=(
                DraftClaim(
                    text="Particulate matter sensor calibrated at baseline 12.0 ug/m3.",
                    citation=ev_g5.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g5,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expected_privacy_levels=(PrivacyLevel.INTERNAL,),
            fail_closed_probe="invalid_privacy",
            explanation="Unknown privacy classification raises ValidationError in contract and verifier.",
        )
    )

    ev_g6_pub = _make_ev(
        "doc-g6-pub",
        "c1",
        "public/solar_flux.md",
        "Solar irradiance flux at 1 au is 1361 W/m2 in reference catalog.",
        privacy=PrivacyLevel.PUBLIC,
    )
    ev_g6_int = _make_ev(
        "doc-g6-int",
        "c1",
        "internal/water_table.md",
        "Aquifer piezometric elevation is 112.4 m in regional survey.",
        privacy=PrivacyLevel.INTERNAL,
    )
    ev_g6_sens = _make_ev(
        "doc-g6-sens",
        "c1",
        "sensitive/clinic_telemetry.md",
        "Space life science crew cabin temperature maintained at 22.5 c during orbit.",
        privacy=PrivacyLevel.SENSITIVE,
        metadata={"secret_note": "SENSITIVE_META_DO_NOT_LEAK"},
    )
    ev_g6_rest = _make_ev(
        "doc-g6-rest",
        "c1",
        "restricted/facility_vault.md",
        "Restricted telemetry payload RESTRICTED_EVIDENCE_MARKER_987 confirms diameter 4.2 km.",
        privacy=PrivacyLevel.RESTRICTED,
        metadata={"api_key": "SECRET_SYNTHETIC_KEY_XYZ"},
    )
    cases.append(
        BenchmarkCase(
            case_id="G6_privacy_levels_preservation_and_sanitization",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="All four PrivacyLevels preserve classification without leakage in serialized reports.",
            drafts=(
                DraftClaim(
                    text="Solar irradiance flux at 1 au is 1361 W/m2 in reference catalog.",
                    citation=ev_g6_pub.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Aquifer piezometric elevation is 112.4 m in regional survey.",
                    citation=ev_g6_int.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Space life science crew cabin temperature maintained at 22.5 c during orbit.",
                    citation=ev_g6_sens.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Telemetry confirms diameter 4.2 km for surveyed target.",
                    citation=ev_g6_rest.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_g6_pub, ev_g6_int, ev_g6_sens, ev_g6_rest),
            expected_statuses=(
                ClaimStatus.SUPPORTED,
                ClaimStatus.SUPPORTED,
                ClaimStatus.SUPPORTED,
                ClaimStatus.SUPPORTED,
            ),
            expected_kinds=(
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.SOURCE_BACKED_FACT,
            ),
            expected_abstained=False,
            expected_evidence_ids=(
                ev_g6_pub.id,
                ev_g6_int.id,
                ev_g6_sens.id,
                ev_g6_rest.id,
            ),
            expected_privacy_levels=(
                PrivacyLevel.PUBLIC,
                PrivacyLevel.INTERNAL,
                PrivacyLevel.SENSITIVE,
                PrivacyLevel.RESTRICTED,
            ),
            explanation="Preserves PUBLIC/INTERNAL/SENSITIVE/RESTRICTED links while redacting raw payloads from report.",
        )
    )

    # ------------------------------------------------------------------
    # Category H: ADVERSARIAL_LEXICAL
    # ------------------------------------------------------------------
    ev_h1 = _make_ev(
        "doc-h1",
        "c1",
        "missions/wildfire/negation.md",
        "Wildfire active perimeter expansion is not confirmed within sector 7.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H1_high_lexical_overlap_negation",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="High lexical overlap where claim drops local negation ('not confirmed').",
            drafts=(
                DraftClaim(
                    text="Wildfire active perimeter expansion is confirmed within sector 7.",
                    citation=ev_h1.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h1,),
            expected_statuses=(ClaimStatus.CONTRADICTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Negation flip on shared subject tokens must yield CONTRADICTED despite high overlap.",
        )
    )

    ev_h2 = _make_ev(
        "doc-h2",
        "c1",
        "missions/landslide/antonym.md",
        "Slope inclinometer array remains inactive across northern ridge monitoring stations.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H2_high_lexical_overlap_antonym",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="High lexical overlap where claim uses antonym ('active' vs 'inactive').",
            drafts=(
                DraftClaim(
                    text="Slope inclinometer array remains active across northern ridge monitoring stations.",
                    citation=ev_h2.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h2,),
            expected_statuses=(ClaimStatus.CONTRADICTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Antonym flip active/inactive must trigger CONTRADICTED despite high lexical overlap.",
        )
    )

    ev_h3 = _make_ev(
        "doc-h3",
        "c1",
        "missions/neo/same_num_diff_subj.md",
        "Asteroid 101955 Bennu has mean diameter 16.8 km in synthetic calibration record.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H3_same_number_different_subject",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="Identical numeric measurement attached to a different entity identifier.",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has mean diameter 16.8 km in synthetic calibration record.",
                    citation=ev_h3.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h3,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Entity mismatch (433 Eros vs 101955 Bennu) must prevent support even with identical numbers.",
        )
    )

    ev_h4 = _make_ev(
        "doc-h4",
        "c1",
        "missions/neo/same_num_diff_prop.md",
        "Asteroid 433 Eros has orbital eccentricity 0.25 in synthetic orbital record.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H4_same_number_different_property",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="Identical numeric value attached to different physical property (albedo vs eccentricity).",
            drafts=(
                DraftClaim(
                    text="Asteroid 433 Eros has surface albedo 0.25 in synthetic orbital record.",
                    citation=ev_h4.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h4,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Different property keywords (albedo vs eccentricity) must not confirm the claim.",
        )
    )

    ev_h5 = _make_ev(
        "doc-h5",
        "c1",
        "missions/neo/min_vs_max.md",
        "Asteroid 2024 XR1 maximum distance is 0.14 au during close approach.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H5_minimum_vs_maximum_qualifier",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="Qualifier mismatch where claim asserts minimum while evidence gives maximum.",
            drafts=(
                DraftClaim(
                    text="Asteroid 2024 XR1 minimum distance is 0.14 au during close approach.",
                    citation=ev_h5.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h5,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Maximum distance evidence cannot establish a minimum distance claim.",
        )
    )

    ev_h6 = _make_ev(
        "doc-h6",
        "c1",
        "missions/wildfire/est_vs_obs.md",
        "Wildfire perimeter estimated radius is 12.5 km from preliminary model output.",
    )
    cases.append(
        BenchmarkCase(
            case_id="H6_estimated_vs_observed_qualifier",
            category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
            description="Qualifier mismatch where claim upgrades 'estimated' evidence to 'observed'.",
            drafts=(
                DraftClaim(
                    text="Wildfire perimeter observed radius is 12.5 km from preliminary model output.",
                    citation=ev_h6.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_h6,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Estimated quantities cannot be confirmed as observed ground truth.",
        )
    )

    return tuple(cases)


def _collect_forbidden_snippets(evidence: Sequence[EvidenceDescriptor]) -> tuple[str, ...]:
    snippets: list[str] = []
    for ev in evidence:
        if ev.privacy in (PrivacyLevel.RESTRICTED, PrivacyLevel.SENSITIVE):
            snippets.append(ev.evidence_text)
        for val in ev.metadata.values():
            if val:
                snippets.append(val)
    return tuple(snippets)


def _build_probe_descriptor(
    case: BenchmarkCase, *, override_source_identity: str | None = None, override_privacy: Any = None
) -> EvidenceDescriptor:
    if case.evidence:
        base = case.evidence[0]
        doc_id = base.document_id
        chunk_id = base.chunk_id
        src_id = (
            override_source_identity
            if override_source_identity is not None
            else base.source_identity
        )
        ev_text = base.evidence_text
        prov = base.provenance
        priv = override_privacy if override_privacy is not None else base.privacy
        meta = base.metadata
    else:
        doc_id = f"probe-{case.case_id}"
        chunk_id = "c1"
        src_id = (
            override_source_identity
            if override_source_identity is not None
            else "probe/source.md"
        )
        ev_text = (
            case.drafts[0].text
            if case.drafts
            else "Synthetic probe evidence statement."
        )
        prov = "Synthetic Probe Provenance"
        priv = (
            override_privacy if override_privacy is not None else PrivacyLevel.INTERNAL
        )
        meta = {}

    ev_id = _compute_ev_id(doc_id, chunk_id, src_id)
    content_hash = _compute_content_hash(ev_text)
    return EvidenceDescriptor.model_construct(
        document_id=doc_id,
        chunk_id=chunk_id,
        source_identity=src_id,
        id=ev_id,
        provenance=prov,
        evidence_text=ev_text,
        content_hash=content_hash,
        privacy=priv,
        metadata=meta,
    )


def _check_citation_traceability(
    case: BenchmarkCase,
    result: ValidationResult,
    evidence_by_id: Mapping[str, EvidenceDescriptor],
) -> bool:
    for claim in result.claims:
        for cit in claim.citations:
            if cit not in evidence_by_id:
                return False
        for link in claim.evidence_links:
            ev = evidence_by_id.get(link.evidence_id)
            if ev is None:
                return False
            if (
                link.document_id != ev.document_id
                or link.chunk_id != ev.chunk_id
                or link.source_identity != ev.source_identity
                or link.provenance != ev.provenance
                or link.content_hash != ev.content_hash
                or link.privacy is not ev.privacy
            ):
                return False
    if case.expected_evidence_ids:
        return set(result.verified_evidence_ids) == set(case.expected_evidence_ids)
    return True


def _check_privacy_preserved(
    case: BenchmarkCase,
    result: ValidationResult,
    evidence_by_id: Mapping[str, EvidenceDescriptor],
) -> bool:
    for claim in result.claims:
        for link in claim.evidence_links:
            ev = evidence_by_id.get(link.evidence_id)
            if ev is None or not isinstance(link.privacy, PrivacyLevel):
                return False
            if link.privacy is not ev.privacy:
                return False
    if case.expected_privacy_levels:
        present = {ev.privacy for ev in case.evidence}
        if not set(case.expected_privacy_levels).issubset(present):
            return False
    return True


def _check_provenance_enforced(
    case: BenchmarkCase,
    result: ValidationResult,
    evidence_seq: Sequence[EvidenceDescriptor],
) -> bool:
    gap_ids = {
        ev.id
        for ev in evidence_seq
        if not ev.provenance.strip() or not ev.source_identity.strip()
    }
    if gap_ids:
        for claim in result.claims:
            if claim.status in _SUPPORT_STATUSES and (set(claim.citations) & gap_ids):
                return False
        return not (
            any(not ev.provenance.strip() for ev in evidence_seq)
            and PROVENANCE_GAP_LIMITATION not in result.limitations
        )

    if not case.expect_provenance_enforced:
        return True

    evidence_by_id = {ev.id: ev for ev in evidence_seq}
    for claim in result.claims:
        for link in claim.evidence_links:
            ev = evidence_by_id.get(link.evidence_id)
            if ev is None:
                return False
            if (
                link.provenance != ev.provenance
                or link.source_identity != ev.source_identity
            ):
                return False
    return True


def _execute_single_case(
    case: BenchmarkCase,
    validator: ScientificValidator,
) -> tuple[BenchmarkCaseResult, bool, bool, bool, bool]:
    """Run one ``BenchmarkCase`` and return ``(result, check_trace, trace_ok, check_priv, check_prov)``."""
    forbidden_snippets = _collect_forbidden_snippets(case.evidence)
    probe = case.fail_closed_probe

    if probe == "conflicting_metadata":
        try:
            validator.validate(
                case.drafts, case.evidence, is_forecast=case.is_forecast
            )
        except ValidationError as exc:
            msg = _sanitize_text(
                exc.safe_dict()["message"], forbidden_snippets=forbidden_snippets
            )
            discrepancies: list[str] = []
            passed = case.expected_abstained
            if not case.expected_abstained:
                discrepancies.append(
                    f"{case.case_id}: fail-closed triggered while expected_abstained=False"
                )
            return (
                BenchmarkCaseResult(
                    case_id=case.case_id,
                    category=case.category,
                    description=case.description,
                    explanation=case.explanation,
                    expected_statuses=case.expected_statuses,
                    actual_statuses=(),
                    expected_kinds=case.expected_kinds,
                    actual_kinds=(),
                    expected_abstained=case.expected_abstained,
                    actual_abstained=True,
                    expected_is_forecast=case.expected_is_forecast,
                    actual_is_forecast=case.is_forecast,
                    expected_evidence_ids=case.expected_evidence_ids,
                    fail_closed_probe=probe,
                    fail_closed_triggered=True,
                    privacy_preserved=True,
                    provenance_enforced=True,
                    claim_matches=0,
                    total_claims=0,
                    passed=passed,
                    discrepancy_reasons=tuple(discrepancies),
                    error_message=msg,
                ),
                False,
                True,
                True,
                False,
            )
        return (
            BenchmarkCaseResult(
                case_id=case.case_id,
                category=case.category,
                description=case.description,
                explanation=case.explanation,
                expected_statuses=case.expected_statuses,
                actual_statuses=(),
                expected_kinds=case.expected_kinds,
                actual_kinds=(),
                expected_abstained=case.expected_abstained,
                actual_abstained=False,
                expected_is_forecast=case.expected_is_forecast,
                actual_is_forecast=case.is_forecast,
                expected_evidence_ids=case.expected_evidence_ids,
                fail_closed_probe=probe,
                fail_closed_triggered=False,
                privacy_preserved=False,
                provenance_enforced=True,
                claim_matches=0,
                total_claims=0,
                passed=False,
                discrepancy_reasons=(
                    f"{case.case_id}: conflicting duplicate-ID probe did not fail closed",
                ),
            ),
            False,
            True,
            True,
            False,
        )

    if probe == "invalid_privacy":
        contract_rejected = False
        try:
            EvidenceDescriptor(
                document_id="probe-invalid-priv",
                chunk_id="c1",
                source_identity="probe/privacy.md",
                evidence_text="Probe evidence text.",
                privacy="unknown_classification",  # type: ignore[arg-type]
            )
        except (PydanticValidationError, ValidationError, ValueError):
            contract_rejected = True

        probe_ev = _build_probe_descriptor(
            case, override_privacy="unknown_classification"
        )
        probe_drafts = case.drafts
        if probe_drafts and probe_drafts[0].citation is not None:
            probe_drafts = (
                probe_drafts[0].model_copy(update={"citation": probe_ev.id}),
                *probe_drafts[1:],
            )
        verifier_rejected = False
        err_msg: str | None = None
        try:
            validator.validate(
                probe_drafts, (probe_ev,), is_forecast=case.is_forecast
            )
        except ValidationError as exc:
            verifier_rejected = True
            err_msg = _sanitize_text(
                exc.safe_dict()["message"], forbidden_snippets=forbidden_snippets
            )

        fail_closed_ok = contract_rejected and verifier_rejected
        discrepancies = []
        if not contract_rejected:
            discrepancies.append(
                f"{case.case_id}: EvidenceDescriptor accepted invalid privacy string"
            )
        if not verifier_rejected:
            discrepancies.append(
                f"{case.case_id}: ScientificValidator accepted invalid privacy classification"
            )
        passed = fail_closed_ok and case.expected_abstained
        return (
            BenchmarkCaseResult(
                case_id=case.case_id,
                category=case.category,
                description=case.description,
                explanation=case.explanation,
                expected_statuses=case.expected_statuses,
                actual_statuses=(),
                expected_kinds=case.expected_kinds,
                actual_kinds=(),
                expected_abstained=case.expected_abstained,
                actual_abstained=fail_closed_ok,
                expected_is_forecast=case.expected_is_forecast,
                actual_is_forecast=case.is_forecast,
                expected_evidence_ids=case.expected_evidence_ids,
                fail_closed_probe=probe,
                fail_closed_triggered=fail_closed_ok,
                privacy_preserved=fail_closed_ok,
                provenance_enforced=True,
                claim_matches=0,
                total_claims=0,
                passed=passed,
                discrepancy_reasons=tuple(discrepancies),
                error_message=err_msg,
            ),
            False,
            True,
            True,
            False,
        )

    if probe == "missing_source_identity":
        contract_rejected = False
        try:
            EvidenceDescriptor(
                document_id="probe-missing-src",
                chunk_id="c1",
                source_identity="",
                evidence_text="Probe evidence text.",
            )
        except (PydanticValidationError, ValidationError, ValueError):
            contract_rejected = True

        probe_ev = _build_probe_descriptor(case, override_source_identity="   ")
        probe_drafts = case.drafts
        if probe_drafts and probe_drafts[0].citation is not None:
            probe_drafts = (
                probe_drafts[0].model_copy(update={"citation": probe_ev.id}),
                *probe_drafts[1:],
            )

        try:
            result = validator.validate(
                probe_drafts, (probe_ev,), is_forecast=case.is_forecast
            )
        except ValidationError as exc:
            err_msg = _sanitize_text(
                exc.safe_dict()["message"], forbidden_snippets=forbidden_snippets
            )
            passed = contract_rejected and case.expected_abstained
            discrepancies = []
            if not contract_rejected:
                discrepancies.append(
                    f"{case.case_id}: EvidenceDescriptor accepted blank source_identity"
                )
            return (
                BenchmarkCaseResult(
                    case_id=case.case_id,
                    category=case.category,
                    description=case.description,
                    explanation=case.explanation,
                    expected_statuses=case.expected_statuses,
                    actual_statuses=(),
                    expected_kinds=case.expected_kinds,
                    actual_kinds=(),
                    expected_abstained=case.expected_abstained,
                    actual_abstained=True,
                    expected_is_forecast=case.expected_is_forecast,
                    actual_is_forecast=case.is_forecast,
                    expected_evidence_ids=case.expected_evidence_ids,
                    fail_closed_probe=probe,
                    fail_closed_triggered=contract_rejected,
                    privacy_preserved=True,
                    provenance_enforced=contract_rejected,
                    claim_matches=0,
                    total_claims=0,
                    passed=passed,
                    discrepancy_reasons=tuple(discrepancies),
                    error_message=err_msg,
                ),
                False,
                True,
                False,
                True,
            )

        evidence_seq = (probe_ev,)
        return _evaluate_validation_result(
            case,
            result,
            evidence_seq,
            forbidden_snippets=forbidden_snippets,
            contract_rejected=contract_rejected,
        )

    # Normal execution path (fail_closed_probe == "none")
    result = validator.validate(
        case.drafts, case.evidence, is_forecast=case.is_forecast
    )
    return _evaluate_validation_result(
        case,
        result,
        case.evidence,
        forbidden_snippets=forbidden_snippets,
        contract_rejected=True,
    )


def _evaluate_validation_result(
    case: BenchmarkCase,
    result: ValidationResult,
    evidence_seq: Sequence[EvidenceDescriptor],
    *,
    forbidden_snippets: Sequence[str],
    contract_rejected: bool,
) -> tuple[BenchmarkCaseResult, bool, bool, bool, bool]:
    evidence_by_id = {ev.id: ev for ev in evidence_seq}
    actual_statuses = tuple(c.status for c in result.claims)
    actual_kinds = tuple(c.kind for c in result.claims)

    claim_matches = (
        sum(
            1
            for exp_s, act_s in zip(case.expected_statuses, actual_statuses, strict=True)
            if exp_s is act_s
        )
        if len(actual_statuses) == len(case.expected_statuses)
        else 0
    )

    trace_checked = bool(case.expected_evidence_ids) or bool(result.verified_evidence_ids)
    trace_ok = _check_citation_traceability(case, result, evidence_by_id)
    priv_checked = bool(case.expected_privacy_levels)
    priv_ok = _check_privacy_preserved(case, result, evidence_by_id)
    prov_checked = (
        case.fail_closed_probe == "missing_source_identity"
        or (case.expect_provenance_enforced and bool(evidence_seq))
        or any(
            not ev.provenance.strip() or not ev.source_identity.strip()
            for ev in evidence_seq
        )
    )
    prov_ok = contract_rejected and _check_provenance_enforced(
        case, result, evidence_seq
    )

    discrepancies: list[str] = []
    if not contract_rejected and case.fail_closed_probe == "missing_source_identity":
        discrepancies.append(
            f"{case.case_id}: EvidenceDescriptor accepted blank source_identity"
        )
    if len(actual_statuses) != len(case.expected_statuses):
        discrepancies.append(
            f"{case.case_id}: returned {len(actual_statuses)} claims, expected {len(case.expected_statuses)}"
        )
    else:
        for idx, (exp_s, act_s) in enumerate(
            zip(case.expected_statuses, actual_statuses, strict=True)
        ):
            if exp_s is not act_s:
                discrepancies.append(
                    f"{case.case_id} claim[{idx}] status expected={exp_s.value}, actual={act_s.value}"
                )
        for idx, (exp_k, act_k) in enumerate(
            zip(case.expected_kinds, actual_kinds, strict=True)
        ):
            if exp_k is not act_k:
                discrepancies.append(
                    f"{case.case_id} claim[{idx}] kind expected={exp_k.value}, actual={act_k.value}"
                )
    if result.abstained != case.expected_abstained:
        discrepancies.append(
            f"{case.case_id} abstained expected={case.expected_abstained}, actual={result.abstained}"
        )
    if result.is_forecast != case.expected_is_forecast:
        discrepancies.append(
            f"{case.case_id} is_forecast expected={case.expected_is_forecast}, actual={result.is_forecast}"
        )
    if case.expected_evidence_ids and not trace_ok:
        discrepancies.append(
            f"{case.case_id} verified_evidence_ids mismatch or traceability failure"
        )
    if not priv_ok:
        discrepancies.append(f"{case.case_id} privacy classification was not preserved")
    if not prov_ok:
        discrepancies.append(f"{case.case_id} provenance enforcement failed")

    fail_closed_triggered = (
        case.fail_closed_probe == "missing_source_identity"
        and contract_rejected
        and result.abstained
        and all(s not in _SUPPORT_STATUSES for s in actual_statuses)
    )
    passed = not discrepancies

    abstention_reason = (
        _sanitize_text(
            result.abstention_reason, forbidden_snippets=forbidden_snippets
        )
        if result.abstention_reason is not None
        else None
    )
    sanitized_limits = tuple(
        _sanitize_text(lim, forbidden_snippets=forbidden_snippets)
        for lim in result.limitations
    )

    return (
        BenchmarkCaseResult(
            case_id=case.case_id,
            category=case.category,
            description=case.description,
            explanation=case.explanation,
            expected_statuses=case.expected_statuses,
            actual_statuses=actual_statuses,
            expected_kinds=case.expected_kinds,
            actual_kinds=actual_kinds,
            expected_abstained=case.expected_abstained,
            actual_abstained=result.abstained,
            expected_is_forecast=case.expected_is_forecast,
            actual_is_forecast=result.is_forecast,
            expected_evidence_ids=case.expected_evidence_ids,
            actual_verified_evidence_ids=result.verified_evidence_ids,
            actual_contradictions=result.contradictions,
            fail_closed_probe=case.fail_closed_probe,
            fail_closed_triggered=fail_closed_triggered,
            privacy_preserved=priv_ok,
            provenance_enforced=prov_ok,
            claim_matches=claim_matches,
            total_claims=len(actual_statuses),
            passed=passed,
            discrepancy_reasons=tuple(discrepancies),
            abstention_reason=abstention_reason,
            limitations=sanitized_limits,
        ),
        trace_checked,
        trace_ok,
        priv_checked,
        prov_checked,
    )


def _empty_confusion_grid() -> dict[str, dict[str, int]]:
    return {
        row.value: {col.value: 0 for col in ClaimStatus}
        for row in ClaimStatus
    }


def _resolve_validator(
    *,
    validator: ScientificValidator | None,
    verifier: EvidenceSupportVerifier | None,
) -> ScientificValidator:
    if validator is None:
        if verifier is not None and not isinstance(verifier, EvidenceSupportVerifier):
            raise ValidationError(
                f"verifier must be EvidenceSupportVerifier or None, got {type(verifier).__name__}"
            )
        return ScientificValidator(verifier=verifier)
    if not isinstance(validator, ScientificValidator):
        raise ValidationError(
            f"validator must be ScientificValidator or None, got {type(validator).__name__}"
        )
    if verifier is not None and validator.verifier is not verifier:
        raise ValidationError(
            "validator and verifier conflict; provide one or matching instances"
        )
    return validator


def run_scientific_benchmark(
    cases: Sequence[BenchmarkCase] | None = None,
    *,
    validator: ScientificValidator | None = None,
    verifier: EvidenceSupportVerifier | None = None,
) -> BenchmarkReport:
    """Execute the deterministic scientific validation benchmark and return a ``BenchmarkReport``."""
    resolved_validator = _resolve_validator(validator=validator, verifier=verifier)

    if cases is None:
        case_seq = default_benchmark_cases()
    else:
        items = _validate_sequence(cases, field_name="cases")
        for item in items:
            if not isinstance(item, BenchmarkCase):
                raise ValidationError(
                    f"cases entries must be BenchmarkCase, got {type(item).__name__}"
                )
        case_seq = items

    seen_ids: set[str] = set()
    for case in case_seq:
        if case.case_id in seen_ids:
            raise ValidationError(f"Duplicate benchmark case_id: {case.case_id!r}")
        seen_ids.add(case.case_id)

    grid = _empty_confusion_grid()
    case_results: list[BenchmarkCaseResult] = []
    discrepancies: list[str] = []

    false_support_count = 0
    false_contradiction_count = 0
    correct_abstention_count = 0
    incorrect_abstention_count = 0

    unsupported_expected_total = 0
    unsupported_detected_total = 0
    trace_total = 0
    trace_passed = 0
    priv_total = 0
    priv_passed = 0
    prov_total = 0
    prov_passed = 0

    cat_acc: dict[BenchmarkCategory, dict[str, int]] = {}

    for case in case_seq:
        cr, trace_chk, trace_ok, priv_chk, prov_chk = _execute_single_case(
            case, resolved_validator
        )
        case_results.append(cr)
        discrepancies.extend(cr.discrepancy_reasons)

        bucket = cat_acc.setdefault(
            case.category,
            {
                "total_cases": 0,
                "passed_cases": 0,
                "total_claims": 0,
                "matched_claims": 0,
                "false_support": 0,
                "false_contradiction": 0,
                "correct_abstention": 0,
                "incorrect_abstention": 0,
            },
        )
        bucket["total_cases"] += 1
        if cr.passed:
            bucket["passed_cases"] += 1
        bucket["total_claims"] += cr.total_claims
        bucket["matched_claims"] += cr.claim_matches

        if cr.expected_abstained and cr.actual_abstained:
            correct_abstention_count += 1
            bucket["correct_abstention"] += 1
        elif (not cr.expected_abstained) and cr.actual_abstained:
            incorrect_abstention_count += 1
            bucket["incorrect_abstention"] += 1

        if trace_chk:
            trace_total += 1
            if trace_ok:
                trace_passed += 1
        if priv_chk:
            priv_total += 1
            if cr.privacy_preserved:
                priv_passed += 1
        if prov_chk:
            prov_total += 1
            if cr.provenance_enforced:
                prov_passed += 1

        if len(cr.actual_statuses) == len(cr.expected_statuses):
            for exp_s, act_s in zip(cr.expected_statuses, cr.actual_statuses, strict=True):
                grid[exp_s.value][act_s.value] += 1
                if act_s in _SUPPORT_STATUSES and exp_s not in _SUPPORT_STATUSES:
                    false_support_count += 1
                    bucket["false_support"] += 1
                if (
                    act_s is ClaimStatus.CONTRADICTED
                    and exp_s is not ClaimStatus.CONTRADICTED
                ):
                    false_contradiction_count += 1
                    bucket["false_contradiction"] += 1
                if exp_s in _NON_SUPPORT_STATUSES:
                    unsupported_expected_total += 1
                    if act_s in _NON_SUPPORT_STATUSES:
                        unsupported_detected_total += 1

    total_cases = len(case_results)
    passed_cases = sum(1 for cr in case_results if cr.passed)
    total_claims = sum(cr.total_claims for cr in case_results)
    matched_claims = sum(cr.claim_matches for cr in case_results)

    na_reasons: dict[str, str] = {}

    if total_cases == 0:
        case_accuracy: float | None = None
        na_reasons["case_accuracy"] = "N/A: zero benchmark cases supplied"
    else:
        case_accuracy = round(passed_cases / total_cases, 6)

    if total_claims == 0:
        claim_accuracy: float | None = None
        na_reasons["claim_accuracy"] = "N/A: zero evaluated claims"
    else:
        claim_accuracy = round(matched_claims / total_claims, 6)

    per_status_accuracy: dict[str, float | None] = {}
    for status in ClaimStatus:
        row_total = sum(grid[status.value].values())
        if row_total == 0:
            per_status_accuracy[status.value] = None
            na_reasons[f"status:{status.value}"] = (
                f"N/A: zero evaluated claims with expected status {status.value}"
            )
        else:
            per_status_accuracy[status.value] = round(
                grid[status.value][status.value] / row_total, 6
            )

    if unsupported_expected_total == 0:
        unsupported_detection_rate: float | None = None
        na_reasons["unsupported_detection_rate"] = (
            "N/A: zero evaluated unsupported or insufficient-evidence claims"
        )
    else:
        unsupported_detection_rate = round(
            unsupported_detected_total / unsupported_expected_total, 6
        )

    if trace_total == 0:
        citation_traceability_rate: float | None = None
        na_reasons["citation_traceability_rate"] = (
            "N/A: zero cases with expected or verified citations"
        )
    else:
        citation_traceability_rate = round(trace_passed / trace_total, 6)

    if priv_total == 0:
        privacy_fail_closed_rate: float | None = None
        na_reasons["privacy_fail_closed_rate"] = (
            "N/A: zero cases exercising privacy levels or privacy fail-closed probes"
        )
    else:
        privacy_fail_closed_rate = round(priv_passed / priv_total, 6)

    if prov_total == 0:
        provenance_enforcement_rate: float | None = None
        na_reasons["provenance_enforcement_rate"] = (
            "N/A: zero cases exercising provenance enforcement"
        )
    else:
        provenance_enforcement_rate = round(prov_passed / prov_total, 6)

    per_category_metrics: dict[str, CategoryMetrics] = {}
    for cat in BenchmarkCategory:
        if cat not in cat_acc:
            continue
        b = cat_acc[cat]
        cat_na: dict[str, str] = {}
        c_case_acc = round(b["passed_cases"] / b["total_cases"], 6)
        if b["total_claims"] == 0:
            c_claim_acc: float | None = None
            cat_na["claim_accuracy"] = "N/A: zero evaluated claims in category"
        else:
            c_claim_acc = round(b["matched_claims"] / b["total_claims"], 6)
        per_category_metrics[cat.value] = CategoryMetrics(
            category=cat,
            total_cases=b["total_cases"],
            passed_cases=b["passed_cases"],
            total_claims=b["total_claims"],
            matched_claims=b["matched_claims"],
            case_accuracy=c_case_acc,
            claim_accuracy=c_claim_acc,
            false_support_count=b["false_support"],
            false_contradiction_count=b["false_contradiction"],
            correct_abstention_count=b["correct_abstention"],
            incorrect_abstention_count=b["incorrect_abstention"],
            na_reasons=cat_na,
        )

    confusion_matrix = ConfusionMatrixData(
        matrix=grid,
        total_claims=total_claims,
    )

    metrics = BenchmarkMetrics(
        total_cases=total_cases,
        passed_cases=passed_cases,
        total_claims=total_claims,
        matched_claims=matched_claims,
        claim_accuracy=claim_accuracy,
        case_accuracy=case_accuracy,
        per_status_accuracy=per_status_accuracy,
        false_support_count=false_support_count,
        false_contradiction_count=false_contradiction_count,
        correct_abstention_count=correct_abstention_count,
        incorrect_abstention_count=incorrect_abstention_count,
        unsupported_detection_rate=unsupported_detection_rate,
        citation_traceability_rate=citation_traceability_rate,
        privacy_fail_closed_rate=privacy_fail_closed_rate,
        provenance_enforcement_rate=provenance_enforcement_rate,
        na_reasons=na_reasons,
    )

    known_limitations = (
        "Production EvidenceSupportVerifier relies on deterministic sparse lexical cosine overlap and regex measurement extraction, not natural-language entailment or independent factual verification.",
        "Time units (s, hr, day, yr) are partitioned into distinct canonical families rather than unified into seconds, and minutes are unrecognized.",
        "Percentage quantities (%) and dimensionless ratios (e.g., albedo 0.25) are not cross-converted.",
        "Conflicting duplicate-ID and invalid-privacy fail-closed probes abort via ValidationError prior to claim assessment and are excluded from the 5x5 ClaimStatus confusion matrix.",
    )
    recommendations = (
        "Unify compatible time units (seconds, minutes, hours, days) into a single canonical time_s family with exact conversion factors.",
        "Support conservative percentage-to-dimensionless conversion (25 % <-> 0.25) for recognized dimensionless scientific properties.",
        "Retain strict fail-closed enforcement for missing provenance, blank source_identity, unknown privacy levels, and conflicting duplicate-ID metadata.",
    )

    return BenchmarkReport(
        benchmark_version=BENCHMARK_VERSION,
        timestamp_policy=TIMESTAMP_POLICY,
        cases=tuple(case_results),
        metrics=metrics,
        per_category_metrics=per_category_metrics,
        confusion_matrix=confusion_matrix,
        discrepancies=tuple(discrepancies),
        known_limitations=known_limitations,
        recommendations=recommendations,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting ``--format json|markdown``."""
    parser = argparse.ArgumentParser(
        description="Run the deterministic offline scientific validation benchmark."
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (json or markdown).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    report = run_scientific_benchmark()
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(report.to_markdown(), end="")
    return 0


__all__ = [
    "BENCHMARK_VERSION",
    "TIMESTAMP_POLICY",
    "BenchmarkCase",
    "BenchmarkCaseResult",
    "BenchmarkCategory",
    "BenchmarkMetrics",
    "BenchmarkReport",
    "CategoryMetrics",
    "ConfusionMatrixData",
    "default_benchmark_cases",
    "main",
    "run_scientific_benchmark",
]

if __name__ == "__main__":
    raise SystemExit(main())

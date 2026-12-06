"""Scientific claim and validation contracts for M2.4.1.

Defines strictly bounded, frozen Pydantic v2 data structures separating
model-generated draft claims from validator-assessed claim statuses,
evidence links, and abstention outcomes.

Scientific integrity posture:
- ``ClaimEvidence.overlap_score`` is a lexical diagnostic signal in ``[0.0, 1.0]``,
  NOT a probability of factual truth.
- ``ClaimStatus.SUPPORTED`` reflects deterministic structural/lexical alignment
  with retrieved evidence under explicit heuristic rules, NOT proof of
  independent scientific correctness.
- ``ValidationResult.verified_evidence_ids`` denotes evidence IDs accepted for
  the associated claim assessments, NOT universally verified source documents.
"""

from __future__ import annotations

import math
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

from ..core.contracts import PrivacyLevel
from ..core.errors import ValidationError

DEFAULT_HEURISTIC_LIMITATION = (
    "Deterministic claim validation checks citation alignment, lexical/structural "
    "consistency, and conflict signals only; it does not establish independent "
    "scientific truth."
)


def _require_non_blank(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} must be a non-blank str")
    return value


def _validate_unique_non_blank_tuple(
    value: Any, *, field_name: str
) -> tuple[str, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
        raise ValidationError(f"{field_name} must be a sequence of strings")
    items: list[str] = []
    seen: set[str] = set()
    for item in value:
        checked = _require_non_blank(item, field_name=f"{field_name} entry")
        if checked in seen:
            raise ValidationError(f"{field_name} contains duplicate entry: {checked!r}")
        seen.add(checked)
        items.append(checked)
    return tuple(items)


class ClaimStatus(str, Enum):
    """Validator-assigned support status for a claim assessment."""

    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNSUPPORTED = "unsupported"


class ClaimKind(str, Enum):
    """Closed five-bucket epistemic classification for scientific claims."""

    SOURCE_BACKED_FACT = "SOURCE_BACKED_FACT"
    MODEL_INTERPRETATION = "MODEL_INTERPRETATION"
    INFERENCE = "INFERENCE"
    UNVERIFIED_HYPOTHESIS = "UNVERIFIED_HYPOTHESIS"
    MISSING_DATA = "MISSING_DATA"


class ClaimEvidence(BaseModel):
    """Immutable link between an assessed claim and one retrieved ``EvidenceDescriptor``.

    ``overlap_score`` is a lexical diagnostic score in ``[0.0, 1.0]`` only,
    NOT a probability of truth.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    document_id: str
    chunk_id: str
    source_identity: str
    provenance: str = ""
    content_hash: str
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL
    support_role: Literal["supporting", "partial", "contradicting"]
    overlap_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Lexical diagnostic overlap score in [0.0, 1.0]; NOT a probability of truth.",
    )

    @field_validator(
        "evidence_id",
        "document_id",
        "chunk_id",
        "source_identity",
        "content_hash",
        mode="before",
    )
    @classmethod
    def _validate_required_ids(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank(value, field_name=info.field_name or "field")

    @field_validator("provenance", mode="before")
    @classmethod
    def _validate_provenance_str(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValidationError(
                f"provenance must be a str, got {type(value).__name__}"
            )
        return value

    @field_validator("privacy", mode="before")
    @classmethod
    def _validate_privacy(cls, value: Any) -> PrivacyLevel:
        if isinstance(value, PrivacyLevel):
            return value
        if isinstance(value, str):
            try:
                return PrivacyLevel(value)
            except ValueError as exc:
                raise ValidationError(f"Invalid privacy level: {value!r}") from exc
        raise ValidationError(
            f"privacy must be a PrivacyLevel or valid string, got {type(value).__name__}"
        )

    @field_validator("overlap_score", mode="before")
    @classmethod
    def _validate_overlap_score(cls, value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(
                f"overlap_score must be a float, got {type(value).__name__}"
            )
        score = float(value)
        if not math.isfinite(score) or score < 0.0 or score > 1.0:
            raise ValidationError(
                f"overlap_score must be finite and in [0.0, 1.0], got {value!r}"
            )
        return score


class ScientificClaim(BaseModel):
    """Immutable validator-assessed claim with strict citation and provenance invariants."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    status: ClaimStatus
    kind: ClaimKind
    original_kind: str
    citations: tuple[str, ...] = ()
    evidence_links: tuple[ClaimEvidence, ...] = ()
    contradicts: tuple[str, ...] = ()
    reason: str = ""
    is_heuristic_assessment: bool = True

    @field_validator("text", "original_kind", mode="before")
    @classmethod
    def _validate_non_blank_text(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank(value, field_name=info.field_name or "field")

    @field_validator("citations", "contradicts", mode="before")
    @classmethod
    def _validate_id_tuples(cls, value: Any, info: ValidationInfo) -> tuple[str, ...]:
        return _validate_unique_non_blank_tuple(
            value, field_name=info.field_name or "ids"
        )

    @field_validator("reason", mode="before")
    @classmethod
    def _validate_reason(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValidationError(f"reason must be str, got {type(value).__name__}")
        return value

    @model_validator(mode="after")
    def _enforce_claim_invariants(self) -> ScientificClaim:
        seen_evidence_ids: set[str] = set()
        support_link_ids: set[str] = set()
        contradict_link_ids: set[str] = set()

        for link in self.evidence_links:
            if link.evidence_id in seen_evidence_ids:
                raise ValidationError(
                    f"Duplicate evidence_id in evidence_links: {link.evidence_id!r}"
                )
            seen_evidence_ids.add(link.evidence_id)
            if link.support_role in ("supporting", "partial"):
                support_link_ids.add(link.evidence_id)
            else:
                contradict_link_ids.add(link.evidence_id)

        if set(self.citations) != support_link_ids:
            raise ValidationError(
                "citations must exactly match supporting/partial evidence_links IDs"
            )

        if not contradict_link_ids.issubset(set(self.contradicts)):
            raise ValidationError(
                "All contradicting evidence_links IDs must appear in contradicts"
            )

        orig_upper = self.original_kind.strip().upper()
        if orig_upper in ("INFERENCE", "MODEL_INTERPRETATION") and (
            self.kind is ClaimKind.SOURCE_BACKED_FACT
        ):
            raise ValidationError(
                "INFERENCE or MODEL_INTERPRETATION drafts cannot become SOURCE_BACKED_FACT"
            )

        if self.status is ClaimStatus.SUPPORTED:
            if self.kind is not ClaimKind.SOURCE_BACKED_FACT:
                raise ValidationError(
                    "Only SOURCE_BACKED_FACT claims can have status SUPPORTED"
                )
            if not self.citations:
                raise ValidationError(
                    "SUPPORTED claim must reference at least one verified citation"
                )
        elif self.status is ClaimStatus.PARTIALLY_SUPPORTED:
            if self.kind in (ClaimKind.MISSING_DATA, ClaimKind.UNVERIFIED_HYPOTHESIS):
                raise ValidationError(
                    f"PARTIALLY_SUPPORTED claim cannot have kind {self.kind.value}"
                )
            if not self.citations:
                raise ValidationError(
                    "PARTIALLY_SUPPORTED claim must reference at least one verified citation"
                )
        elif self.status is ClaimStatus.CONTRADICTED:
            if not self.contradicts:
                raise ValidationError(
                    "CONTRADICTED claim must include at least one contradiction reference"
                )
        elif self.status in (
            ClaimStatus.UNSUPPORTED,
            ClaimStatus.INSUFFICIENT_EVIDENCE,
        ):
            if self.citations:
                raise ValidationError(
                    f"{self.status.value} claim must not carry supporting citations"
                )
            if self.kind is ClaimKind.SOURCE_BACKED_FACT:
                raise ValidationError(
                    f"{self.status.value} claim cannot keep kind SOURCE_BACKED_FACT"
                )

        return self


class ValidationResult(BaseModel):
    """Immutable aggregate outcome of scientific claim validation.

    ``verified_evidence_ids`` denotes evidence IDs accepted for the associated
    claim assessments, NOT universally verified source documents.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    claims: tuple[ScientificClaim, ...] = ()
    abstained: bool
    abstention_reason: str | None = None
    verified_evidence_ids: tuple[str, ...] = ()
    contradictions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = (DEFAULT_HEURISTIC_LIMITATION,)
    is_forecast: bool = False
    supported_count: int = Field(default=0, ge=0)
    partial_count: int = Field(default=0, ge=0)
    contradicted_count: int = Field(default=0, ge=0)
    unsupported_count: int = Field(default=0, ge=0)
    insufficient_count: int = Field(default=0, ge=0)

    @field_validator("abstention_reason", mode="before")
    @classmethod
    def _validate_abstention_reason(cls, value: Any) -> str | None:
        if value is None:
            return None
        return _require_non_blank(value, field_name="abstention_reason")

    @field_validator("verified_evidence_ids", "contradictions", mode="before")
    @classmethod
    def _validate_unique_tuples(cls, value: Any, info: ValidationInfo) -> tuple[str, ...]:
        return _validate_unique_non_blank_tuple(
            value, field_name=info.field_name or "ids"
        )

    @field_validator("limitations", mode="before")
    @classmethod
    def _validate_limitations(cls, value: Any) -> tuple[str, ...]:
        items = _validate_unique_non_blank_tuple(value, field_name="limitations")
        if not items:
            raise ValidationError("limitations must include at least one explicit limitation")
        return items

    @model_validator(mode="after")
    def _enforce_result_invariants(self) -> ValidationResult:
        counts = {
            ClaimStatus.SUPPORTED: 0,
            ClaimStatus.PARTIALLY_SUPPORTED: 0,
            ClaimStatus.CONTRADICTED: 0,
            ClaimStatus.UNSUPPORTED: 0,
            ClaimStatus.INSUFFICIENT_EVIDENCE: 0,
        }
        claim_cited_ids: set[str] = set()
        claim_all_linked_ids: set[str] = set()
        claim_contradict_refs: set[str] = set()

        for claim in self.claims:
            counts[claim.status] += 1
            claim_cited_ids.update(claim.citations)
            claim_all_linked_ids.update(claim.citations)
            for link in claim.evidence_links:
                claim_all_linked_ids.add(link.evidence_id)
            claim_contradict_refs.update(claim.contradicts)

        expected = {
            "supported_count": counts[ClaimStatus.SUPPORTED],
            "partial_count": counts[ClaimStatus.PARTIALLY_SUPPORTED],
            "contradicted_count": counts[ClaimStatus.CONTRADICTED],
            "unsupported_count": counts[ClaimStatus.UNSUPPORTED],
            "insufficient_count": counts[ClaimStatus.INSUFFICIENT_EVIDENCE],
        }
        for field_name, expected_val in expected.items():
            actual_val = getattr(self, field_name)
            if actual_val != expected_val:
                raise ValidationError(
                    f"Inconsistent {field_name}: expected {expected_val}, got {actual_val}"
                )

        verified_set = set(self.verified_evidence_ids)
        if not claim_cited_ids.issubset(verified_set):
            raise ValidationError(
                "verified_evidence_ids must include every claim citation ID"
            )
        if not verified_set.issubset(claim_all_linked_ids):
            raise ValidationError(
                "verified_evidence_ids must reference only IDs linked in claims"
            )

        contradictions_set = set(self.contradictions)
        if not claim_contradict_refs.issubset(contradictions_set):
            raise ValidationError(
                "ValidationResult.contradictions must include all claim contradiction references"
            )
        if contradictions_set and not claim_contradict_refs:
            raise ValidationError(
                "ValidationResult.contradictions cannot contain untraceable references"
            )

        if not self.abstained:
            if self.abstention_reason is not None:
                raise ValidationError(
                    "abstention_reason must be None when abstained=False"
                )
            if self.contradicted_count > 0:
                raise ValidationError(
                    "abstained must be True when contradicted claims exist"
                )
            if (self.supported_count + self.partial_count) == 0:
                raise ValidationError(
                    "abstained must be True when no claims are supported or partially supported"
                )

        return self

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-safe dictionary representation."""
        return self.model_dump(mode="json")

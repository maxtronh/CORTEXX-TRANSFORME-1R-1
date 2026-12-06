"""Immutable structured Intermediate Representation (IR) contracts for M2.4.11.

Separates deterministic claim/evidence decomposition from alignment and final
verification decisions. All models use ``ConfigDict(frozen=True, extra="forbid")``
and finite/non-blank validation so downstream alignment never operates on
unvalidated or mutable state.
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Any, Protocol, runtime_checkable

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
from .claims import ClaimStatus


def _require_non_blank_str(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} must be a non-blank str")
    return value


def _require_optional_str(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a str, got {type(value).__name__}")
    return value


def _require_finite_float(value: Any, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field_name} must be a finite number, got {type(value).__name__}")
    val = float(value)
    if not math.isfinite(val):
        raise ValidationError(f"{field_name} must be finite, got {value!r}")
    return val


class Polarity(str, Enum):
    """Proposition polarity within a clause."""

    AFFIRMATIVE = "affirmative"
    NEGATED = "negated"
    INDETERMINATE = "indeterminate"


class QuantifierScope(str, Enum):
    """Quantifier or generality scope of a clause."""

    UNSPECIFIED = "unspecified"
    EXACT = "exact"
    EXISTENTIAL_PARTIAL = "existential_partial"
    UNIVERSAL = "universal"
    EXCLUSIVE_RESTRICTIVE = "exclusive_restrictive"


class EpistemicStatus(str, Enum):
    """Epistemic certainty / hedging classification of a clause or draft."""

    DEFINITIVE_FACT = "definitive_fact"
    HEDGED = "hedged"
    HYPOTHESIS = "hypothesis"
    INFERENCE = "inference"
    INTERPRETATION = "interpretation"
    PROTOCOL_PLANNED = "protocol_planned"
    RETRACTED_OR_ARTIFACT = "retracted_or_artifact"
    MISSING_DATA = "missing_data"


class TemporalEpoch(str, Enum):
    """Temporal epoch classification."""

    UNSPECIFIED = "unspecified"
    PAST_OBSERVED = "past_observed"
    CURRENT = "current"
    HISTORICAL = "historical"
    PROJECTED_FUTURE = "projected_future"


class VoiceRole(str, Enum):
    """Syntactic voice indicator preserved on canonicalized relations."""

    ACTIVE = "active"
    PASSIVE = "passive"
    NONE = "none"


class NLILabel(str, Enum):
    """Output labels for an optional future veto-only NLI adjudicator."""

    ENTAILMENT = "entailment"
    NEUTRAL = "neutral"
    CONTRADICTION = "contradiction"


class EntityRef(BaseModel):
    """Canonical entity or designation identifier extracted from a clause."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical: str
    raw: str
    is_alphanumeric: bool = False
    is_ambiguous_pronoun: bool = False
    prefix: str = ""
    base_id: str = ""

    @field_validator("canonical", "raw", mode="before")
    @classmethod
    def _validate_strs(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank_str(value, field_name=info.field_name or "field")

    @field_validator("prefix", "base_id", mode="before")
    @classmethod
    def _validate_optional_strs(cls, value: Any, info: ValidationInfo) -> str:
        return _require_optional_str(value, field_name=info.field_name or "field")


class MeasurementIR(BaseModel):
    """Normalized physical quantity, interval/error bar, and unit context."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    raw_text: str = ""
    value: float
    value_high: float | None = None
    is_interval: bool = False
    unit_raw: str = ""
    unit_family: str = "unitless"
    unit_resolved: bool = True
    is_signed_explicit: bool = False
    property_tokens: frozenset[str] = Field(default_factory=frozenset)
    stat_qualifiers: frozenset[str] = Field(default_factory=frozenset)
    version_tag: str | None = None
    precision_mod: str | None = None
    bound_mod: str | None = None
    clause_entities: frozenset[str] = Field(default_factory=frozenset)
    span_start: int = Field(default=0, ge=0)
    span_end: int = Field(default=0, ge=0)

    @field_validator("value", mode="before")
    @classmethod
    def _validate_value(cls, value: Any) -> float:
        return _require_finite_float(value, field_name="value")

    @field_validator("value_high", mode="before")
    @classmethod
    def _validate_value_high(cls, value: Any) -> float | None:
        if value is None:
            return None
        return _require_finite_float(value, field_name="value_high")

    @field_validator("unit_family", mode="before")
    @classmethod
    def _validate_unit_family(cls, value: Any) -> str:
        return _require_non_blank_str(value, field_name="unit_family")

    @model_validator(mode="after")
    def _check_interval_order(self) -> MeasurementIR:
        if self.value_high is not None and self.value_high < self.value:
            raise ValidationError(
                f"value_high ({self.value_high}) cannot be less than value ({self.value})"
            )
        if self.span_end < self.span_start:
            raise ValidationError("span_end must be >= span_start")
        return self


class RelationIR(BaseModel):
    """Canonical directional `(agent, op, patient)` triple after passive normalization."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    op: str
    predicate_raw: str
    agent_tokens: frozenset[str]
    patient_tokens: frozenset[str]
    agent_entities: frozenset[str] = Field(default_factory=frozenset)
    patient_entities: frozenset[str] = Field(default_factory=frozenset)
    voice: VoiceRole = VoiceRole.ACTIVE

    @field_validator("op", "predicate_raw", mode="before")
    @classmethod
    def _validate_rel_strs(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank_str(value, field_name=info.field_name or "field")

    @model_validator(mode="after")
    def _check_non_empty_roles(self) -> RelationIR:
        if not (self.agent_tokens or self.agent_entities):
            raise ValidationError("RelationIR requires non-empty agent tokens or entities")
        if not (self.patient_tokens or self.patient_entities):
            raise ValidationError("RelationIR requires non-empty patient tokens or entities")
        return self


class TemporalContext(BaseModel):
    """Epoch, dated year, observation timestamp, and protocol/retraction state."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    epoch: TemporalEpoch = TemporalEpoch.UNSPECIFIED
    years: frozenset[str] = Field(default_factory=frozenset)
    observation_times: frozenset[str] = Field(default_factory=frozenset)
    has_planned_protocol: bool = False
    has_retraction_or_invalidation: bool = False


class ConditionContext(BaseModel):
    """Conditional, experimental-environment, and domain-scope constraints."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    is_conditional: bool = False
    is_restrictive: bool = False
    premise_tokens: frozenset[str] = Field(default_factory=frozenset)
    premise_negated: bool = False
    env_conditions: tuple[MeasurementIR, ...] = ()
    domain_scopes: frozenset[str] = Field(default_factory=frozenset)


class ClauseIR(BaseModel):
    """Atomic clause proposition extracted from a claim or evidence chunk."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    clause_index: int = Field(default=0, ge=0)
    subject_tokens: frozenset[str] = Field(default_factory=frozenset)
    content_tokens: frozenset[str] = Field(default_factory=frozenset)
    entities: tuple[EntityRef, ...] = ()
    has_ambiguous_referent: bool = False
    predicate_tokens: frozenset[str] = Field(default_factory=frozenset)
    antonym_tags: frozenset[str] = Field(default_factory=frozenset)
    polarity: Polarity = Polarity.AFFIRMATIVE
    quantifier: QuantifierScope = QuantifierScope.UNSPECIFIED
    epistemic: EpistemicStatus = EpistemicStatus.DEFINITIVE_FACT
    is_procedural_rejection: bool = False
    is_retracted_or_artifact: bool = False
    relations: tuple[RelationIR, ...] = ()
    measurements: tuple[MeasurementIR, ...] = ()
    temporal: TemporalContext = Field(default_factory=TemporalContext)
    condition: ConditionContext = Field(default_factory=ConditionContext)
    has_stat_null_result: bool = False
    has_unmodeled_predicate: bool = False
    is_inclusive_multi_target: bool = False
    is_copular_state: bool = False
    negated_conjuncts: frozenset[str] = Field(default_factory=frozenset)

    @field_validator("text", mode="before")
    @classmethod
    def _validate_text(cls, value: Any) -> str:
        return _require_non_blank_str(value, field_name="text")


class ClaimIR(BaseModel):
    """Structured decomposition of an unvalidated ``DraftClaim``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    original_kind: str
    citation: str | None = None
    clauses: tuple[ClauseIR, ...] = ()
    structured_measurements: tuple[MeasurementIR, ...] = ()
    contradicts: tuple[str, ...] = ()

    @field_validator("text", "original_kind", mode="before")
    @classmethod
    def _validate_claim_strs(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank_str(value, field_name=info.field_name or "field")


class EvidenceIR(BaseModel):
    """Structured decomposition of an immutable ``EvidenceDescriptor``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    document_id: str
    chunk_id: str
    source_identity: str
    provenance: str = ""
    observation_date: str = ""
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL
    text: str
    clauses: tuple[ClauseIR, ...] = ()
    is_retracted_or_artifact: bool = False

    @field_validator(
        "evidence_id",
        "document_id",
        "chunk_id",
        "source_identity",
        "text",
        mode="before",
    )
    @classmethod
    def _validate_ev_strs(cls, value: Any, info: ValidationInfo) -> str:
        return _require_non_blank_str(value, field_name=info.field_name or "field")


class NLIVerdict(BaseModel):
    """Advisory verdict from an optional future NLI model (veto-only)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    label: NLILabel
    confidence: float = Field(..., ge=0.0, le=1.0)

    @field_validator("confidence", mode="before")
    @classmethod
    def _validate_conf(cls, value: Any) -> float:
        val = _require_finite_float(value, field_name="confidence")
        if val < 0.0 or val > 1.0:
            raise ValidationError(f"confidence must be in [0.0, 1.0], got {val!r}")
        return val


@runtime_checkable
class NLIAdjudicatorProtocol(Protocol):
    """Optional future NLI plugin boundary.

    Invariant: NLI may veto or downgrade a deterministically eligible match, but
    can NEVER override a deterministic failure or establish factual support alone.
    """

    def assess_pair(self, claim_text: str, evidence_text: str) -> NLIVerdict: ...


class AlignmentReport(BaseModel):
    """Auditable alignment report between ``ClaimIR`` and ``EvidenceIR[]``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cited_present: bool
    provenance_valid: bool
    matched_clause_indices: tuple[int, ...] = ()
    unmatched_clause_indices: tuple[int, ...] = ()
    supporting_evidence_ids: tuple[str, ...] = ()
    contradiction_reasons: tuple[str, ...] = ()
    contradicting_evidence_ids: tuple[str, ...] = ()
    insufficiency_reasons: tuple[str, ...] = ()
    unsupported_reasons: tuple[str, ...] = ()
    has_unresolved_quantity: bool = False
    overlap_score: float = Field(default=0.0, ge=0.0, le=1.0)
    recommended_status: ClaimStatus

    @field_validator("overlap_score", mode="before")
    @classmethod
    def _validate_overlap(cls, value: Any) -> float:
        val = _require_finite_float(value, field_name="overlap_score")
        if val < 0.0 or val > 1.0:
            raise ValidationError(f"overlap_score must be in [0.0, 1.0], got {val!r}")
        return val

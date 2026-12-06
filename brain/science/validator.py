"""Offline deterministic scientific claim validator for M2.4.3.

Aggregates ``DraftClaim`` items verified through ``EvidenceSupportVerifier``
into an immutable M2.4.1 ``ValidationResult`` enforcing conservative
scientific-integrity, forecast-classification, privacy-preservation, and
abstention policies.

Design posture:
- Independent of the orchestrator and model adapters.
- Reuses ``EvidenceSupportVerifier`` without duplicating lexical/numeric logic.
- Always marks assessments heuristic and includes explicit limitations.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence

from ..core.contracts import PrivacyLevel
from ..core.errors import ValidationError
from ..models.result import DraftClaim, EvidenceDescriptor
from .alignment import find_ir_pair_conflicts
from .claims import (
    DEFAULT_HEURISTIC_LIMITATION,
    ClaimEvidence,
    ClaimKind,
    ClaimStatus,
    ScientificClaim,
    ValidationResult,
)
from .verifier import (
    EvidenceSupportVerifier,
    find_evidence_pair_conflicts,
    has_unresolved_quantity,
)

FORECAST_LIMITATION = (
    "Forecast or projection outputs represent predictive estimates rather than "
    "observed historical facts."
)
PARTIAL_CLAIM_LIMITATION = (
    "Partially supported, interpretive, or inferred claims reflect incomplete or "
    "model-derived coverage rather than direct observation."
)
UNSUPPORTED_CLAIM_LIMITATION = (
    "Unsupported or insufficient-evidence claims remain unverified and must not "
    "be treated as established facts."
)
CONTRADICTION_LIMITATION = (
    "One or more claims conflict with retrieved evidence and require human or "
    "primary-source resolution."
)
EMPTY_EVIDENCE_LIMITATION = (
    "No candidate evidence descriptors were available during validation."
)
PROVENANCE_GAP_LIMITATION = (
    "One or more evidence descriptors lacked provenance metadata and could not "
    "establish verified factual support."
)
UNRESOLVED_QUANTITY_LIMITATION = (
    "Quantities with unrecognized or missing units were treated conservatively as "
    "dimensionally unresolved."
)
SOURCE_CONFLICT_LIMITATION = (
    "Retrieved evidence contains mutually conflicting statements across sources."
)

_FORECAST_KIND_MARKERS = frozenset({"FORECAST", "PREDICTION", "PROJECTION"})
_FORECAST_TEXT_RE = re.compile(
    r"\b(?:forecast|forecasts|forecasted|forecasting|"
    r"predict|predicted|predicts|prediction|predictions|"
    r"projected|projection|projections|prognosis|outlook)\b",
    re.IGNORECASE,
)


def _is_forecast_evidence(evidence: Sequence[EvidenceDescriptor]) -> bool:
    for ev in evidence:
        meta = ev.metadata
        if meta.get("is_forecast", "").strip().lower() in {"true", "1", "yes"}:
            return True
        if meta.get("record_type", "").strip().lower() in {
            "forecast",
            "prediction",
            "projection",
        }:
            return True
    return False


def _is_forecast_draft(draft: DraftClaim) -> bool:
    if draft.kind.strip().upper() in _FORECAST_KIND_MARKERS:
        return True
    return bool(_FORECAST_TEXT_RE.search(draft.text))


def _normalize_claim_links_for_partial(
    links: tuple[ClaimEvidence, ...],
) -> tuple[ClaimEvidence, ...]:
    return tuple(
        link.model_copy(
            update={
                "support_role": (
                    "partial" if link.support_role == "supporting" else link.support_role
                )
            }
        )
        for link in links
    )


def _strip_supporting_links(
    links: tuple[ClaimEvidence, ...],
    *,
    contradicts: tuple[str, ...],
) -> tuple[ClaimEvidence, ...]:
    contradict_set = set(contradicts)
    return tuple(
        link
        for link in links
        if link.support_role == "contradicting" and link.evidence_id in contradict_set
    )


def _support_ids_consistent(
    citations: tuple[str, ...],
    links: tuple[ClaimEvidence, ...],
) -> bool:
    support_ids = [
        link.evidence_id
        for link in links
        if link.support_role in ("supporting", "partial")
    ]
    return (
        bool(citations)
        and len(citations) == len(set(citations))
        and len(support_ids) == len(set(support_ids))
        and set(citations) == set(support_ids)
    )


def _non_fact_kind_for_original(orig_upper: str) -> ClaimKind:
    if orig_upper == ClaimKind.MODEL_INTERPRETATION.value:
        return ClaimKind.MODEL_INTERPRETATION
    if orig_upper == ClaimKind.INFERENCE.value:
        return ClaimKind.INFERENCE
    if orig_upper == ClaimKind.MISSING_DATA.value:
        return ClaimKind.MISSING_DATA
    return ClaimKind.UNVERIFIED_HYPOTHESIS


def _aligned_non_fact_kind_for_original(orig_upper: str) -> ClaimKind:
    if orig_upper == ClaimKind.INFERENCE.value:
        return ClaimKind.INFERENCE
    return ClaimKind.MODEL_INTERPRETATION


def _demote_forecast_claim(claim: ScientificClaim) -> ScientificClaim:
    """Ensure a forecast claim is never classified as an observed fact."""
    orig_upper = claim.original_kind.strip().upper()
    target_kind = _aligned_non_fact_kind_for_original(orig_upper)
    non_fact_kind = _non_fact_kind_for_original(orig_upper)
    forecast_note = "Forecast/projection claim cannot be classified as an observed fact."
    reason = (
        claim.reason
        if forecast_note in claim.reason
        else (f"{claim.reason} {forecast_note}".strip() if claim.reason else forecast_note)
    )

    if (
        orig_upper == ClaimKind.MISSING_DATA.value
        or claim.kind is ClaimKind.MISSING_DATA
    ) and claim.status in (
        ClaimStatus.SUPPORTED,
        ClaimStatus.PARTIALLY_SUPPORTED,
    ):
        missing_note = "Missing-data claim cannot be classified as supported."
        full_reason = reason if missing_note in reason else f"{reason} {missing_note}".strip()
        return ScientificClaim(
            text=claim.text,
            status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            kind=ClaimKind.MISSING_DATA,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=full_reason,
            is_heuristic_assessment=True,
        )

    if claim.status is ClaimStatus.SUPPORTED:
        partial_links = _normalize_claim_links_for_partial(claim.evidence_links)
        if _support_ids_consistent(claim.citations, partial_links):
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.PARTIALLY_SUPPORTED,
                kind=target_kind,
                original_kind=claim.original_kind,
                citations=claim.citations,
                evidence_links=partial_links,
                contradicts=claim.contradicts,
                reason=reason,
                is_heuristic_assessment=True,
            )
        return ScientificClaim(
            text=claim.text,
            status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            kind=non_fact_kind,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=reason,
            is_heuristic_assessment=True,
        )

    if claim.status is ClaimStatus.PARTIALLY_SUPPORTED:
        if claim.kind in (
            ClaimKind.SOURCE_BACKED_FACT,
            ClaimKind.UNVERIFIED_HYPOTHESIS,
        ):
            partial_links = _normalize_claim_links_for_partial(claim.evidence_links)
            if _support_ids_consistent(claim.citations, partial_links):
                return ScientificClaim(
                    text=claim.text,
                    status=ClaimStatus.PARTIALLY_SUPPORTED,
                    kind=target_kind,
                    original_kind=claim.original_kind,
                    citations=claim.citations,
                    evidence_links=partial_links,
                    contradicts=claim.contradicts,
                    reason=reason,
                    is_heuristic_assessment=True,
                )
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                kind=non_fact_kind,
                original_kind=claim.original_kind,
                citations=(),
                evidence_links=_strip_supporting_links(
                    claim.evidence_links, contradicts=claim.contradicts
                ),
                contradicts=claim.contradicts,
                reason=reason,
                is_heuristic_assessment=True,
            )
        if not _support_ids_consistent(claim.citations, claim.evidence_links):
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                kind=non_fact_kind,
                original_kind=claim.original_kind,
                citations=(),
                evidence_links=_strip_supporting_links(
                    claim.evidence_links, contradicts=claim.contradicts
                ),
                contradicts=claim.contradicts,
                reason=reason,
                is_heuristic_assessment=True,
            )
        return claim

    if (
        claim.status in (ClaimStatus.UNSUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE)
        and (claim.kind is ClaimKind.SOURCE_BACKED_FACT or bool(claim.citations))
    ):
        return ScientificClaim(
            text=claim.text,
            status=claim.status,
            kind=non_fact_kind,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=reason,
            is_heuristic_assessment=True,
        )

    if claim.kind is ClaimKind.SOURCE_BACKED_FACT:
        if claim.status is ClaimStatus.CONTRADICTED and not claim.contradicts:
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                kind=non_fact_kind,
                original_kind=claim.original_kind,
                citations=(),
                evidence_links=_strip_supporting_links(
                    claim.evidence_links, contradicts=claim.contradicts
                ),
                contradicts=(),
                reason=reason,
                is_heuristic_assessment=True,
            )
        return ScientificClaim(
            text=claim.text,
            status=claim.status,
            kind=target_kind,
            original_kind=claim.original_kind,
            citations=claim.citations,
            evidence_links=_normalize_claim_links_for_partial(claim.evidence_links),
            contradicts=claim.contradicts,
            reason=reason,
            is_heuristic_assessment=True,
        )

    return claim


def _enforce_assessed_claim_invariants(claim: ScientificClaim) -> ScientificClaim:
    """Defense-in-depth normalization for non-forecast claims from custom verifiers."""
    orig_upper = claim.original_kind.strip().upper()
    target_kind = _aligned_non_fact_kind_for_original(orig_upper)
    non_fact_kind = _non_fact_kind_for_original(orig_upper)

    if (
        orig_upper == ClaimKind.MISSING_DATA.value
        or claim.kind is ClaimKind.MISSING_DATA
    ) and claim.status in (
        ClaimStatus.SUPPORTED,
        ClaimStatus.PARTIALLY_SUPPORTED,
    ):
        missing_note = "Missing-data claim cannot be classified as supported."
        reason = (
            claim.reason
            if missing_note in claim.reason
            else (f"{claim.reason} {missing_note}".strip() if claim.reason else missing_note)
        )
        return ScientificClaim(
            text=claim.text,
            status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            kind=ClaimKind.MISSING_DATA,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=reason,
            is_heuristic_assessment=True,
        )

    if claim.status is ClaimStatus.SUPPORTED:
        if (
            orig_upper == ClaimKind.SOURCE_BACKED_FACT.value
            and claim.kind is ClaimKind.SOURCE_BACKED_FACT
            and _support_ids_consistent(claim.citations, claim.evidence_links)
        ):
            return claim
        partial_links = _normalize_claim_links_for_partial(claim.evidence_links)
        if _support_ids_consistent(claim.citations, partial_links):
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.PARTIALLY_SUPPORTED,
                kind=target_kind,
                original_kind=claim.original_kind,
                citations=claim.citations,
                evidence_links=partial_links,
                contradicts=claim.contradicts,
                reason=claim.reason,
                is_heuristic_assessment=True,
            )
        return ScientificClaim(
            text=claim.text,
            status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            kind=non_fact_kind,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=claim.reason,
            is_heuristic_assessment=True,
        )

    if claim.status is ClaimStatus.PARTIALLY_SUPPORTED:
        if (
            claim.kind is ClaimKind.UNVERIFIED_HYPOTHESIS
            or not _support_ids_consistent(claim.citations, claim.evidence_links)
        ):
            partial_links = _normalize_claim_links_for_partial(claim.evidence_links)
            if _support_ids_consistent(claim.citations, partial_links):
                return ScientificClaim(
                    text=claim.text,
                    status=ClaimStatus.PARTIALLY_SUPPORTED,
                    kind=target_kind,
                    original_kind=claim.original_kind,
                    citations=claim.citations,
                    evidence_links=partial_links,
                    contradicts=claim.contradicts,
                    reason=claim.reason,
                    is_heuristic_assessment=True,
                )
            return ScientificClaim(
                text=claim.text,
                status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                kind=non_fact_kind,
                original_kind=claim.original_kind,
                citations=(),
                evidence_links=_strip_supporting_links(
                    claim.evidence_links, contradicts=claim.contradicts
                ),
                contradicts=claim.contradicts,
                reason=claim.reason,
                is_heuristic_assessment=True,
            )
        return claim

    if (
        claim.status in (ClaimStatus.UNSUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE)
        and (claim.kind is ClaimKind.SOURCE_BACKED_FACT or bool(claim.citations))
    ):
        return ScientificClaim(
            text=claim.text,
            status=claim.status,
            kind=non_fact_kind,
            original_kind=claim.original_kind,
            citations=(),
            evidence_links=_strip_supporting_links(
                claim.evidence_links, contradicts=claim.contradicts
            ),
            contradicts=claim.contradicts,
            reason=claim.reason,
            is_heuristic_assessment=True,
        )

    return claim


def _verify_privacy_and_provenance(
    claim: ScientificClaim,
    evidence_by_id: Mapping[str, EvidenceDescriptor],
) -> None:
    """Defense-in-depth check ensuring provenance and privacy were not altered."""
    if not claim.is_heuristic_assessment:
        raise ValidationError("ScientificClaim must preserve is_heuristic_assessment=True")
    for cit in claim.citations:
        if cit not in evidence_by_id:
            raise ValidationError(f"Claim references unknown citation ID: {cit!r}")
    for link in claim.evidence_links:
        ev = evidence_by_id.get(link.evidence_id)
        if ev is None:
            raise ValidationError(
                f"Claim references unknown EvidenceDescriptor ID: {link.evidence_id!r}"
            )
        if not isinstance(link.privacy, PrivacyLevel) or link.privacy is not ev.privacy:
            raise ValidationError(
                f"Privacy mismatch for evidence {ev.id!r}: {link.privacy} != {ev.privacy}"
            )
        if (
            link.document_id != ev.document_id
            or link.chunk_id != ev.chunk_id
            or link.source_identity != ev.source_identity
            or link.provenance != ev.provenance
            or link.content_hash != ev.content_hash
        ):
            raise ValidationError(
                f"Provenance or content hash mismatch for evidence {ev.id!r}"
            )


def _dedupe_preserve_order(items: Iterable[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return tuple(ordered)


class ScientificValidator:
    """Deterministic offline aggregator enforcing M2.4 scientific integrity rules.

    Abstention policy:
    - Abstains when zero draft claims are supplied.
    - Abstains when zero candidate evidence descriptors are supplied.
    - Abstains whenever any claim is ``CONTRADICTED``.
    - Abstains when zero claims are ``SUPPORTED`` or ``PARTIALLY_SUPPORTED``.
    - Optionally abstains when any claim is ``UNSUPPORTED`` or
      ``INSUFFICIENT_EVIDENCE`` if ``abstain_on_any_unsupported=True``; by
      default, mixed supported and unsupported batches remain visibly itemized
      without discarding unsupported claims and include an explicit limitation.
    """

    def __init__(
        self,
        *,
        verifier: EvidenceSupportVerifier | None = None,
        abstain_on_any_unsupported: bool = False,
    ) -> None:
        if verifier is None:
            resolved_verifier = EvidenceSupportVerifier()
        elif isinstance(verifier, EvidenceSupportVerifier):
            resolved_verifier = verifier
        else:
            raise ValidationError(
                f"verifier must be EvidenceSupportVerifier or None, got {type(verifier).__name__}"
            )
        if not isinstance(abstain_on_any_unsupported, bool):
            raise ValidationError("abstain_on_any_unsupported must be a bool")
        self.verifier = resolved_verifier
        self.abstain_on_any_unsupported = abstain_on_any_unsupported

    def validate(
        self,
        drafts: Sequence[DraftClaim],
        evidence: Sequence[EvidenceDescriptor],
        *,
        is_forecast: bool = False,
        extra_limitations: Sequence[str] = (),
    ) -> ValidationResult:
        """Verify ``drafts`` against ``evidence`` and return a ``ValidationResult``."""
        if not isinstance(is_forecast, bool):
            raise ValidationError(
                f"is_forecast must be a bool, got {type(is_forecast).__name__}"
            )
        if isinstance(extra_limitations, (str, bytes, Mapping)) or not isinstance(
            extra_limitations, Sequence
        ):
            raise ValidationError(
                "extra_limitations must be a sequence of non-blank strings"
            )
        validated_extra_limits: list[str] = []
        for lim in extra_limitations:
            if not isinstance(lim, str) or not lim.strip():
                raise ValidationError(
                    "extra_limitations entries must be non-blank strings"
                )
            validated_extra_limits.append(lim)

        if isinstance(drafts, (str, bytes, Mapping)) or not isinstance(drafts, Iterable):
            raise ValidationError(
                f"drafts must be a sequence of DraftClaim, got {type(drafts).__name__}"
            )
        if isinstance(evidence, (str, bytes, Mapping)) or not isinstance(
            evidence, Iterable
        ):
            raise ValidationError(
                "evidence must be a sequence of EvidenceDescriptor, "
                f"got {type(evidence).__name__}"
            )
        drafts_seq = tuple(drafts)
        evidence_seq = tuple(evidence)

        if type(self.verifier).verify_claims is EvidenceSupportVerifier.verify_claims:
            assessed_raw, evidence_ir_by_id, verifier_unresolved_qty = (
                self.verifier._verify_claims_with_ir(drafts_seq, evidence_seq)
            )
        else:
            for draft in drafts_seq:
                if not isinstance(draft, DraftClaim):
                    raise ValidationError(
                        f"draft must be a DraftClaim, got {type(draft).__name__}"
                    )
                if not isinstance(draft.text, str) or not draft.text.strip():
                    raise ValidationError("DraftClaim.text must be a non-blank str")
                if not isinstance(draft.kind, str) or not draft.kind.strip():
                    raise ValidationError("DraftClaim.kind must be a non-blank str")
            seen_evidence: dict[str, EvidenceDescriptor] = {}
            for item in evidence_seq:
                if not isinstance(item, EvidenceDescriptor):
                    raise ValidationError(
                        f"All evidence items must be EvidenceDescriptor, got {type(item).__name__}"
                    )
                if not isinstance(item.privacy, PrivacyLevel):
                    raise ValidationError(
                        f"Invalid privacy classification on evidence {item.id}"
                    )
                existing = seen_evidence.get(item.id)
                if existing is not None:
                    if existing.content_hash != item.content_hash:
                        raise ValidationError(
                            f"Conflicting content_hash for evidence_id {item.id}"
                        )
                    if (
                        existing.privacy is not item.privacy
                        or existing.provenance != item.provenance
                        or dict(existing.metadata) != dict(item.metadata)
                    ):
                        raise ValidationError(
                            f"Conflicting metadata, privacy, or provenance for evidence_id {item.id}"
                        )
                else:
                    seen_evidence[item.id] = item
            raw_verified = self.verifier.verify_claims(drafts_seq, evidence_seq)
            if isinstance(raw_verified, (str, bytes, Mapping)) or not isinstance(
                raw_verified, Iterable
            ):
                raise ValidationError(
                    "verifier.verify_claims must return a sequence of ScientificClaim"
                )
            assessed_raw = tuple(raw_verified)
            if len(assessed_raw) != len(drafts_seq):
                raise ValidationError(
                    "verifier.verify_claims returned mismatched claim count: "
                    f"expected {len(drafts_seq)}, got {len(assessed_raw)}"
                )
            for item_claim in assessed_raw:
                if not isinstance(item_claim, ScientificClaim):
                    raise ValidationError(
                        "verifier.verify_claims entries must be ScientificClaim, "
                        f"got {type(item_claim).__name__}"
                    )
            evidence_ir_by_id = None
            verifier_unresolved_qty = False
        evidence_by_id = {ev.id: ev for ev in evidence_seq}
        evidence_is_forecast = _is_forecast_evidence(evidence_seq)
        any_forecast = is_forecast or evidence_is_forecast

        normalized_claims: list[ScientificClaim] = []
        for draft, assessed in zip(drafts_seq, assessed_raw, strict=True):
            _verify_privacy_and_provenance(assessed, evidence_by_id)
            claim = assessed
            draft_forecast = _is_forecast_draft(draft)
            if draft_forecast:
                any_forecast = True
            if is_forecast or evidence_is_forecast or draft_forecast:
                claim = _demote_forecast_claim(claim)
            else:
                claim = _enforce_assessed_claim_invariants(claim)
            _verify_privacy_and_provenance(claim, evidence_by_id)
            normalized_claims.append(claim)

        claims_tuple = tuple(normalized_claims)
        supported_count = sum(
            1 for c in claims_tuple if c.status is ClaimStatus.SUPPORTED
        )
        partial_count = sum(
            1 for c in claims_tuple if c.status is ClaimStatus.PARTIALLY_SUPPORTED
        )
        contradicted_count = sum(
            1 for c in claims_tuple if c.status is ClaimStatus.CONTRADICTED
        )
        unsupported_count = sum(
            1 for c in claims_tuple if c.status is ClaimStatus.UNSUPPORTED
        )
        insufficient_count = sum(
            1 for c in claims_tuple if c.status is ClaimStatus.INSUFFICIENT_EVIDENCE
        )

        # Only citations backing supported/partial claims belong in verified_evidence_ids;
        # contradiction references remain isolated in ValidationResult.contradictions.
        verified_evidence_ids = _dedupe_preserve_order(
            cit for claim in claims_tuple for cit in claim.citations
        )
        contradictions = _dedupe_preserve_order(
            ref for claim in claims_tuple for ref in claim.contradicts
        )

        abstained, abstention_reason = self._evaluate_abstention(
            claim_count=len(claims_tuple),
            evidence_count=len(evidence_seq),
            supported_count=supported_count,
            partial_count=partial_count,
            contradicted_count=contradicted_count,
            unsupported_count=unsupported_count,
            insufficient_count=insufficient_count,
        )

        if evidence_ir_by_id is not None:
            pair_conflicts = find_ir_pair_conflicts(
                list(evidence_ir_by_id.values()),
                rel_tolerance=self.verifier.numeric_rel_tolerance,
            )
            has_unresolved_qty = verifier_unresolved_qty or any(
                "unrecognized or missing unit" in c.reason.lower() for c in claims_tuple
            )
        else:
            pair_conflicts = find_evidence_pair_conflicts(
                evidence_seq,
                rel_tolerance=self.verifier.numeric_rel_tolerance,
            )
            has_unresolved_qty = any(
                has_unresolved_quantity(d.text) for d in drafts_seq
            ) or any(
                "unrecognized or missing unit" in c.reason.lower() for c in claims_tuple
            )
        has_provenance_gap = any(not ev.provenance.strip() for ev in evidence_seq)

        limitations_list: list[str] = [DEFAULT_HEURISTIC_LIMITATION]
        if not evidence_seq:
            limitations_list.append(EMPTY_EVIDENCE_LIMITATION)
        if has_provenance_gap:
            limitations_list.append(PROVENANCE_GAP_LIMITATION)
        if has_unresolved_qty:
            limitations_list.append(UNRESOLVED_QUANTITY_LIMITATION)
        if pair_conflicts:
            limitations_list.append(SOURCE_CONFLICT_LIMITATION)
        if any_forecast:
            limitations_list.append(FORECAST_LIMITATION)
        if contradicted_count > 0:
            limitations_list.append(CONTRADICTION_LIMITATION)
        if partial_count > 0:
            limitations_list.append(PARTIAL_CLAIM_LIMITATION)
        if (unsupported_count + insufficient_count) > 0:
            limitations_list.append(UNSUPPORTED_CLAIM_LIMITATION)
        limitations_list.extend(validated_extra_limits)

        return ValidationResult(
            claims=claims_tuple,
            abstained=abstained,
            abstention_reason=abstention_reason,
            verified_evidence_ids=verified_evidence_ids,
            contradictions=contradictions,
            limitations=_dedupe_preserve_order(limitations_list),
            is_forecast=any_forecast,
            supported_count=supported_count,
            partial_count=partial_count,
            contradicted_count=contradicted_count,
            unsupported_count=unsupported_count,
            insufficient_count=insufficient_count,
        )

    def _evaluate_abstention(
        self,
        *,
        claim_count: int,
        evidence_count: int,
        supported_count: int,
        partial_count: int,
        contradicted_count: int,
        unsupported_count: int,
        insufficient_count: int,
    ) -> tuple[bool, str | None]:
        if claim_count == 0:
            return (
                True,
                "Abstaining because no draft claims were supplied for validation.",
            )
        if evidence_count == 0:
            return (
                True,
                "Abstaining because no candidate evidence descriptors were provided to ground claims.",
            )
        if contradicted_count > 0:
            return (
                True,
                f"Abstaining from an unqualified answer because {contradicted_count} claim(s) conflict with retrieved evidence.",
            )
        if (supported_count + partial_count) == 0:
            return (
                True,
                "Abstaining because zero claims are supported or partially supported by retrieved evidence.",
            )
        if self.abstain_on_any_unsupported and (unsupported_count + insufficient_count) > 0:
            return (
                True,
                f"Abstaining under strict policy because {unsupported_count + insufficient_count} claim(s) lack verified support.",
            )
        return (False, None)

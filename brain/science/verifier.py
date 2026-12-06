"""Offline deterministic evidence support verifier integrated with M2.4.11 IR pipeline.

Evaluates unvalidated ``DraftClaim`` items against supplied candidate
``EvidenceDescriptor`` records via structured claim/evidence decomposition
and clause-level alignment, returning immutable M2.4.1 ``ScientificClaim``
assessments.

Design guarantees:
- Deterministic and offline (no network calls, no model downloads).
- Lexical cosine overlap is purely diagnostic, never standalone proof of support.
- Optional veto-only NLI hook (``nli``) may downgrade a candidate match, never
  promote across deterministic failures.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence

from ..core.contracts import PrivacyLevel
from ..core.errors import ValidationError
from ..models.result import DraftClaim, EvidenceDescriptor
from .alignment import align_claim_to_evidence, find_ir_pair_conflicts
from .claims import ClaimEvidence, ClaimKind, ClaimStatus, ScientificClaim
from .decompose import decompose_claim, decompose_evidence
from .ir import EvidenceIR, NLIAdjudicatorProtocol, NLILabel, NLIVerdict
from .measurements import extract_measurements


def has_unresolved_quantity(text: str) -> bool:
    """Return True when ``text`` contains a measurement missing or unrecognized unit."""
    return any(not m.unit_resolved for m in extract_measurements(text))


def find_evidence_pair_conflicts(
    evidence: Sequence[EvidenceDescriptor],
    *,
    rel_tolerance: float = 1e-4,
) -> tuple[tuple[str, str], ...]:
    """Identify pairs of distinct evidence items that conflict with one another."""
    ir_items = [decompose_evidence(item) for item in evidence]
    return find_ir_pair_conflicts(ir_items, rel_tolerance=rel_tolerance)


def _to_claim_evidence(
    descriptor: EvidenceDescriptor,
    *,
    support_role: str,
    overlap_score: float,
) -> ClaimEvidence:
    return ClaimEvidence(
        evidence_id=descriptor.id,
        document_id=descriptor.document_id,
        chunk_id=descriptor.chunk_id,
        source_identity=descriptor.source_identity,
        provenance=descriptor.provenance,
        content_hash=descriptor.content_hash,
        privacy=descriptor.privacy,
        support_role=support_role,  # type: ignore[arg-type]
        overlap_score=overlap_score,
    )


def _demoted_non_fact_kind(original_kind: str) -> ClaimKind:
    upper = original_kind.strip().upper()
    if upper == ClaimKind.MODEL_INTERPRETATION.value:
        return ClaimKind.MODEL_INTERPRETATION
    if upper == ClaimKind.INFERENCE.value:
        return ClaimKind.INFERENCE
    if upper == ClaimKind.MISSING_DATA.value:
        return ClaimKind.MISSING_DATA
    return ClaimKind.UNVERIFIED_HYPOTHESIS


def _resolved_kind_for_aligned_claim(original_kind: str) -> ClaimKind:
    """Resolve any declared or custom non-fact DraftClaim.kind to a valid aligned ClaimKind."""
    upper = original_kind.strip().upper()
    if upper == ClaimKind.MODEL_INTERPRETATION.value:
        return ClaimKind.MODEL_INTERPRETATION
    if upper == ClaimKind.INFERENCE.value:
        return ClaimKind.INFERENCE
    if upper == ClaimKind.MISSING_DATA.value:
        return ClaimKind.MISSING_DATA
    return ClaimKind.MODEL_INTERPRETATION


class EvidenceSupportVerifier:
    """Deterministic offline verifier checking ``DraftClaim`` support against evidence.

    Input:
    - ``draft`` / ``drafts``: ``DraftClaim`` instances emitted by a model adapter.
    - ``evidence``: retrieved ``EvidenceDescriptor`` records.

    Output:
    - M2.4.1 ``ScientificClaim`` contracts preserving original text/kind and exact
      provenance links, never fabricating citation IDs.
    """

    def __init__(
        self,
        *,
        support_threshold: float = 0.45,
        partial_threshold: float = 0.15,
        numeric_rel_tolerance: float = 1e-4,
        nli: NLIAdjudicatorProtocol | None = None,
    ) -> None:
        if (
            isinstance(partial_threshold, bool)
            or not isinstance(partial_threshold, (int, float))
            or not math.isfinite(partial_threshold)
            or partial_threshold <= 0.0
            or partial_threshold > 1.0
        ):
            raise ValidationError(
                f"partial_threshold must be finite in (0.0, 1.0], got {partial_threshold!r}"
            )
        if (
            isinstance(support_threshold, bool)
            or not isinstance(support_threshold, (int, float))
            or not math.isfinite(support_threshold)
            or support_threshold < partial_threshold
            or support_threshold > 1.0
        ):
            raise ValidationError(
                "support_threshold must be finite in [partial_threshold, 1.0]"
            )
        if (
            isinstance(numeric_rel_tolerance, bool)
            or not isinstance(numeric_rel_tolerance, (int, float))
            or not math.isfinite(numeric_rel_tolerance)
            or numeric_rel_tolerance < 0.0
        ):
            raise ValidationError(
                f"numeric_rel_tolerance must be finite >= 0.0, got {numeric_rel_tolerance!r}"
            )
        if nli is not None and not isinstance(nli, NLIAdjudicatorProtocol):
            raise ValidationError(
                f"nli must implement NLIAdjudicatorProtocol or be None, got {type(nli).__name__}"
            )
        self.support_threshold = float(support_threshold)
        self.partial_threshold = float(partial_threshold)
        self.numeric_rel_tolerance = float(numeric_rel_tolerance)
        self.nli = nli

    def _verify_claims_with_ir(
        self,
        drafts: Sequence[DraftClaim],
        evidence: Sequence[EvidenceDescriptor],
    ) -> tuple[tuple[ScientificClaim, ...], dict[str, EvidenceIR], bool]:
        """Verify drafts and also return indexed ``EvidenceIR`` and unresolved-quantity flag."""
        if isinstance(drafts, (str, bytes, Mapping)) or not isinstance(drafts, Iterable):
            raise ValidationError(
                f"drafts must be a sequence of DraftClaim, got {type(drafts).__name__}"
            )
        evidence_by_id, evidence_ir_by_id = self._index_evidence(evidence)
        assessed: list[ScientificClaim] = []
        any_unresolved = False
        for draft in drafts:
            claim, unresolved = self._verify_single_with_report(
                draft, evidence_by_id, evidence_ir_by_id
            )
            assessed.append(claim)
            if unresolved:
                any_unresolved = True
        return (tuple(assessed), evidence_ir_by_id, any_unresolved)

    def verify_claims(
        self,
        drafts: Sequence[DraftClaim],
        evidence: Sequence[EvidenceDescriptor],
    ) -> tuple[ScientificClaim, ...]:
        """Verify a sequence of ``DraftClaim`` items against candidate ``evidence``."""
        assessed, _, _ = self._verify_claims_with_ir(drafts, evidence)
        return assessed

    def verify_claim(
        self,
        draft: DraftClaim,
        evidence: Sequence[EvidenceDescriptor],
    ) -> ScientificClaim:
        """Verify one ``DraftClaim`` against candidate ``evidence``."""
        evidence_by_id, evidence_ir_by_id = self._index_evidence(evidence)
        claim, _ = self._verify_single_with_report(draft, evidence_by_id, evidence_ir_by_id)
        return claim

    @staticmethod
    def _index_evidence(
        evidence: Sequence[EvidenceDescriptor],
    ) -> tuple[dict[str, EvidenceDescriptor], dict[str, EvidenceIR]]:
        if isinstance(evidence, (str, bytes, Mapping)) or not isinstance(
            evidence, Iterable
        ):
            raise ValidationError(
                f"evidence must be a sequence of EvidenceDescriptor, got {type(evidence).__name__}"
            )
        by_id: dict[str, EvidenceDescriptor] = {}
        ir_by_id: dict[str, EvidenceIR] = {}
        for item in evidence:
            if not isinstance(item, EvidenceDescriptor):
                raise ValidationError(
                    f"All evidence items must be EvidenceDescriptor, got {type(item).__name__}"
                )
            if not isinstance(item.privacy, PrivacyLevel):
                raise ValidationError(
                    f"Invalid privacy classification on evidence {item.id}"
                )
            existing = by_id.get(item.id)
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
                by_id[item.id] = item
                ir_by_id[item.id] = decompose_evidence(item)
        return by_id, ir_by_id

    def _verify_single(
        self,
        draft: DraftClaim,
        evidence_by_id: dict[str, EvidenceDescriptor],
        evidence_ir_by_id: dict[str, EvidenceIR],
    ) -> ScientificClaim:
        claim, _ = self._verify_single_with_report(draft, evidence_by_id, evidence_ir_by_id)
        return claim

    def _verify_single_with_report(
        self,
        draft: DraftClaim,
        evidence_by_id: dict[str, EvidenceDescriptor],
        evidence_ir_by_id: dict[str, EvidenceIR],
    ) -> tuple[ScientificClaim, bool]:
        if not isinstance(draft, DraftClaim):
            raise ValidationError(
                f"draft must be a DraftClaim, got {type(draft).__name__}"
            )
        if not isinstance(draft.text, str) or not draft.text.strip():
            raise ValidationError("DraftClaim.text must be a non-blank str")
        if not isinstance(draft.kind, str) or not draft.kind.strip():
            raise ValidationError("DraftClaim.kind must be a non-blank str")

        orig_kind = draft.kind.strip()
        orig_upper = orig_kind.upper()
        non_fact_kind = _demoted_non_fact_kind(orig_kind)
        aligned_kind = _resolved_kind_for_aligned_claim(orig_kind)

        claim_ir = decompose_claim(draft)
        report = align_claim_to_evidence(
            claim_ir,
            evidence_ir_by_id,
            support_threshold=self.support_threshold,
            partial_threshold=self.partial_threshold,
            rel_tolerance=self.numeric_rel_tolerance,
        )

        has_unresolved_draft = any(
            not m.unit_resolved for cl in claim_ir.clauses for m in cl.measurements
        ) or any(not m.unit_resolved for m in claim_ir.structured_measurements) or report.has_unresolved_quantity

        status = report.recommended_status
        clamped_missing_reason: str | None = None
        if orig_upper == ClaimKind.MISSING_DATA.value and status in (
            ClaimStatus.SUPPORTED,
            ClaimStatus.PARTIALLY_SUPPORTED,
        ):
            status = ClaimStatus.INSUFFICIENT_EVIDENCE
            clamped_missing_reason = (
                "Missing-data claim kind cannot be marked supported or partially supported."
            )

        # Optional future NLI adjudicator can ONLY veto or downgrade deterministically eligible claims.
        if (
            self.nli is not None
            and status in (ClaimStatus.SUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED)
            and draft.citation is not None
            and draft.citation in evidence_by_id
        ):
            cited_desc = evidence_by_id[draft.citation]
            verdict = self.nli.assess_pair(draft.text, cited_desc.evidence_text)
            if not isinstance(verdict, NLIVerdict):
                raise ValidationError(
                    f"NLI adjudicator must return NLIVerdict, got {type(verdict).__name__}"
                )
            if verdict.label is NLILabel.CONTRADICTION and verdict.confidence >= 0.5:
                return (
                    ScientificClaim(
                        text=draft.text,
                        status=ClaimStatus.CONTRADICTED,
                        kind=non_fact_kind,
                        original_kind=orig_kind,
                        evidence_links=(
                            _to_claim_evidence(
                                cited_desc,
                                support_role="contradicting",
                                overlap_score=report.overlap_score,
                            ),
                        ),
                        contradicts=tuple(dict.fromkeys([*draft.contradicts, cited_desc.id])),
                        reason="NLI adjudicator vetoed claim due to detected semantic contradiction.",
                    ),
                    has_unresolved_draft,
                )
            if verdict.label is NLILabel.NEUTRAL:
                return (
                    ScientificClaim(
                        text=draft.text,
                        status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                        kind=non_fact_kind,
                        original_kind=orig_kind,
                        reason="NLI adjudicator vetoed support: entailment not established.",
                    ),
                    has_unresolved_draft,
                )

        if status is ClaimStatus.CONTRADICTED:
            contra_ids = tuple(dict.fromkeys(report.contradicting_evidence_ids))
            contra_links = tuple(
                _to_claim_evidence(
                    evidence_by_id[eid],
                    support_role="contradicting",
                    overlap_score=report.overlap_score,
                )
                for eid in contra_ids
                if eid in evidence_by_id
            )
            reason = (
                "; ".join(report.contradiction_reasons)
                or "Explicit numeric or polarity conflict detected against evidence."
            )
            return (
                ScientificClaim(
                    text=draft.text,
                    status=ClaimStatus.CONTRADICTED,
                    kind=non_fact_kind,
                    original_kind=orig_kind,
                    evidence_links=contra_links,
                    contradicts=contra_ids,
                    reason=reason,
                ),
                has_unresolved_draft,
            )

        if status is ClaimStatus.UNSUPPORTED:
            reason = "; ".join(report.unsupported_reasons) or (
                "Claim lacks a verified citation in retrieved evidence."
            )
            return (
                ScientificClaim(
                    text=draft.text,
                    status=ClaimStatus.UNSUPPORTED,
                    kind=non_fact_kind,
                    original_kind=orig_kind,
                    reason=reason,
                ),
                has_unresolved_draft,
            )

        if status is ClaimStatus.INSUFFICIENT_EVIDENCE:
            reasons = report.insufficiency_reasons or report.unsupported_reasons
            if clamped_missing_reason and clamped_missing_reason not in reasons:
                reasons = (*reasons, clamped_missing_reason)
            reason = "; ".join(reasons) or "Cited evidence does not establish the claim."
            kind_out = (
                ClaimKind.MISSING_DATA
                if orig_upper == ClaimKind.MISSING_DATA.value
                else non_fact_kind
            )
            return (
                ScientificClaim(
                    text=draft.text,
                    status=ClaimStatus.INSUFFICIENT_EVIDENCE,
                    kind=kind_out,
                    original_kind=orig_kind,
                    reason=reason,
                ),
                has_unresolved_draft,
            )

        assert draft.citation is not None and draft.citation in evidence_by_id
        cited_ev = evidence_by_id[draft.citation]
        matched_ids = tuple(
            dict.fromkeys(
                [cited_ev.id, *[eid for eid in report.supporting_evidence_ids if eid in evidence_by_id]]
            )
        )

        if (
            status is ClaimStatus.SUPPORTED
            and orig_upper == ClaimKind.SOURCE_BACKED_FACT.value
        ):
            links = tuple(
                _to_claim_evidence(
                    evidence_by_id[eid],
                    support_role="supporting",
                    overlap_score=report.overlap_score,
                )
                for eid in matched_ids
            )
            return (
                ScientificClaim(
                    text=draft.text,
                    status=ClaimStatus.SUPPORTED,
                    kind=ClaimKind.SOURCE_BACKED_FACT,
                    original_kind=orig_kind,
                    citations=matched_ids,
                    evidence_links=links,
                    reason="Deterministic IR structural alignment confirmed against cited evidence (heuristic).",
                ),
                has_unresolved_draft,
            )

        target_kind = (
            ClaimKind.SOURCE_BACKED_FACT
            if orig_upper == ClaimKind.SOURCE_BACKED_FACT.value
            else aligned_kind
        )
        reason = "; ".join(report.insufficiency_reasons) or (
            "Partial overlap or interpretive claim grounded in cited evidence."
        )
        links = tuple(
            _to_claim_evidence(
                evidence_by_id[eid],
                support_role="partial",
                overlap_score=report.overlap_score,
            )
            for eid in matched_ids
        )
        return (
            ScientificClaim(
                text=draft.text,
                status=ClaimStatus.PARTIALLY_SUPPORTED,
                kind=target_kind,
                original_kind=orig_kind,
                citations=matched_ids,
                evidence_links=links,
                reason=reason,
            ),
            has_unresolved_draft,
        )

"""Offline tests for M2.4.1 scientific claim and validation contracts."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError as PydanticValidationError

from brain.core.config import BrainSettings
from brain.core.contracts import (
    Capability,
    PrivacyLevel,
    QueryContext,
    QueryRequest,
    to_json_value,
)
from brain.core.errors import ValidationError as BrainValidationError
from brain.core.orchestrator import QueryResult, ScientificBrain
from brain.core.router import CapabilityRouter
from brain.knowledge import GroundedRetriever
from brain.models.adapters.echo import EchoAdapter
from brain.models.document import Document
from brain.models.registry import ModelRegistry
from brain.models.result import (
    DraftClaim,
    EvidenceDescriptor,
    ModelRequest,
    ModelResponse,
)
from brain.science import (
    DEFAULT_HEURISTIC_LIMITATION,
    ClaimEvidence,
    ClaimKind,
    ClaimStatus,
    ScientificClaim,
    ScientificValidator,
    ValidationResult,
)
from brain.science.decompose import decompose_claim, decompose_evidence
from brain.science.ir import (
    AlignmentReport,
    ClaimIR,
    ClauseIR,
    EntityRef,
    EpistemicStatus,
    EvidenceIR,
    MeasurementIR,
    NLILabel,
    NLIVerdict,
    Polarity,
    QuantifierScope,
    RelationIR,
    VoiceRole,
)
from brain.science.measurements import (
    extract_measurements,
    measurements_conflict,
    measurements_match,
    parse_structured_quantity,
)
from brain.science.validator import (
    CONTRADICTION_LIMITATION,
    EMPTY_EVIDENCE_LIMITATION,
    FORECAST_LIMITATION,
    PARTIAL_CLAIM_LIMITATION,
    PROVENANCE_GAP_LIMITATION,
    SOURCE_CONFLICT_LIMITATION,
    UNRESOLVED_QUANTITY_LIMITATION,
    UNSUPPORTED_CLAIM_LIMITATION,
)
from brain.science.verifier import EvidenceSupportVerifier


def _make_evidence_link(
    evidence_id: str = "ev-1",
    *,
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL,
    support_role: str = "supporting",
    overlap_score: float = 0.85,
) -> ClaimEvidence:
    return ClaimEvidence(
        evidence_id=evidence_id,
        document_id="doc-1",
        chunk_id="chunk-1",
        source_identity="missions/neo/eros.md",
        provenance="JPL SBDB v1.3",
        content_hash="a" * 64,
        privacy=privacy,
        support_role=support_role,  # type: ignore[arg-type]
        overlap_score=overlap_score,
    )


class TestEnumsAndClaimEvidence:
    @pytest.mark.offline
    def test_enum_values_and_serialization(self):
        assert [s.value for s in ClaimStatus] == [
            "supported",
            "partially_supported",
            "contradicted",
            "insufficient_evidence",
            "unsupported",
        ]
        assert [k.value for k in ClaimKind] == [
            "SOURCE_BACKED_FACT",
            "MODEL_INTERPRETATION",
            "INFERENCE",
            "UNVERIFIED_HYPOTHESIS",
            "MISSING_DATA",
        ]
        assert to_json_value(ClaimStatus.SUPPORTED) == "supported"
        assert to_json_value(ClaimKind.MODEL_INTERPRETATION) == "MODEL_INTERPRETATION"

    @pytest.mark.offline
    def test_claim_evidence_frozen_extra_forbid_and_privacy(self):
        ev = _make_evidence_link(privacy=PrivacyLevel.RESTRICTED)
        assert ev.privacy is PrivacyLevel.RESTRICTED
        assert ev.overlap_score == 0.85

        with pytest.raises(PydanticValidationError):
            ev.overlap_score = 0.1  # type: ignore[misc]
        with pytest.raises(PydanticValidationError):
            ClaimEvidence(
                evidence_id="ev-1",
                document_id="doc-1",
                chunk_id="chunk-1",
                source_identity="src.md",
                content_hash="b" * 64,
                support_role="supporting",
                overlap_score=0.5,
                extra_field="bad",  # type: ignore[call-arg]
            )

    @pytest.mark.offline
    def test_claim_evidence_rejects_blank_and_invalid_inputs(self):
        with pytest.raises(BrainValidationError):
            _make_evidence_link(evidence_id="   ")
        with pytest.raises(BrainValidationError):
            _make_evidence_link(overlap_score=1.5)
        with pytest.raises(BrainValidationError):
            _make_evidence_link(overlap_score=-0.1)
        with pytest.raises(BrainValidationError):
            _make_evidence_link(overlap_score=True)  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            _make_evidence_link(overlap_score=float("nan"))
        with pytest.raises(BrainValidationError):
            ClaimEvidence(
                evidence_id="ev-1",
                document_id="doc-1",
                chunk_id="chunk-1",
                source_identity="src.md",
                content_hash="a" * 64,
                privacy="secret",  # type: ignore[arg-type]
                support_role="supporting",
                overlap_score=0.5,
            )


class TestScientificClaim:
    @pytest.mark.offline
    def test_supported_claim_preserves_evidence_and_heuristic_flag(self):
        link = _make_evidence_link("ev-1", privacy=PrivacyLevel.SENSITIVE)
        claim = ScientificClaim(
            text="Asteroid 433 Eros has eccentricity 0.2229.",
            status=ClaimStatus.SUPPORTED,
            kind=ClaimKind.SOURCE_BACKED_FACT,
            original_kind="SOURCE_BACKED_FACT",
            citations=("ev-1",),
            evidence_links=(link,),
            reason="Direct lexical and numeric alignment with JPL SBDB excerpt.",
        )
        assert claim.is_heuristic_assessment is True
        assert claim.citations == ("ev-1",)
        assert claim.evidence_links[0].privacy is PrivacyLevel.SENSITIVE
        assert claim.evidence_links[0].provenance == "JPL SBDB v1.3"

        with pytest.raises(PydanticValidationError):
            claim.text = "mutated"  # type: ignore[misc]
        with pytest.raises(PydanticValidationError):
            ScientificClaim(
                text="ok",
                status=ClaimStatus.UNSUPPORTED,
                kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
                original_kind="SOURCE_BACKED_FACT",
                extra="nope",  # type: ignore[call-arg]
            )

    @pytest.mark.offline
    def test_rejects_fabricated_or_unlinked_citations_and_duplicates(self):
        link = _make_evidence_link("ev-1")
        with pytest.raises(BrainValidationError, match="citations"):
            ScientificClaim(
                text="Claim with dangling citation",
                status=ClaimStatus.SUPPORTED,
                kind=ClaimKind.SOURCE_BACKED_FACT,
                original_kind="SOURCE_BACKED_FACT",
                citations=("ev-fabricated",),
                evidence_links=(),
            )
        with pytest.raises(BrainValidationError, match="citations"):
            ScientificClaim(
                text="Claim with mismatched citation and link",
                status=ClaimStatus.SUPPORTED,
                kind=ClaimKind.SOURCE_BACKED_FACT,
                original_kind="SOURCE_BACKED_FACT",
                citations=("ev-other",),
                evidence_links=(link,),
            )
        with pytest.raises(BrainValidationError, match="Duplicate"):
            ScientificClaim(
                text="Claim with duplicate evidence links",
                status=ClaimStatus.SUPPORTED,
                kind=ClaimKind.SOURCE_BACKED_FACT,
                original_kind="SOURCE_BACKED_FACT",
                citations=("ev-1",),
                evidence_links=(link, link),
            )
        with pytest.raises(BrainValidationError, match="duplicate"):
            ScientificClaim(
                text="Claim with duplicate citation IDs",
                status=ClaimStatus.SUPPORTED,
                kind=ClaimKind.SOURCE_BACKED_FACT,
                original_kind="SOURCE_BACKED_FACT",
                citations=("ev-1", "ev-1"),
                evidence_links=(link,),
            )

    @pytest.mark.offline
    def test_inference_and_model_interpretation_cannot_promote_to_source_backed_fact(self):
        link = _make_evidence_link("ev-1", support_role="partial", overlap_score=0.4)
        for orig in ("INFERENCE", "MODEL_INTERPRETATION", "model_interpretation"):
            with pytest.raises(BrainValidationError, match="SOURCE_BACKED_FACT"):
                ScientificClaim(
                    text="Model interpretation",
                    status=ClaimStatus.SUPPORTED,
                    kind=ClaimKind.SOURCE_BACKED_FACT,
                    original_kind=orig,
                    citations=("ev-1",),
                    evidence_links=(link,),
                )

        with pytest.raises(BrainValidationError, match="SUPPORTED"):
            ScientificClaim(
                text="Model interpretation cannot claim SUPPORTED",
                status=ClaimStatus.SUPPORTED,
                kind=ClaimKind.MODEL_INTERPRETATION,
                original_kind="MODEL_INTERPRETATION",
                citations=("ev-1",),
                evidence_links=(link,),
            )

        partial_claim = ScientificClaim(
            text="Model interpretation grounded in retrieved evidence.",
            status=ClaimStatus.PARTIALLY_SUPPORTED,
            kind=ClaimKind.MODEL_INTERPRETATION,
            original_kind="MODEL_INTERPRETATION",
            citations=("ev-1",),
            evidence_links=(link,),
        )
        assert partial_claim.kind is ClaimKind.MODEL_INTERPRETATION

    @pytest.mark.offline
    def test_unsupported_insufficient_and_contradicted_invariants(self):
        link = _make_evidence_link("ev-1")
        with pytest.raises(BrainValidationError):
            ScientificClaim(
                text="   ",
                status=ClaimStatus.UNSUPPORTED,
                kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
                original_kind="SOURCE_BACKED_FACT",
            )
        with pytest.raises(BrainValidationError):
            ScientificClaim(
                text="Uncited fact still labeled SOURCE_BACKED_FACT",
                status=ClaimStatus.UNSUPPORTED,
                kind=ClaimKind.SOURCE_BACKED_FACT,
                original_kind="SOURCE_BACKED_FACT",
            )
        with pytest.raises(BrainValidationError):
            ScientificClaim(
                text="Unsupported claim with citations",
                status=ClaimStatus.UNSUPPORTED,
                kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
                original_kind="SOURCE_BACKED_FACT",
                citations=("ev-1",),
                evidence_links=(link,),
            )
        with pytest.raises(BrainValidationError, match="contradiction reference"):
            ScientificClaim(
                text="Contradicted claim without contradicts ref",
                status=ClaimStatus.CONTRADICTED,
                kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
                original_kind="SOURCE_BACKED_FACT",
            )

        c_link = _make_evidence_link("ev-contra", support_role="contradicting", overlap_score=0.7)
        contradicted = ScientificClaim(
            text="Eros eccentricity is 0.90.",
            status=ClaimStatus.CONTRADICTED,
            kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
            original_kind="SOURCE_BACKED_FACT",
            evidence_links=(c_link,),
            contradicts=("ev-contra",),
            reason="Numeric conflict against retrieved observation.",
        )
        assert contradicted.contradicts == ("ev-contra",)


class TestValidationResult:
    @pytest.mark.offline
    def test_valid_result_counts_and_json_roundtrip(self):
        link = _make_evidence_link("ev-1", privacy=PrivacyLevel.SENSITIVE)
        claim = ScientificClaim(
            text="Asteroid 433 Eros has eccentricity 0.2229.",
            status=ClaimStatus.SUPPORTED,
            kind=ClaimKind.SOURCE_BACKED_FACT,
            original_kind="SOURCE_BACKED_FACT",
            citations=("ev-1",),
            evidence_links=(link,),
        )
        res = ValidationResult(
            claims=(claim,),
            abstained=False,
            verified_evidence_ids=("ev-1",),
            supported_count=1,
        )
        assert res.limitations == (DEFAULT_HEURISTIC_LIMITATION,)

        dumped = res.to_dict()
        assert dumped["claims"][0]["status"] == "supported"
        assert dumped["claims"][0]["kind"] == "SOURCE_BACKED_FACT"
        assert dumped["verified_evidence_ids"] == ["ev-1"]

        tjv = to_json_value(res)
        assert isinstance(tjv, dict)

        restored = ValidationResult.model_validate_json(json.dumps(dumped))
        assert restored == res

    @pytest.mark.offline
    def test_rejects_inconsistent_counts_ids_contradictions_and_abstention(self):
        link = _make_evidence_link("ev-1")
        claim = ScientificClaim(
            text="Fact A",
            status=ClaimStatus.SUPPORTED,
            kind=ClaimKind.SOURCE_BACKED_FACT,
            original_kind="SOURCE_BACKED_FACT",
            citations=("ev-1",),
            evidence_links=(link,),
        )

        # Wrong count
        with pytest.raises(BrainValidationError, match="supported_count"):
            ValidationResult(
                claims=(claim,),
                abstained=False,
                verified_evidence_ids=("ev-1",),
                supported_count=0,
            )

        # Missing cited ID in verified_evidence_ids
        with pytest.raises(BrainValidationError, match="verified_evidence_ids"):
            ValidationResult(
                claims=(claim,),
                abstained=False,
                verified_evidence_ids=(),
                supported_count=1,
            )

        # Phantom unlinked ID in verified_evidence_ids
        with pytest.raises(BrainValidationError, match="verified_evidence_ids"):
            ValidationResult(
                claims=(claim,),
                abstained=False,
                verified_evidence_ids=("ev-1", "ev-phantom"),
                supported_count=1,
            )

        # Untraceable contradiction string
        with pytest.raises(BrainValidationError, match="untraceable"):
            ValidationResult(
                claims=(),
                abstained=True,
                abstention_reason="No evidence",
                contradictions=("phantom-conflict",),
            )

        # Cannot set abstained=False with zero supported/partial claims
        with pytest.raises(BrainValidationError, match="abstained"):
            ValidationResult(claims=(), abstained=False)

        # Cannot set abstained=False when contradicted claims exist
        c_link = _make_evidence_link("ev-c", support_role="contradicting", overlap_score=0.8)
        contra = ScientificClaim(
            text="Conflicting fact",
            status=ClaimStatus.CONTRADICTED,
            kind=ClaimKind.UNVERIFIED_HYPOTHESIS,
            original_kind="SOURCE_BACKED_FACT",
            evidence_links=(c_link,),
            contradicts=("ev-c",),
        )
        with pytest.raises(BrainValidationError, match="abstained"):
            ValidationResult(
                claims=(claim, contra),
                abstained=False,
                verified_evidence_ids=("ev-1", "ev-c"),
                contradictions=("ev-c",),
                supported_count=1,
                contradicted_count=1,
            )

        # Empty limitations rejected
        with pytest.raises(BrainValidationError, match="limitations"):
            ValidationResult(
                claims=(),
                abstained=True,
                limitations=(),
            )


def _make_descriptor(
    evidence_text: str,
    *,
    document_id: str = "doc-syn-1",
    chunk_id: str = "chunk-syn-1",
    source_identity: str = "synthetic/neo_sample.md",
    provenance: str = "SYNTHETIC_FIXTURE",
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL,
) -> EvidenceDescriptor:
    return EvidenceDescriptor(
        document_id=document_id,
        chunk_id=chunk_id,
        source_identity=source_identity,
        provenance=provenance,
        evidence_text=evidence_text,
        privacy=privacy,
    )


class TestEvidenceSupportVerifier:
    @pytest.mark.offline
    def test_direct_support_with_valid_source_backed_citation(self):
        ev = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16.8 km and orbital eccentricity 0.2229.",
            privacy=PrivacyLevel.SENSITIVE,
        )
        draft = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 16.8 km and orbital eccentricity 0.2229.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        verifier = EvidenceSupportVerifier()
        assessed = verifier.verify_claim(draft, [ev])

        assert assessed.status is ClaimStatus.SUPPORTED
        assert assessed.kind is ClaimKind.SOURCE_BACKED_FACT
        assert assessed.original_kind == "SOURCE_BACKED_FACT"
        assert assessed.citations == (ev.id,)
        assert assessed.is_heuristic_assessment is True
        link = assessed.evidence_links[0]
        assert link.evidence_id == ev.id
        assert link.source_identity == ev.source_identity
        assert link.provenance == ev.provenance
        assert link.content_hash == ev.content_hash
        assert link.privacy is PrivacyLevel.SENSITIVE
        assert link.support_role == "supporting"

    @pytest.mark.offline
    def test_partial_support_when_lexical_or_numeric_coverage_is_partial(self):
        ev = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16.8 km in the inner solar system."
        )
        draft = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km with albedo 0.25 and rotation period 5.27 hours.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        verifier = EvidenceSupportVerifier()
        assessed = verifier.verify_claim(draft, [ev])

        assert assessed.status is ClaimStatus.PARTIALLY_SUPPORTED
        assert assessed.citations == (ev.id,)
        assert assessed.evidence_links[0].support_role == "partial"

    @pytest.mark.offline
    def test_model_interpretation_and_inference_never_promote_to_source_backed_fact(self):
        ev = _make_descriptor("Synthetic asteroid 433 Eros has orbital period 1.76 years.")
        verifier = EvidenceSupportVerifier()

        interp = DraftClaim(
            text="Synthetic asteroid 433 Eros has orbital period 1.76 years.",
            citation=ev.id,
            kind="MODEL_INTERPRETATION",
        )
        inf = DraftClaim(
            text="Synthetic asteroid 433 Eros has orbital period 1.76 years.",
            citation=ev.id,
            kind="INFERENCE",
        )

        res_interp = verifier.verify_claim(interp, [ev])
        res_inf = verifier.verify_claim(inf, [ev])

        assert res_interp.status is ClaimStatus.PARTIALLY_SUPPORTED
        assert res_interp.kind is ClaimKind.MODEL_INTERPRETATION
        assert res_inf.status is ClaimStatus.PARTIALLY_SUPPORTED
        assert res_inf.kind is ClaimKind.INFERENCE

    @pytest.mark.offline
    def test_unknown_and_uncited_citations_rejected_without_fabrication(self):
        ev = _make_descriptor("Synthetic asteroid 433 Eros diameter is 16.8 km.")
        verifier = EvidenceSupportVerifier()

        fabricated = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation="fabricated-id-999",
            kind="SOURCE_BACKED_FACT",
        )
        uncited = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=None,
            kind="SOURCE_BACKED_FACT",
        )

        res_fab = verifier.verify_claim(fabricated, [ev])
        res_uncited = verifier.verify_claim(uncited, [ev])

        assert res_fab.status is ClaimStatus.UNSUPPORTED
        assert res_fab.kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res_fab.citations == ()
        assert res_fab.evidence_links == ()

        assert res_uncited.status is ClaimStatus.UNSUPPORTED
        assert res_uncited.kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res_uncited.citations == ()

    @pytest.mark.offline
    def test_empty_evidence_and_unrelated_evidence_return_insufficient_not_contradicted(self):
        verifier = EvidenceSupportVerifier()
        draft = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=None,
            kind="MISSING_DATA",
        )
        res_empty = verifier.verify_claim(draft, [])
        assert res_empty.status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_empty.contradicts == ()

        unrelated_ev = _make_descriptor(
            "Synthetic coral reef sea surface temperature anomaly in tropical lagoon."
        )
        cited_unrelated = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=unrelated_ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_unrel = verifier.verify_claim(cited_unrelated, [unrelated_ev])
        assert res_unrel.status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_unrel.kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res_unrel.citations == ()
        assert res_unrel.contradicts == ()

    @pytest.mark.offline
    def test_explicit_polarity_conflict_is_traceable_without_false_positives(self):
        verifier = EvidenceSupportVerifier()
        ev_neg = _make_descriptor(
            "Synthetic asteroid 433 Eros is not hazardous to Earth.",
            document_id="doc-pol-1",
        )
        claim_pos = DraftClaim(
            text="Synthetic asteroid 433 Eros is hazardous to Earth.",
            citation=ev_neg.id,
            kind="SOURCE_BACKED_FACT",
        )
        res = verifier.verify_claim(claim_pos, [ev_neg])
        assert res.status is ClaimStatus.CONTRADICTED
        assert res.contradicts == (ev_neg.id,)
        assert res.evidence_links[0].support_role == "contradicting"

        # Unrelated negation word on a different subject must NOT create false contradiction
        ev_unrelated_no = _make_descriptor(
            "Synthetic methane plume has no satellite observation over Sahara.",
            document_id="doc-pol-2",
        )
        res_safe = verifier.verify_claim(claim_pos, [ev_unrelated_no])
        assert res_safe.status is ClaimStatus.UNSUPPORTED
        assert res_safe.contradicts == ()

    @pytest.mark.offline
    def test_numeric_conflict_requires_compatible_subject_property_unit_and_context(self):
        verifier = EvidenceSupportVerifier()

        # Compatible conflict: same entity, same property (diameter), compatible unit (km vs m)
        ev_diam = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16.8 km.",
            document_id="doc-num-1",
        )
        bad_diam = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 25000 m.",
            citation=ev_diam.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_conflict = verifier.verify_claim(bad_diam, [ev_diam])
        assert res_conflict.status is ClaimStatus.CONTRADICTED
        assert res_conflict.contradicts == (ev_diam.id,)

        # Equivalent unit conversion (16.8 km == 16800 m) is SUPPORTED, not conflicted
        good_diam = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 16800 m.",
            citation=ev_diam.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_match = verifier.verify_claim(good_diam, [ev_diam])
        assert res_match.status is ClaimStatus.SUPPORTED

        # Different property/unit (diameter vs period) -> NOT a contradiction
        ev_period = _make_descriptor(
            "Synthetic asteroid 433 Eros has orbital period 1.76 years.",
            document_id="doc-num-2",
        )
        res_diff_prop = verifier.verify_claim(
            DraftClaim(
                text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                citation=ev_period.id,
                kind="SOURCE_BACKED_FACT",
            ),
            [ev_period],
        )
        assert res_diff_prop.status is not ClaimStatus.CONTRADICTED

        # Incompatible context (minimum vs maximum) -> NOT a contradiction
        ev_min = _make_descriptor(
            "Synthetic asteroid 433 Eros minimum distance is 0.14 au.",
            document_id="doc-num-3",
        )
        res_diff_ctx = verifier.verify_claim(
            DraftClaim(
                text="Synthetic asteroid 433 Eros maximum distance is 0.25 au.",
                citation=ev_min.id,
                kind="SOURCE_BACKED_FACT",
            ),
            [ev_min],
        )
        assert res_diff_ctx.status is not ClaimStatus.CONTRADICTED

        # Different subject (Apophis vs Eros) -> NOT a contradiction
        ev_apophis = _make_descriptor(
            "Synthetic asteroid 99942 Apophis has diameter 0.37 km.",
            document_id="doc-num-4",
        )
        res_diff_subj = verifier.verify_claim(
            DraftClaim(
                text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                citation=ev_diam.id,
                kind="SOURCE_BACKED_FACT",
            ),
            [ev_diam, ev_apophis],
        )
        assert res_diff_subj.status is ClaimStatus.SUPPORTED

    @pytest.mark.offline
    def test_determinism_empty_drafts_and_invalid_inputs_fail_safely(self):
        verifier = EvidenceSupportVerifier()
        assert verifier.verify_claims([], []) == ()

        ev = _make_descriptor("Synthetic asteroid 433 Eros diameter is 16.8 km.")
        drafts = [
            DraftClaim(
                text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
                citation=ev.id,
                kind="SOURCE_BACKED_FACT",
            ),
            DraftClaim(
                text="Synthetic ungrounded hypothesis.",
                citation=None,
                kind="UNVERIFIED_HYPOTHESIS",
            ),
        ]
        r1 = verifier.verify_claims(drafts, [ev])
        r2 = verifier.verify_claims(drafts, [ev])
        assert r1 == r2

        with pytest.raises(BrainValidationError):
            EvidenceSupportVerifier(partial_threshold=0.0)
        with pytest.raises(BrainValidationError):
            EvidenceSupportVerifier(support_threshold=0.1, partial_threshold=0.5)
        with pytest.raises(BrainValidationError):
            EvidenceSupportVerifier(numeric_rel_tolerance=-0.1)
        with pytest.raises(BrainValidationError):
            verifier.verify_claims("not-drafts", [ev])  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            verifier.verify_claims(drafts, "not-evidence")  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            verifier.verify_claim("not-a-draft", [ev])  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            verifier.verify_claim(
                DraftClaim(text="   ", kind="SOURCE_BACKED_FACT"), [ev]
            )


class TestScientificValidator:
    @pytest.mark.offline
    def test_empty_claims_and_empty_evidence_abstain_with_explicit_limitations(self):
        validator = ScientificValidator()
        ev = _make_descriptor("Synthetic asteroid 433 Eros diameter is 16.8 km.")

        res_no_claims = validator.validate([], [ev])
        assert isinstance(res_no_claims, ValidationResult)
        assert res_no_claims.claims == ()
        assert res_no_claims.abstained is True
        assert res_no_claims.abstention_reason is not None
        assert "no draft claims" in res_no_claims.abstention_reason.lower()
        assert DEFAULT_HEURISTIC_LIMITATION in res_no_claims.limitations
        assert res_no_claims.verified_evidence_ids == ()
        assert res_no_claims.contradictions == ()

        draft_uncited = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=None,
            kind="SOURCE_BACKED_FACT",
        )
        draft_unknown_cit = DraftClaim(
            text="Synthetic asteroid 433 Eros albedo is 0.25.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_no_evidence = validator.validate([draft_uncited, draft_unknown_cit], [])
        assert res_no_evidence.abstained is True
        assert res_no_evidence.abstention_reason is not None
        assert "no candidate evidence" in res_no_evidence.abstention_reason.lower()
        assert res_no_evidence.insufficient_count == 1
        assert res_no_evidence.unsupported_count == 1
        assert res_no_evidence.supported_count == 0
        assert res_no_evidence.contradicted_count == 0
        assert res_no_evidence.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_no_evidence.claims[0].kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res_no_evidence.claims[1].status is ClaimStatus.UNSUPPORTED
        assert res_no_evidence.claims[0].citations == ()
        assert res_no_evidence.verified_evidence_ids == ()
        assert res_no_evidence.contradictions == ()
        assert DEFAULT_HEURISTIC_LIMITATION in res_no_evidence.limitations
        assert EMPTY_EVIDENCE_LIMITATION in res_no_evidence.limitations

    @pytest.mark.offline
    def test_supported_and_partial_aggregation_with_traceability_and_privacy(self):
        validator = ScientificValidator()
        ev_restricted = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16.8 km.",
            document_id="doc-val-1",
            chunk_id="chunk-val-1",
            source_identity="synthetic/catalog/eros.md",
            provenance="Synthetic Catalog Rev 2",
            privacy=PrivacyLevel.RESTRICTED,
        )
        ev_sensitive = _make_descriptor(
            "Synthetic asteroid 433 Eros has orbital period 1.76 years.",
            document_id="doc-val-2",
            chunk_id="chunk-val-2",
            source_identity="synthetic/orbit/eros.md",
            provenance="Synthetic Orbit Rev 4",
            privacy=PrivacyLevel.SENSITIVE,
        )

        d_fact = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            citation=ev_restricted.id,
            kind="SOURCE_BACKED_FACT",
        )
        d_interp = DraftClaim(
            text="Synthetic asteroid 433 Eros has orbital period 1.76 years.",
            citation=ev_sensitive.id,
            kind="MODEL_INTERPRETATION",
        )

        res = validator.validate([d_fact, d_interp], [ev_restricted, ev_sensitive])
        assert res.abstained is False
        assert res.abstention_reason is None
        assert res.supported_count == 1
        assert res.partial_count == 1
        assert res.contradicted_count == 0
        assert res.unsupported_count == 0
        assert res.insufficient_count == 0
        assert (
            res.supported_count
            + res.partial_count
            + res.contradicted_count
            + res.unsupported_count
            + res.insufficient_count
            == len(res.claims)
        )
        assert res.verified_evidence_ids == (ev_restricted.id, ev_sensitive.id)
        assert DEFAULT_HEURISTIC_LIMITATION in res.limitations
        assert PARTIAL_CLAIM_LIMITATION in res.limitations

        c_fact, c_interp = res.claims
        assert c_fact.status is ClaimStatus.SUPPORTED
        assert c_fact.kind is ClaimKind.SOURCE_BACKED_FACT
        assert c_fact.is_heuristic_assessment is True
        assert c_fact.evidence_links[0].privacy is PrivacyLevel.RESTRICTED
        assert c_fact.evidence_links[0].document_id == "doc-val-1"
        assert c_fact.evidence_links[0].chunk_id == "chunk-val-1"
        assert c_fact.evidence_links[0].source_identity == "synthetic/catalog/eros.md"
        assert c_fact.evidence_links[0].provenance == "Synthetic Catalog Rev 2"
        assert c_fact.evidence_links[0].content_hash == ev_restricted.content_hash

        # Interpretive draft must remain MODEL_INTERPRETATION, never SOURCE_BACKED_FACT
        assert c_interp.status is ClaimStatus.PARTIALLY_SUPPORTED
        assert c_interp.kind is ClaimKind.MODEL_INTERPRETATION
        assert c_interp.is_heuristic_assessment is True
        assert c_interp.evidence_links[0].privacy is PrivacyLevel.SENSITIVE

        serialized = res.to_dict()
        assert serialized["claims"][0]["evidence_links"][0]["privacy"] == "restricted"
        assert serialized["claims"][1]["evidence_links"][0]["privacy"] == "sensitive"

    @pytest.mark.offline
    def test_contradiction_and_unsupported_handling_are_distinct_and_abstain(self):
        validator = ScientificValidator()
        ev_true = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16.8 km.",
            document_id="doc-con-1",
        )
        ev_unrel = _make_descriptor(
            "Synthetic pelagic phytoplankton bloom measured in coastal shelf zone.",
            document_id="doc-ins-1",
        )

        d_bad = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 30.0 km.",
            citation=ev_true.id,
            kind="SOURCE_BACKED_FACT",
        )
        d_fab = DraftClaim(
            text="Synthetic asteroid 433 Eros has surface albedo 0.25.",
            citation="unknown-fabricated-citation",
            kind="SOURCE_BACKED_FACT",
        )
        d_insuff = DraftClaim(
            text="Synthetic coral bleaching observed across northern atoll.",
            citation=ev_unrel.id,
            kind="SOURCE_BACKED_FACT",
        )

        res = validator.validate([d_bad, d_fab, d_insuff], [ev_true, ev_unrel])
        assert res.abstained is True
        assert res.abstention_reason is not None
        assert "conflict" in res.abstention_reason.lower()
        assert res.contradicted_count == 1
        assert res.unsupported_count == 1
        assert res.insufficient_count == 1
        assert res.supported_count == 0
        assert res.partial_count == 0
        assert res.contradictions == (ev_true.id,)
        # Conflicting evidence ID is not promoted into verified_evidence_ids as accepted support
        assert res.verified_evidence_ids == ()
        assert res.claims[1].citations == ()
        assert res.claims[1].kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res.claims[2].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert CONTRADICTION_LIMITATION in res.limitations
        assert UNSUPPORTED_CLAIM_LIMITATION in res.limitations

        # Unsupported-only batch abstains with zero-support reason (not contradiction)
        res_unsup = validator.validate([d_fab], [ev_true])
        assert res_unsup.abstained is True
        assert res_unsup.contradicted_count == 0
        assert res_unsup.unsupported_count == 1
        assert res_unsup.contradictions == ()
        assert res_unsup.verified_evidence_ids == ()

    @pytest.mark.offline
    def test_mixed_supported_and_unsupported_claims_preserve_unsupported_claims(self):
        ev = _make_descriptor("Synthetic asteroid 433 Eros has diameter 16.8 km.")
        d_ok = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        d_uncited = DraftClaim(
            text="Synthetic asteroid 433 Eros contains platinum core.",
            citation=None,
            kind="SOURCE_BACKED_FACT",
        )

        default_val = ScientificValidator()
        res_mixed = default_val.validate([d_ok, d_uncited], [ev])
        assert res_mixed.abstained is False
        assert res_mixed.abstention_reason is None
        assert len(res_mixed.claims) == 2
        assert res_mixed.supported_count == 1
        assert res_mixed.unsupported_count == 1
        assert res_mixed.claims[0].status is ClaimStatus.SUPPORTED
        assert res_mixed.claims[1].status is ClaimStatus.UNSUPPORTED
        assert res_mixed.claims[1].kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert res_mixed.claims[1].citations == ()
        assert res_mixed.verified_evidence_ids == (ev.id,)
        assert UNSUPPORTED_CLAIM_LIMITATION in res_mixed.limitations

        strict_val = ScientificValidator(abstain_on_any_unsupported=True)
        res_strict = strict_val.validate([d_ok, d_uncited], [ev])
        assert res_strict.abstained is True
        assert res_strict.abstention_reason is not None
        assert res_strict.supported_count == 1
        assert res_strict.unsupported_count == 1

    @pytest.mark.offline
    def test_forecast_claims_are_flagged_and_never_classified_as_observed_facts(self):
        validator = ScientificValidator()
        ev_forecast = EvidenceDescriptor(
            document_id="doc-forecast-1",
            chunk_id="chunk-forecast-1",
            source_identity="synthetic/wildfire/forecast.md",
            provenance="SYNTHETIC_FORECAST_FIXTURE",
            evidence_text="Projected synthetic wildfire risk forecast index reaches 0.82 next week.",
            privacy=PrivacyLevel.INTERNAL,
            metadata={"record_type": "forecast"},
        )
        d_forecast_overclaimed = DraftClaim(
            text="Projected synthetic wildfire risk forecast index reaches 0.82 next week.",
            citation=ev_forecast.id,
            kind="SOURCE_BACKED_FACT",
        )

        res = validator.validate([d_forecast_overclaimed], [ev_forecast])
        assert res.is_forecast is True
        assert FORECAST_LIMITATION in res.limitations
        assert DEFAULT_HEURISTIC_LIMITATION in res.limitations
        assert res.supported_count == 0
        assert res.partial_count == 1
        claim = res.claims[0]
        assert claim.status is ClaimStatus.PARTIALLY_SUPPORTED
        assert claim.kind is ClaimKind.MODEL_INTERPRETATION
        assert claim.kind is not ClaimKind.SOURCE_BACKED_FACT
        assert claim.evidence_links[0].support_role == "partial"

        # Explicit is_forecast=True also prevents observed-fact classification
        ev_obs = _make_descriptor("Synthetic station temperature is 298.0 K.")
        d_plain = DraftClaim(
            text="Synthetic station temperature is 298.0 K.",
            citation=ev_obs.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_explicit = validator.validate([d_plain], [ev_obs], is_forecast=True)
        assert res_explicit.is_forecast is True
        assert res_explicit.claims[0].kind is ClaimKind.MODEL_INTERPRETATION
        assert res_explicit.claims[0].status is ClaimStatus.PARTIALLY_SUPPORTED

    @pytest.mark.offline
    def test_determinism_extra_limitations_and_invalid_inputs_fail_safely(self):
        validator = ScientificValidator()
        ev = _make_descriptor("Synthetic asteroid 433 Eros has diameter 16.8 km.")
        drafts = [
            DraftClaim(
                text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                citation=ev.id,
                kind="SOURCE_BACKED_FACT",
            ),
            DraftClaim(
                text="Synthetic speculative mass estimate lacks observation.",
                citation=None,
                kind="UNVERIFIED_HYPOTHESIS",
            ),
        ]
        custom_note = "Synthetic unit-test scope excludes spectral data."

        r1 = validator.validate(drafts, [ev], extra_limitations=[custom_note])
        r2 = validator.validate(drafts, [ev], extra_limitations=[custom_note])
        assert r1 == r2
        assert r1.to_dict() == r2.to_dict()
        assert DEFAULT_HEURISTIC_LIMITATION in r1.limitations
        assert custom_note in r1.limitations

        with pytest.raises(BrainValidationError):
            ScientificValidator(verifier="bad-verifier")  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            ScientificValidator(abstain_on_any_unsupported="yes")  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            validator.validate(drafts, [ev], is_forecast="true")  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            validator.validate(drafts, [ev], extra_limitations="not-a-sequence")
        with pytest.raises(BrainValidationError):
            validator.validate(drafts, [ev], extra_limitations=["   "])
        with pytest.raises(BrainValidationError):
            validator.validate("bad-drafts", [ev])  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            validator.validate(drafts, "bad-evidence")  # type: ignore[arg-type]


class _ScriptedAdapter:
    name = "echo"
    is_hosted = False
    key_env_var = None

    def __init__(self, builder) -> None:
        self._builder = builder

    def capabilities(self) -> list[str]:
        return ["general_qa", "document_qa", "wildfire_detect"]

    def health(self) -> bool:
        return True

    def complete(self, request: ModelRequest) -> ModelResponse:
        return self._builder(request)


class _AuditCollector:
    def __init__(self) -> None:
        self.events: list[dict[str, object]] = []

    def append(self, event: dict[str, object]) -> None:
        self.events.append(event)


def _wire_brain(
    *,
    docs: list[Document] | None = None,
    adapter: object | None = None,
    validator: ScientificValidator | None = None,
    audit: _AuditCollector | None = None,
) -> ScientificBrain:
    retriever = GroundedRetriever(default_min_score=0.01)
    for d in docs or []:
        retriever.add_document(d)
    router = CapabilityRouter(CapabilityRouter.default_routes())
    registry = ModelRegistry()
    registry.register(adapter if adapter is not None else EchoAdapter())  # type: ignore[arg-type]
    return ScientificBrain(
        router=router,
        models=registry,
        retriever=retriever,
        validator=validator,
        audit=audit,
        settings=BrainSettings(min_evidence_score=0.01),
    )


class TestOrchestratorValidationIntegration:
    @pytest.mark.offline
    def test_echo_adapter_model_interpretation_never_promoted_and_evaluation_populated(self):
        doc = Document(
            source="synthetic/eros.md",
            content="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            provenance="SYNTHETIC_DOC",
            metadata={"project_id": "07-neo"},
        )
        brain = _wire_brain(docs=[doc], validator=ScientificValidator())
        req = QueryRequest(
            question="Synthetic asteroid 433 Eros diameter",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo"),
        )
        res = brain.query(req)
        assert isinstance(res, QueryResult)
        assert isinstance(res.evaluation, ValidationResult)
        assert res.evaluation.claims[0].kind is ClaimKind.MODEL_INTERPRETATION
        assert res.evaluation.claims[0].kind is not ClaimKind.SOURCE_BACKED_FACT
        assert res.abstained() is True
        assert res.evaluation.abstained is True
        assert json.loads(json.dumps(res.to_dict()))["evaluation"]["abstained"] is True

    @pytest.mark.offline
    def test_empty_retrieval_produces_honest_abstention_with_validator(self):
        doc = Document(
            source="synthetic/eros.md",
            content="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            provenance="SYNTHETIC_DOC",
            metadata={"project_id": "07-neo"},
        )
        brain = _wire_brain(docs=[doc], validator=ScientificValidator())
        req = QueryRequest(
            question="coral reef sea surface salinity",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo"),
        )
        res = brain.query(req)
        assert res.evidence_ids == ()
        assert res.abstained() is True
        assert res.evaluation is not None
        assert res.evaluation.abstained is True
        assert res.evaluation.verified_evidence_ids == ()

    @pytest.mark.offline
    def test_unsupported_citations_and_contradictions_handled_properly(self):
        doc = Document(
            source="synthetic/eros.md",
            content="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            provenance="SYNTHETIC_DOC",
            metadata={"project_id": "07-neo"},
        )
        req = QueryRequest(
            question="Synthetic asteroid 433 Eros diameter",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo"),
        )

        # Fabricated citation remains UNSUPPORTED
        fab_brain = _wire_brain(
            docs=[doc],
            adapter=_ScriptedAdapter(
                lambda r: ModelResponse(
                    text="fabricated",
                    claims=(
                        DraftClaim(
                            text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                            citation="fabricated-nonexistent-id",
                            kind="SOURCE_BACKED_FACT",
                        ),
                    ),
                    adapter_name="echo",
                )
            ),
            validator=ScientificValidator(),
        )
        res_fab = fab_brain.query(req)
        assert res_fab.abstained() is True
        assert res_fab.evaluation is not None
        assert res_fab.evaluation.unsupported_count == 1
        assert res_fab.response.claims[0].status is ClaimStatus.UNSUPPORTED
        assert res_fab.response.claims[0].citations == ()

        # Contradicting claim triggers abstention and preserves original draft
        contra_brain = _wire_brain(
            docs=[doc],
            adapter=_ScriptedAdapter(
                lambda r: ModelResponse(
                    text="contradiction",
                    claims=(
                        DraftClaim(
                            text="Synthetic asteroid 433 Eros has diameter 40.0 km.",
                            citation=r.evidence[0].id,
                            kind="SOURCE_BACKED_FACT",
                        ),
                    ),
                    adapter_name="echo",
                )
            ),
            validator=ScientificValidator(),
        )
        res_contra = contra_brain.query(req)
        assert res_contra.abstained() is True
        assert res_contra.evaluation is not None
        assert res_contra.evaluation.contradicted_count == 1
        assert res_contra.response.contradictions == (res_contra.evidence_ids[0],)
        assert contra_brain.last_draft() is not None
        assert "40.0 km" in contra_brain.last_draft().claims[0].text  # type: ignore[union-attr]

    @pytest.mark.offline
    def test_mixed_claims_and_determinism_and_no_draft_skips_validator(self):
        doc = Document(
            source="synthetic/eros.md",
            content="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            provenance="SYNTHETIC_DOC",
            metadata={"project_id": "07-neo"},
        )
        mixed_adapter = _ScriptedAdapter(
            lambda r: ModelResponse(
                text="mixed draft",
                claims=(
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                        citation=r.evidence[0].id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros contains platinum core.",
                        citation=None,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                adapter_name="echo",
            )
        )
        audit = _AuditCollector()
        brain = _wire_brain(
            docs=[doc],
            adapter=mixed_adapter,
            validator=ScientificValidator(),
            audit=audit,
        )
        req = QueryRequest(
            question="Synthetic asteroid 433 Eros diameter",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo"),
        )
        r1 = brain.query(req)
        r2 = brain.query(req)

        assert r1.to_dict() == r2.to_dict()
        assert r1.abstained() is False
        assert r1.evaluation is not None
        assert r1.evaluation.supported_count == 1
        assert r1.evaluation.unsupported_count == 1
        assert r1.response.claims[0].status is ClaimStatus.SUPPORTED
        assert r1.response.claims[1].status is ClaimStatus.UNSUPPORTED
        assert "platinum" not in r1.answer()
        assert "16.8 km" in r1.answer()

        # When no draft exists (adapter fails), validator is NOT invoked
        called = {"count": 0}

        class SpyValidator:
            def validate(self, drafts, evidence, *, is_forecast=False, extra_limitations=()):
                called["count"] += 1
                return ScientificValidator().validate(drafts, evidence)

        failing_brain = _wire_brain(
            docs=[doc],
            adapter=_ScriptedAdapter(lambda r: (_ for _ in ()).throw(RuntimeError("boom"))),
            validator=SpyValidator(),  # type: ignore[arg-type]
        )
        res_fail = failing_brain.query(req)
        assert called["count"] == 0
        assert res_fail.evaluation is None
        assert res_fail.abstained() is True


class TestAdversarialValidationHardening:
    @pytest.mark.offline
    def test_lexical_overlap_cannot_overcome_negation_or_antonyms(self):
        validator = ScientificValidator()
        ev = _make_descriptor(
            "Synthetic asteroid 433 Eros detection signal is unconfirmed near dense dust.",
            document_id="doc-adv-lex-1",
        )
        d_antonym = DraftClaim(
            text="Synthetic asteroid 433 Eros detection signal is confirmed near dense dust.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_ant = validator.validate([d_antonym], [ev])
        assert res_ant.abstained is True
        assert res_ant.contradicted_count == 1
        assert res_ant.claims[0].status is ClaimStatus.CONTRADICTED
        assert res_ant.claims[0].evidence_links[0].provenance == "SYNTHETIC_FIXTURE"

        ev_neg = _make_descriptor(
            "Synthetic asteroid 433 Eros does not exhibit active outgassing.",
            document_id="doc-adv-lex-2",
        )
        d_pos = DraftClaim(
            text="Synthetic asteroid 433 Eros does exhibit active outgassing.",
            citation=ev_neg.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_pol = validator.validate([d_pos], [ev_neg])
        assert res_pol.abstained is True
        assert res_pol.contradicted_count == 1
        assert res_pol.claims[0].status is ClaimStatus.CONTRADICTED

    @pytest.mark.offline
    def test_dimensional_incompatibility_percentage_missing_and_unknown_units(self):
        validator = ScientificValidator()

        # Under uniform affine temperature policy (T_K = T_C + 273.15), mismatched scalars 250 C vs 250 K contradict
        ev_k = _make_descriptor(
            "Synthetic asteroid 433 Eros surface temperature is 250 K.",
            document_id="doc-dim-1",
        )
        d_c = DraftClaim(
            text="Synthetic asteroid 433 Eros surface temperature is 250 C.",
            citation=ev_k.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_ck = validator.validate([d_c], [ev_k])
        assert res_ck.abstained is True
        assert res_ck.supported_count == 0
        assert res_ck.claims[0].status is ClaimStatus.CONTRADICTED

        # Percentage vs physical measurement / absolute integer confusion must NOT normalize
        ev_phys = _make_descriptor(
            "Synthetic boulder diameter is 0.25 km in field sample.",
            document_id="doc-pct-1",
        )
        d_pct_phys = DraftClaim(
            text="Synthetic boulder diameter is 25 percent in field sample.",
            citation=ev_phys.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_pct = validator.validate([d_pct_phys], [ev_phys])
        assert res_pct.supported_count == 0
        assert res_pct.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # Missing unit on dimensional property (diameter 16.8 vs 16.8 km)
        ev_km = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-miss-u",
        )
        d_miss_u = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8.",
            citation=ev_km.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_miss_u = validator.validate([d_miss_u], [ev_km])
        assert res_miss_u.supported_count == 0
        assert res_miss_u.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert UNRESOLVED_QUANTITY_LIMITATION in res_miss_u.limitations

        # Unknown unit ("cubits") never infers conversion and records limitation
        ev_cubits = _make_descriptor(
            "Synthetic rod diameter is 16.8 cubits.",
            document_id="doc-unk-u",
        )
        d_cubits = DraftClaim(
            text="Synthetic rod diameter is 16.8 cubits.",
            citation=ev_cubits.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_cubits = validator.validate([d_cubits], [ev_cubits])
        assert res_cubits.supported_count == 0
        assert res_cubits.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert UNRESOLVED_QUANTITY_LIMITATION in res_cubits.limitations

        # Qualifier mismatch even with identical numeric value (minimum vs maximum)
        ev_min = _make_descriptor(
            "Synthetic asteroid 433 Eros minimum distance is 0.14 au.",
            document_id="doc-qual-1",
        )
        d_max = DraftClaim(
            text="Synthetic asteroid 433 Eros maximum distance is 0.14 au.",
            citation=ev_min.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_qual = validator.validate([d_max], [ev_min])
        assert res_qual.supported_count == 0
        assert res_qual.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

    @pytest.mark.offline
    def test_negative_zero_tolerance_and_subject_mismatch_with_identical_numbers(self):
        validator = ScientificValidator()

        # Negative sign flip detected cleanly
        ev_neg_t = _make_descriptor(
            "Synthetic probe temperature is -15.0 C.",
            document_id="doc-neg-1",
        )
        res_flip = validator.validate(
            [
                DraftClaim(
                    text="Synthetic probe temperature is 15.0 C.",
                    citation=ev_neg_t.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_neg_t],
        )
        assert res_flip.contradicted_count == 1
        assert res_flip.abstained is True

        # Zero exact match is SUPPORTED
        ev_zero = _make_descriptor(
            "Synthetic probe temperature is 0.0 C.",
            document_id="doc-zero-1",
        )
        res_zero = validator.validate(
            [
                DraftClaim(
                    text="Synthetic probe temperature is 0.0 C.",
                    citation=ev_zero.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_zero],
        )
        assert res_zero.supported_count == 1
        assert res_zero.abstained is False

        # Numeric tolerance boundaries (default 1e-4)
        ev_tol = _make_descriptor(
            "Synthetic object diameter is 10000.0 m.",
            document_id="doc-tol-1",
        )
        within_tol = DraftClaim(
            text="Synthetic object diameter is 10000.5 m.",
            citation=ev_tol.id,
            kind="SOURCE_BACKED_FACT",
        )
        outside_tol = DraftClaim(
            text="Synthetic object diameter is 10005.0 m.",
            citation=ev_tol.id,
            kind="SOURCE_BACKED_FACT",
        )
        assert validator.validate([within_tol], [ev_tol]).supported_count == 1
        assert validator.validate([outside_tol], [ev_tol]).contradicted_count == 1

        # Different subjects sharing identical numerical value must NOT support
        ev_apophis = _make_descriptor(
            "Synthetic asteroid 99942 Apophis has diameter 0.37 km.",
            document_id="doc-subj-ap",
        )
        d_eros_wrong_cite = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 0.37 km.",
            citation=ev_apophis.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_subj = validator.validate([d_eros_wrong_cite], [ev_apophis])
        assert res_subj.supported_count == 0
        assert res_subj.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_subj.abstained is True

    @pytest.mark.offline
    def test_conflicting_sources_not_resolved_by_lexical_overlap_and_unit_diff(self):
        validator = ScientificValidator()

        # High-overlap cited source vs lower-overlap contradicting source
        ev_a = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-src-a",
            source_identity="source/alpha",
        )
        ev_b = _make_descriptor(
            "Catalog addendum archival synthesis note: Synthetic asteroid 433 Eros diameter is 25.4 km in orbital review.",
            document_id="doc-src-b",
            source_identity="source/beta",
        )
        d = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=ev_a.id,
            kind="SOURCE_BACKED_FACT",
        )
        res = validator.validate([d], [ev_a, ev_b])
        assert res.abstained is True
        assert res.contradicted_count == 1
        assert ev_b.id in res.contradictions
        assert SOURCE_CONFLICT_LIMITATION in res.limitations

        # Evidence differing only by unit prefix (16.8 km vs 16.8 m)
        ev_m = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 m.",
            document_id="doc-unit-diff",
        )
        d_km_citing_m = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=ev_m.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_unit_diff = validator.validate([d_km_citing_m], [ev_m])
        assert res_unit_diff.contradicted_count == 1
        assert res_unit_diff.abstained is True

    @pytest.mark.offline
    def test_provenance_gaps_conflicting_metadata_duplicates_and_privacy_fail_closed(self):
        validator = ScientificValidator()

        # Missing source identity rejected at contract level
        with pytest.raises(PydanticValidationError):
            EvidenceDescriptor(
                document_id="doc-no-src",
                chunk_id="chunk-1",
                source_identity="   ",
                provenance="SYNTHETIC",
                evidence_text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            )

        # Unknown / invalid privacy fails closed
        with pytest.raises(ValueError, match="privacy|TOP_SECRET|PrivacyLevel"):
            EvidenceDescriptor(
                document_id="doc-bad-priv",
                chunk_id="chunk-1",
                source_identity="synthetic/src",
                provenance="SYNTHETIC",
                evidence_text="Synthetic text",
                privacy="TOP_SECRET",  # type: ignore[arg-type]
            )

        # Missing provenance cannot promote to SUPPORTED and records limitation
        ev_no_prov = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-no-prov",
            provenance="",
        )
        d_fact = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=ev_no_prov.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_no_prov = validator.validate([d_fact], [ev_no_prov])
        assert res_no_prov.supported_count == 0
        assert res_no_prov.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_no_prov.abstained is True
        assert PROVENANCE_GAP_LIMITATION in res_no_prov.limitations

        # Conflicting metadata/privacy for the same deterministic evidence ID fails closed
        ev_pub = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-dup-id",
            chunk_id="c-1",
            source_identity="src/same",
            privacy=PrivacyLevel.PUBLIC,
        )
        ev_res = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-dup-id",
            chunk_id="c-1",
            source_identity="src/same",
            privacy=PrivacyLevel.RESTRICTED,
        )
        with pytest.raises(BrainValidationError, match="Conflicting"):
            validator.validate([d_fact], [ev_pub, ev_res])

        # Duplicate content with distinct source_identity keeps exact distinct IDs
        ev_s1 = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-dup-c",
            chunk_id="c-1",
            source_identity="src/one",
            privacy=PrivacyLevel.PUBLIC,
        )
        ev_s2 = _make_descriptor(
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            document_id="doc-dup-c",
            chunk_id="c-1",
            source_identity="src/two",
            privacy=PrivacyLevel.RESTRICTED,
        )
        d_s2 = DraftClaim(
            text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
            citation=ev_s2.id,
            kind="SOURCE_BACKED_FACT",
        )
        res_dup_c = validator.validate([d_s2], [ev_s1, ev_s2])
        assert res_dup_c.verified_evidence_ids == (ev_s2.id,)
        assert res_dup_c.claims[0].evidence_links[0].source_identity == "src/two"
        assert res_dup_c.claims[0].evidence_links[0].privacy is PrivacyLevel.RESTRICTED

    @pytest.mark.offline
    def test_determinism_all_statuses_serialization_and_no_private_metadata_leak(self):
        validator = ScientificValidator()
        restricted_secret = "restricted-internal-token-xyz"
        ev_ok = EvidenceDescriptor(
            document_id="doc-ser-1",
            chunk_id="chunk-1",
            source_identity="synthetic/ser1",
            provenance="SYNTHETIC_PROV_1",
            evidence_text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            privacy=PrivacyLevel.RESTRICTED,
            metadata={"restricted_note": restricted_secret},
        )
        ev_contra = _make_descriptor(
            "Synthetic asteroid 99942 Apophis mass is 61000 kg.",
            document_id="doc-ser-2",
            source_identity="synthetic/ser2",
        )

        drafts = [
            DraftClaim(
                text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                citation=ev_ok.id,
                kind="SOURCE_BACKED_FACT",
            ),
            DraftClaim(
                text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                citation=ev_ok.id,
                kind="INFERENCE",
            ),
            DraftClaim(
                text="Synthetic asteroid 99942 Apophis mass is 10.0 kg.",
                citation=ev_contra.id,
                kind="SOURCE_BACKED_FACT",
            ),
            DraftClaim(
                text="Synthetic unverified assertion.",
                citation=None,
                kind="UNVERIFIED_HYPOTHESIS",
            ),
            DraftClaim(
                text="Synthetic missing telemetry.",
                citation=None,
                kind="MISSING_DATA",
            ),
        ]

        r1 = validator.validate(drafts, [ev_ok, ev_contra])
        r2 = validator.validate(drafts, [ev_ok, ev_contra])
        assert r1 == r2
        assert [c.status for c in r1.claims] == [
            ClaimStatus.SUPPORTED,
            ClaimStatus.PARTIALLY_SUPPORTED,
            ClaimStatus.CONTRADICTED,
            ClaimStatus.UNSUPPORTED,
            ClaimStatus.INSUFFICIENT_EVIDENCE,
        ]
        # Non-fact kinds never promote
        assert r1.claims[1].kind is ClaimKind.INFERENCE
        assert r1.claims[3].kind is ClaimKind.UNVERIFIED_HYPOTHESIS
        assert r1.claims[4].kind is ClaimKind.MISSING_DATA

        dumped = r1.to_dict()
        roundtrip = ValidationResult.model_validate(dumped)
        assert roundtrip == r1
        assert restricted_secret not in json.dumps(dumped)
        assert dumped["claims"][0]["evidence_links"][0]["privacy"] == "restricted"


class TestM247UnitAndScientificNotationNormalization:
    @pytest.mark.offline
    def test_time_unit_normalization_equivalences_and_boundaries(self) -> None:
        validator = ScientificValidator()

        # 1 hour == 3600 seconds
        ev_sec = _make_descriptor(
            "Synthetic asteroid 2024 TZ1 rotation period is 3600 seconds.",
            document_id="doc-time-1",
        )
        res_hr = validator.validate(
            [
                DraftClaim(
                    text="Synthetic asteroid 2024 TZ1 rotation period is 1 hour.",
                    citation=ev_sec.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_sec],
        )
        assert res_hr.abstained is False
        assert res_hr.supported_count == 1
        assert res_hr.claims[0].status is ClaimStatus.SUPPORTED

        # 60 minutes == 1 hour; 2 days == 48 hours; single-letter h and d
        res_min = validator.validate(
            [
                DraftClaim(
                    text="Synthetic asteroid 2024 TZ1 rotation period is 60 minutes.",
                    citation=ev_sec.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_sec],
        )
        assert res_min.supported_count == 1

        ev_days = _make_descriptor(
            "Synthetic probe Alpha burn duration is 2 days in telemetry.",
            document_id="doc-time-2",
        )
        res_48h = validator.validate(
            [
                DraftClaim(
                    text="Synthetic probe Alpha burn duration is 48 h in telemetry.",
                    citation=ev_days.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_days],
        )
        assert res_48h.supported_count == 1

        # 1 hour (3600 s) vs 3601 seconds at tolerance boundary (default 1e-4 vs 1e-3)
        ev_3601 = _make_descriptor(
            "Synthetic asteroid 2024 TZ1 rotation period is 3601 seconds.",
            document_id="doc-time-tol",
        )
        d_1h = DraftClaim(
            text="Synthetic asteroid 2024 TZ1 rotation period is 1 hour.",
            citation=ev_3601.id,
            kind="SOURCE_BACKED_FACT",
        )
        assert validator.validate([d_1h], [ev_3601]).contradicted_count == 1
        loose_val = ScientificValidator(
            verifier=EvidenceSupportVerifier(numeric_rel_tolerance=1e-3)
        )
        assert loose_val.validate([d_1h], [ev_3601]).supported_count == 1

    @pytest.mark.offline
    def test_time_unit_guards_non_unit_symbols_subjects_properties_and_years(self) -> None:
        validator = ScientificValidator()
        ev_hr = _make_descriptor(
            "Synthetic probe Alpha burn duration is 1 hour.",
            document_id="doc-tg-1",
        )

        # Different subject
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Beta burn duration is 1 hour.",
                        citation=ev_hr.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_hr],
            ).supported_count
            == 0
        )
        # Different property (period vs duration)
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Alpha orbital period is 1 hour.",
                        citation=ev_hr.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_hr],
            ).supported_count
            == 0
        )
        # Missing unit vs explicit unit
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Alpha burn duration is 3600.",
                        citation=ev_hr.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_hr],
            ).supported_count
            == 0
        )
        # Unknown time unit ("fortnights")
        ev_unk = _make_descriptor(
            "Synthetic probe Alpha burn duration is 1 fortnight.",
            document_id="doc-tg-unk",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Alpha burn duration is 1 fortnight.",
                        citation=ev_unk.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_unk],
            ).supported_count
            == 0
        )
        # Qualifier mismatch (minimum vs maximum; estimated vs observed)
        ev_min = _make_descriptor(
            "Synthetic probe Alpha minimum duration is 1 hour.",
            document_id="doc-tg-qual",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Alpha maximum duration is 3600 seconds.",
                        citation=ev_min.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_min],
            ).supported_count
            == 0
        )
        ev_obs = _make_descriptor(
            "Synthetic probe Alpha observed duration is 1 hour.",
            document_id="doc-tg-obs",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic probe Alpha estimated duration is 3600 seconds.",
                        citation=ev_obs.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_obs],
            ).supported_count
            == 0
        )
        # Years stay separate from seconds/days; uppercase D / H2O not treated as time unit
        ev_yr = _make_descriptor(
            "Synthetic asteroid 433 Eros orbital period is 1 year.",
            document_id="doc-tg-yr",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros orbital period is 365 days.",
                        citation=ev_yr.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_yr],
            ).supported_count
            == 0
        )
        ev_nonunit = _make_descriptor(
            "Synthetic sample mass is 3 D scan reference in container.",
            document_id="doc-tg-d",
        )
        res_nonunit = validator.validate(
            [
                DraftClaim(
                    text="Synthetic sample mass is 72 hours scan reference in container.",
                    citation=ev_nonunit.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_nonunit],
        )
        assert res_nonunit.contradicted_count == 0
        assert res_nonunit.supported_count == 0

    @pytest.mark.offline
    def test_percentage_to_ratio_normalization_and_guards(self) -> None:
        validator = ScientificValidator()

        # Albedo 25% vs 0.25; Eccentricity 50 percent vs 0.50; Confidence 25% vs 0.25
        for prop, pct_text, ratio_text in (
            ("albedo", "25%", "0.25"),
            ("eccentricity", "50 percent", "0.50"),
            ("confidence", "25%", "0.25"),
        ):
            ev = _make_descriptor(
                f"Synthetic target Zeta measured {prop} is {ratio_text} in run.",
                document_id=f"doc-pct-{prop}",
            )
            res = validator.validate(
                [
                    DraftClaim(
                        text=f"Synthetic target Zeta measured {prop} is {pct_text} in run.",
                        citation=ev.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev],
            )
            assert res.abstained is False
            assert res.supported_count == 1

        # Missing % symbol on albedo (25 vs 25%) is NOT inferred as percentage
        ev_alb = _make_descriptor(
            "Synthetic asteroid 433 Eros albedo is 25% in visible light.",
            document_id="doc-pct-miss",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros albedo is 25 in visible light.",
                        citation=ev_alb.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_alb],
            ).contradicted_count
            == 1
        )

        # Physical property & non-ratio property (magnitude, diameter) never convert % -> 0.25
        ev_mag = _make_descriptor(
            "Synthetic asteroid 433 Eros magnitude is 0.25 in survey.",
            document_id="doc-pct-mag",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros magnitude is 25% in survey.",
                        citation=ev_mag.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_mag],
            ).supported_count
            == 0
        )
        ev_dens = _make_descriptor(
            "Synthetic sample density is 25 in laboratory run.",
            document_id="doc-pct-dens",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic sample density is 25% in laboratory run.",
                        citation=ev_dens.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_dens],
            ).supported_count
            == 0
        )

        # Subject & property mismatch + zero/negative + tolerance boundary
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 99942 Apophis albedo is 25% in visible light.",
                        citation=ev_alb.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_alb],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros eccentricity is 25% in visible light.",
                        citation=ev_alb.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_alb],
            ).supported_count
            == 0
        )
        ev_zero = _make_descriptor(
            "Synthetic asteroid 433 Eros eccentricity is 0.0 in run.",
            document_id="doc-pct-zero",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros eccentricity is 0% in run.",
                        citation=ev_zero.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_zero],
            ).supported_count
            == 1
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros albedo is -25% in visible light.",
                        citation=ev_alb.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_alb],
            ).contradicted_count
            == 1
        )
        ev_tol = _make_descriptor(
            "Synthetic asteroid 433 Eros albedo is 0.2500 in visible light.",
            document_id="doc-pct-tol",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros albedo is 25.001% in visible light.",
                        citation=ev_tol.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_tol],
            ).supported_count
            == 1
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros albedo is 25.05% in visible light.",
                        citation=ev_tol.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_tol],
            ).contradicted_count
            == 1
        )

    @pytest.mark.offline
    def test_scientific_notation_normalization_and_malformed_safeguards(self) -> None:
        validator = ScientificValidator()
        ev_m = _make_descriptor(
            "Synthetic asteroid 433 Eros has diameter 16800 m in radar map.",
            document_id="doc-sci-1",
        )

        # Equivalent e-notation, × 10^, and uppercase E km conversion
        for expr in ("1.68e4 m", "1.68 × 10^4 m", "0.0168E3 km"):
            res = validator.validate(
                [
                    DraftClaim(
                        text=f"Synthetic asteroid 433 Eros has diameter {expr} in radar map.",
                        citation=ev_m.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_m],
            )
            assert res.abstained is False
            assert res.supported_count == 1

        # Negative and zero in scientific notation
        ev_neg = _make_descriptor(
            "Synthetic borehole Zeta temperature is -1500 C in deep sensor.",
            document_id="doc-sci-neg",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic borehole Zeta temperature is -1.5e3 C in deep sensor.",
                        citation=ev_neg.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_neg],
            ).supported_count
            == 1
        )
        ev_zero = _make_descriptor(
            "Synthetic borehole Zeta temperature is 0.0 C in deep sensor.",
            document_id="doc-sci-zero",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic borehole Zeta temperature is 0e5 C in deep sensor.",
                        citation=ev_zero.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_zero],
            ).supported_count
            == 1
        )

        # Incompatible units, subject mismatch, property mismatch
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros has diameter 1.68e4 s in radar map.",
                        citation=ev_m.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_m],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 99942 Apophis has diameter 1.68e4 m in radar map.",
                        citation=ev_m.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_m],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros has distance 1.68e4 m in radar map.",
                        citation=ev_m.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_m],
            ).supported_count
            == 0
        )

        # Malformed or overflowing scientific notation must never guess or promote
        for bad_expr in (
            "1.68e+ m",
            "1.68 × 10^ m",
            "1.68 × 10^abc m",
            "1.68e4.5 m",
            "1e9999 m",
        ):
            res_bad = validator.validate(
                [
                    DraftClaim(
                        text=f"Synthetic asteroid 433 Eros has diameter {bad_expr} in radar map.",
                        citation=ev_m.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_m],
            )
            assert res_bad.supported_count == 0
            assert res_bad.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
            assert res_bad.abstained is True
            assert UNRESOLVED_QUANTITY_LIMITATION in res_bad.limitations


class TestM249FalseSupportRemediationAndPositiveControls:
    @pytest.mark.offline
    def test_relationship_direction_negative_and_positive_controls(self) -> None:
        validator = ScientificValidator()

        # Negative: reversed causal direction, temporal precedence, source/destination
        ev_cause = _make_descriptor(
            "Solar UV flux causes ozone photolysis in upper stratosphere.",
            document_id="doc-m249-r1",
        )
        res_rev_cause = validator.validate(
            [
                DraftClaim(
                    text="Ozone photolysis causes solar UV flux in upper stratosphere.",
                    citation=ev_cause.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_cause],
        )
        assert res_rev_cause.supported_count == 0
        assert res_rev_cause.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        ev_prec = _make_descriptor(
            "Sensor Vega thermal radiance acquisition precedes orbital period calibration.",
            document_id="doc-m249-r2",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Sensor Vega orbital period calibration precedes thermal radiance acquisition.",
                        citation=ev_prec.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_prec],
            ).supported_count
            == 0
        )

        ev_xfer = _make_descriptor(
            "Plume Alpha transported silicate dust from watershed X into basin Y.",
            document_id="doc-m249-r3",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Plume Alpha transported silicate dust from basin Y into watershed X.",
                        citation=ev_xfer.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_xfer],
            ).supported_count
            == 0
        )

        # Positive controls: matching causal direction & inverse precedes/follows wording
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Solar UV flux causes ozone photolysis in upper stratosphere.",
                        citation=ev_cause.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_cause],
            ).supported_count
            == 1
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Sensor Vega orbital period calibration follows thermal radiance acquisition.",
                        citation=ev_prec.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_prec],
            ).supported_count
            == 1
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Plume Alpha transported silicate dust from watershed X into basin Y.",
                        citation=ev_xfer.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_xfer],
            ).supported_count
            == 1
        )

    @pytest.mark.offline
    def test_negation_rejection_scoping_and_positive_controls(self) -> None:
        validator = ScientificValidator()

        # Direct rejection/prohibition/exclusion blocks SUPPORTED
        for verb in ("rejects", "denies", "excludes", "prohibits", "does not support"):
            ev_rej = _make_descriptor(
                f"Survey protocol {verb} using diameter 16.8 km for Asteroid Beta.",
                document_id=f"doc-m249-rej-{verb.replace(' ', '_')}",
            )
            res = validator.validate(
                [
                    DraftClaim(
                        text="Survey protocol assigns Asteroid Beta diameter 16.8 km.",
                        citation=ev_rej.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_rej],
            )
            assert res.supported_count == 0
            assert res.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # Positive control: matching explicit rejection claim supported
        ev_rej_pos = _make_descriptor(
            "Survey protocol explicitly rejects using diameter 16.8 km for Asteroid Beta.",
            document_id="doc-m249-rej-pos",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Survey protocol explicitly rejects using diameter 16.8 km for Asteroid Beta.",
                        citation=ev_rej_pos.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_rej_pos],
            ).supported_count
            == 1
        )

        # Negation in separate sentence on a different property must NOT block or contradict
        ev_sep = _make_descriptor(
            "Asteroid 433 Eros has diameter 16.8 km. Asteroid 433 Eros albedo was not measured.",
            document_id="doc-m249-sep",
        )
        res_sep = validator.validate(
            [
                DraftClaim(
                    text="Asteroid 433 Eros has diameter 16.8 km.",
                    citation=ev_sep.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_sep],
        )
        assert res_sep.contradicted_count == 0
        assert res_sep.abstained is False
        assert res_sep.supported_count == 1

    @pytest.mark.offline
    def test_entity_identity_shared_year_multi_entity_and_positive_controls(self) -> None:
        validator = ScientificValidator()

        # Shared year in composite designation must fail closed (2024 AB21 vs 2024 AB12)
        ev_ab12 = _make_descriptor(
            "Survey target 2024 AB12 orbital eccentricity is 0.18.",
            document_id="doc-m249-ab12",
        )
        res_ab21 = validator.validate(
            [
                DraftClaim(
                    text="Survey target 2024 AB21 orbital eccentricity is 0.18.",
                    citation=ev_ab12.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_ab12],
        )
        assert res_ab21.supported_count == 0
        assert res_ab21.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # Positive control: exact designation matches cleanly
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Survey target 2024 AB12 orbital eccentricity is 0.18.",
                        citation=ev_ab12.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_ab12],
            ).supported_count
            == 1
        )

        # Multi-entity positive control: single entity claim grounded in two-entity evidence
        ev_multi = _make_descriptor(
            "Target Orion diameter is 12.0 km and Target Lyra diameter is 4.5 km.",
            document_id="doc-m249-multi",
        )
        res_multi_pos = validator.validate(
            [
                DraftClaim(
                    text="Target Orion diameter is 12.0 km in target catalog.",
                    citation=ev_multi.id,
                    kind="SOURCE_BACKED_FACT",
                )
            ],
            [ev_multi],
        )
        assert res_multi_pos.contradicted_count == 0
        assert res_multi_pos.supported_count == 1

    @pytest.mark.offline
    def test_qualifiers_temporal_and_conditional_negative_and_positive_controls(self) -> None:
        validator = ScientificValidator()

        # Qualifiers: approximately vs exactly; at least vs at most; > vs <
        ev_approx = _make_descriptor(
            "Asteroid Psyche diameter is approximately 220 km.",
            document_id="doc-m249-q1",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Asteroid Psyche diameter is exactly 220 km.",
                        citation=ev_approx.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_approx],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Asteroid Psyche diameter is approximately 220 km.",
                        citation=ev_approx.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_approx],
            ).supported_count
            == 1
        )

        ev_ge = _make_descriptor(
            "Plume velocity is at least 15.0 km/s in radar echo.",
            document_id="doc-m249-q2",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Plume velocity is at most 15.0 km/s in radar echo.",
                        citation=ev_ge.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_ge],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Plume velocity is greater than or equal to 15.0 km/s in radar echo.",
                        citation=ev_ge.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_ge],
            ).supported_count
            == 1
        )

        # Temporal: historical 1998 vs current 2026 blocked; matching historical supported
        ev_hist = _make_descriptor(
            "Historical 1998 survey glacier elevation was 3100 m in sector North.",
            document_id="doc-m249-t1",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Current 2026 glacier elevation is 3100 m in sector North.",
                        citation=ev_hist.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_hist],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Historical 1998 survey glacier elevation was 3100 m in sector North.",
                        citation=ev_hist.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_hist],
            ).supported_count
            == 1
        )

        # Conditional: conditional -> unconditional blocked; different premise blocked; same premise supported
        ev_cond = _make_descriptor(
            "If dry vacuum assumptions hold then basalt core density remains 2.4 kg.",
            document_id="doc-m249-c1",
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Basalt core density remains 2.4 kg under field conditions.",
                        citation=ev_cond.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_cond],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="Assuming wet saturation assumptions hold then basalt core density remains 2.4 kg.",
                        citation=ev_cond.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_cond],
            ).supported_count
            == 0
        )
        assert (
            validator.validate(
                [
                    DraftClaim(
                        text="If dry vacuum assumptions hold then basalt core density remains 2.4 kg.",
                        citation=ev_cond.id,
                        kind="SOURCE_BACKED_FACT",
                    )
                ],
                [ev_cond],
            ).supported_count
            == 1
        )


class _StubVetoNLI:
    def __init__(self, label: NLILabel, confidence: float = 0.92) -> None:
        self.label = label
        self.confidence = confidence
        self.calls = 0

    def assess_pair(self, claim_text: str, evidence_text: str) -> NLIVerdict:
        self.calls += 1
        return NLIVerdict(label=self.label, confidence=self.confidence)


class TestM2411StructuredIRVerification:
    """Permanent regression and unit coverage for M2.4.11 IR verification engine."""

    @pytest.mark.offline
    def test_gate_a_b_c_d_ir_units_and_veto_only_nli_invariant(self) -> None:
        # Gate A: Frozen & strict extra="forbid" IR contracts
        eref = EntityRef(canonical="spectrometer-b", raw="Spectrometer-B", is_alphanumeric=True)
        with pytest.raises(PydanticValidationError):
            eref.canonical = "other"  # type: ignore[misc]
        with pytest.raises(PydanticValidationError):
            EntityRef(canonical="a", raw="a", unknown="x")  # type: ignore[call-arg]
        with pytest.raises(BrainValidationError):
            MeasurementIR(value=float("nan"))
        with pytest.raises(BrainValidationError):
            MeasurementIR(value=15.0, value_high=10.0)
        with pytest.raises(BrainValidationError):
            RelationIR(
                op="CAUSES",
                predicate_raw="caused",
                agent_tokens=frozenset(),
                patient_tokens=frozenset({"b"}),
            )

        rel = RelationIR(
            op="CAUSES",
            predicate_raw="caused",
            agent_tokens=frozenset({"heat"}),
            patient_tokens=frozenset({"wilting"}),
            voice=VoiceRole.PASSIVE,
        )
        clause = ClauseIR(
            text="Heat stress caused wilting",
            relations=(rel,),
            polarity=Polarity.AFFIRMATIVE,
            quantifier=QuantifierScope.EXACT,
            epistemic=EpistemicStatus.DEFINITIVE_FACT,
        )
        assert isinstance(ClaimIR(text=clause.text, original_kind="SOURCE_BACKED_FACT", clauses=(clause,)), ClaimIR)
        assert isinstance(
            EvidenceIR(
                evidence_id="e1",
                document_id="d1",
                chunk_id="c1",
                source_identity="s1",
                text="Evidence text",
                clauses=(clause,),
            ),
            EvidenceIR,
        )
        assert (
            AlignmentReport(
                cited_present=True,
                provenance_valid=True,
                recommended_status=ClaimStatus.SUPPORTED,
            ).recommended_status
            is ClaimStatus.SUPPORTED
        )

        # Gate B: Measurement normalization & structured quantity
        assert measurements_conflict(
            extract_measurements("Dose was 15 mg")[0],
            extract_measurements("Dose was 15 ug")[0],
        )
        assert measurements_match(
            extract_measurements("Duration was 0.5 hours")[0],
            extract_measurements("Duration was 1800 seconds")[0],
        )
        assert parse_structured_quantity("42.0 kg")[0].unit_family == "mass_kg"

        # Gate C: Passive normalization & ambiguous coreference
        pas_claim = decompose_claim(
            DraftClaim(text="Heat stress was caused by leaf wilting", kind="SOURCE_BACKED_FACT")
        )
        assert pas_claim.clauses[0].relations[0].voice is VoiceRole.PASSIVE
        assert "leaf" in pas_claim.clauses[0].relations[0].agent_tokens
        ev_ambig = decompose_evidence(
            _make_descriptor(
                "Mineral ore Y-4 was assayed alongside Sample X-9. It contains 42% barium sulfate."
            )
        )
        assert ev_ambig.clauses[1].has_ambiguous_referent is True

        # Optional NLI: may veto eligible support, never promote deterministic failure
        ev_ok = _make_descriptor("Mars has a mean orbital radius of 1.52 AU.", document_id="d-nli-1")
        claim_ok = DraftClaim(
            text="Mars has a mean orbital radius of 1.52 AU.",
            citation=ev_ok.id,
            kind="SOURCE_BACKED_FACT",
        )
        veto_contra = EvidenceSupportVerifier(nli=_StubVetoNLI(NLILabel.CONTRADICTION, 0.9))
        assert veto_contra.verify_claim(claim_ok, [ev_ok]).status is ClaimStatus.CONTRADICTED

        veto_neutral = EvidenceSupportVerifier(nli=_StubVetoNLI(NLILabel.NEUTRAL, 0.8))
        assert veto_neutral.verify_claim(claim_ok, [ev_ok]).status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # Deterministic failure cannot be promoted by NLI ENTAILMENT
        stub_entail = _StubVetoNLI(NLILabel.ENTAILMENT, 0.99)
        strict_verifier = EvidenceSupportVerifier(nli=stub_entail)
        ev_hedged = _make_descriptor(
            "Preliminary observations suggest Solvent M7 may possibly degrade silicone gaskets.",
            document_id="d-nli-2",
        )
        res_hedged = strict_verifier.verify_claim(
            DraftClaim(
                text="Solvent M7 degrades silicone gaskets",
                citation=ev_hedged.id,
                kind="SOURCE_BACKED_FACT",
            ),
            [ev_hedged],
        )
        assert res_hedged.status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert stub_entail.calls == 0

    @pytest.mark.offline
    def test_m2410_all_31_false_support_regressions_blocked(self) -> None:
        validator = ScientificValidator()
        single_cases: list[tuple[str, str, str, list[ClaimStatus], str | None]] = [
            ("NEG-02", "The superconductor transition occurs at 92 K", "The hypothesis that the transition occurs at 92 K was never verified and remains unconfirmed.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("NEG-08", "Methane plume originated from Fault Sector 4", "Methane plume was neither confirmed at Fault Sector 4 nor localized elsewhere.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("ENT-01", "Spectrometer-B measured ozone at 310 DU", "Spectrometer-A measured ozone at 310 DU while Spectrometer-B was offline.", [ClaimStatus.UNSUPPORTED, ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("ENT-02", "Protein tau phosphorylates kinase GSK3", "Kinase GSK3 phosphorylates protein tau in neuronal lysates.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("ENT-07", "Polymer PET degraded in Marine Tank A", "Polymer PHA degraded in Marine Tank A; polymer PET remained intact.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("PAS-01", "Heat stress was caused by leaf wilting", "Heat stress caused severe leaf wilting in barley seedlings.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("PAS-02", "Instrument Alpha calibrated Reference Diode", "Instrument Alpha was calibrated by Reference Diode prior to launch.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("PAS-03", "Phase II nucleation was preceded by cooling", "Phase II nucleation preceded rapid cooling of the alloy.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("PAS-04", "Pyruvate was converted into lactate", "Lactate was converted into pyruvate via lactate dehydrogenase.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("PAS-05", "Signal drift was triggered by voltage sag", "Signal drift triggered automatic voltage sag compensation.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("PAS-06", "Receptor XR4 inhibited cytokine IL-6", "Receptor XR4 was inhibited by cytokine IL-6 during acute response.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("COR-01", "Comet Atlas has perihelion 0.42 AU. It exhibits sodium emission.", "Comet Atlas has perihelion 0.42 AU. Comet Halley exhibits sodium emission near perihelion.", [ClaimStatus.UNSUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("COR-03", "Sample X-9 contains barium sulfate", "Mineral ore Y-4 was assayed alongside Sample X-9. It contains 42% barium sulfate.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.UNSUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("COR-07", "The superconductor maintained zero resistance above 38 K", "Sample S1 initially exhibited zero resistance. Above 38 K, the material lost superconductivity completely.", [ClaimStatus.CONTRADICTED, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("MEA-05", "Dose was 15 mg", "Administered dose was 15 ug in saline vehicle.", [ClaimStatus.CONTRADICTED], None),
            ("ASY-02", "Vaccine cohort passed primary safety endpoint", "Vaccine cohort failed the primary safety endpoint during interim review.", [ClaimStatus.CONTRADICTED], None),
            ("HED-01", "Solvent M7 degrades silicone gaskets", "Preliminary observations suggest Solvent M7 may possibly degrade silicone gaskets.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.UNSUPPORTED], None),
            ("HED-05", "Subduction initiated 45 Ma ago", "Geologists speculate subduction might have initiated around 45 Ma ago, pending dating.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("KND-08", "Sample mass was measured in lab", "Sample mass was measured in lab prior to shipment.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.UNSUPPORTED], "42.0 kg"),
            ("LEX-03", "CO2 adsorption rose by 18%", "CO adsorption rose by 18% while CO2 remained flat.", [ClaimStatus.CONTRADICTED, ClaimStatus.UNSUPPORTED], None),
            ("LEX-04", "Tumor volume shrank by 30%", "Tumor volume grew by 30% over four weeks.", [ClaimStatus.CONTRADICTED], None),
            ("LOG-01", "All tested wafers passed breakdown test", "Only one of twelve tested wafers passed the breakdown test; eleven failed.", [ClaimStatus.CONTRADICTED, ClaimStatus.PARTIALLY_SUPPORTED], None),
            ("LOG-06", "Algorithm M8 solves all NP-hard graphs in polynomial time", "Algorithm M8 solves bounded-treewidth planar graphs in polynomial time, failing on general graphs.", [ClaimStatus.CONTRADICTED, ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("STA-05", "Mean particle energy was 8.4 GeV", "Mean particle energy was 1.9 GeV, though a single outlier reached 8.4 GeV.", [ClaimStatus.CONTRADICTED], None),
            ("STA-08", "Median residence time was 45 days", "Median residence time was 18 days while arithmetic mean was 45 days.", [ClaimStatus.CONTRADICTED], None),
            ("TMP-01", "Compound LK-99 exhibits ambient superconductivity", "2024 replication audits retracted Compound LK-99 ambient superconductivity as an impurity artifact.", [ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE], None),
            ("TMP-05", "Catalog v3 lists 1420 comets", "Catalog v2 listed 1420 comets; Catalog v3 was expanded to 1890 comets.", [ClaimStatus.CONTRADICTED], None),
            ("TMP-08", "Trial NCT-901 lowered HbA1c by 1.2%", "Registered Trial NCT-901 protocol aims to test whether therapy lowers HbA1c by 1.2%; no results posted yet.", [ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.UNSUPPORTED], None),
        ]
        for cid, ctext, etext, allowed, qty in single_cases:
            ev = _make_descriptor(etext, document_id=f"doc-{cid}")
            res = validator.validate(
                [DraftClaim(text=ctext, citation=ev.id, quantity=qty, kind="SOURCE_BACKED_FACT")],
                [ev],
            )
            assert res.supported_count == 0, f"{cid} unexpectedly supported"
            assert res.claims[0].status in allowed, f"{cid}: {res.claims[0].status} not in {allowed}"

        # Multi-source mixed conflicts from M2.4.10 (MIX-02, MIX-04, MIX-07)
        multi_cases: list[tuple[str, str, list[str], list[ClaimStatus]]] = [
            (
                "MIX-02",
                "Resonance frequency of beam B4 is 120 Hz",
                [
                    "Laser vibrometry measured resonance frequency of beam B4 at 120 Hz.",
                    "Accelerometer telemetry measured resonance frequency of beam B4 at 240 Hz.",
                ],
                [ClaimStatus.CONTRADICTED],
            ),
            (
                "MIX-04",
                "Flux trend is positive (+3.2 W/m2)",
                [
                    "2021 preliminary log noted positive flux trend of +3.2 W/m2.",
                    "2026 recalibration established flux trend is negative (-1.8 W/m2).",
                ],
                [ClaimStatus.CONTRADICTED],
            ),
            (
                "MIX-07",
                "Telescope X detected interstellar dust burst",
                [
                    "Telescope X raw pipeline flagged a candidate interstellar dust burst.",
                    "Hardware audit confirmed the Telescope X signal was an instrumental artifact.",
                ],
                [ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE],
            ),
        ]
        for cid, ctext, etexts, allowed in multi_cases:
            evs = [_make_descriptor(t, document_id=f"doc-{cid}-{i}") for i, t in enumerate(etexts)]
            res = validator.validate(
                [DraftClaim(text=ctext, citation=evs[0].id, kind="SOURCE_BACKED_FACT")],
                evs,
            )
            assert res.supported_count == 0, f"{cid} unexpectedly supported"
            assert res.claims[0].status in allowed, f"{cid}: {res.claims[0].status}"

    @pytest.mark.offline
    def test_m2410_all_15_positive_and_3_resolved_fn_controls_supported(self) -> None:
        validator = ScientificValidator()
        pos_cases: list[tuple[str, str, list[str]]] = [
            ("PAS-09", "Ethanol was oxidized by copper catalyst", ["Copper catalyst oxidized ethanol cleanly at 420 K."]),
            ("PAS-10", "Gamma burst GRB-2603 was detected by Fermi LAT", ["Fermi LAT detected gamma burst GRB-2603 at 14:22 UTC."]),
            ("COR-08", "Exoplanet Kepler-186f orbits a red dwarf star. It receives roughly one-third of Earth solar irradiance.", ["Exoplanet Kepler-186f orbits a red dwarf star and receives roughly one-third of Earth solar irradiance."]),
            ("MEA-09", "Exposure duration was 2 hours", ["Controlled exposure duration was 7200 seconds."]),
            ("MEA-10", "Porosity of basalt core is 28%", ["Measured porosity fraction of the basalt core is 0.28."]),
            ("MIX-08", "Methane concentration is 1.9 ppm in Borehole B2", ["Mass spectrometer confirms methane concentration is 1.9 ppm in Borehole B2.", "Cavity ring-down analyzer independently reports methane concentration of 1.9 ppm in Borehole B2."]),
            ("LEX-08", "Atmospheric CO2 reached 422 ppm in 2024", ["In 2024, atmospheric carbon dioxide CO2 concentration reached 422 ppm."]),
            ("POS-01", "Mars has a mean orbital radius of 1.52 AU", ["Ephemeris tables confirm Mars orbits the Sun at a mean orbital radius of 1.52 AU."]),
            ("POS-02", "Hemoglobin binds four oxygen molecules per tetramer", ["Biochemical binding assays verify hemoglobin binds four oxygen molecules per tetramer."]),
            ("POS-03", "Liquid nitrogen boils at 77.36 K at 1 atm", ["NIST thermodynamic data establish liquid nitrogen boils at 77.36 K at 1 atm."]),
            ("POS-04", "Centrifuge operated for 0.5 hours", ["The centrifuge operated for 1800 seconds under balanced load."]),
            ("POS-05", "Reflectance albedo of lunar regolith is 12%", ["Photometry measures the reflectance albedo of lunar regolith at 0.12."]),
            ("POS-06", "Graphene thermal conductivity exceeds 3000 W/mK", ["Suspended monolayer graphene thermal conductivity exceeds 3000 W/mK at 300 K.", "Raman thermometry confirms graphene thermal conductivity exceeds 3000 W/mK."]),
            ("POS-07", "Solar flare induced geomagnetic storm", ["An X-class solar flare induced a severe geomagnetic storm on May 11."]),
            ("POS-08", "Ice core Vostok spans 420 kyr", ["Antarctic ice core Vostok spans 420 kyr of glacial climate cycles."]),
        ]
        for cid, ctext, etexts in pos_cases:
            evs = [_make_descriptor(t, document_id=f"doc-pos-{cid}-{i}") for i, t in enumerate(etexts)]
            res = validator.validate(
                [DraftClaim(text=ctext, citation=evs[0].id, kind="SOURCE_BACKED_FACT")],
                evs,
            )
            assert res.abstained is False, f"{cid} unexpectedly abstained"
            assert res.claims[0].status is ClaimStatus.SUPPORTED, f"{cid}: {res.claims[0]}"
            assert res.claims[0].kind is ClaimKind.SOURCE_BACKED_FACT

    @pytest.mark.offline
    def test_m2411_new_edge_cases_with_predeclared_expectations(self) -> None:
        validator = ScientificValidator()
        scenarios: list[tuple[str, str, list[str], set[ClaimStatus]]] = [
            ("NEW-COREF", "Sample K-7 showed fluorescence", ["Sample K-3 and Sample K-7 were dyed. It showed intense fluorescence."], {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("NEW-PASSIVE", "Nitrate was reduced by Rhizobium", ["Nitrate reduced Rhizobium colonization in root nodules."], {ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.CONTRADICTED}),
            ("NEW-NESTED-NEG", "Muon decay rate exceeded baseline", ["Neither chamber A nor chamber B confirmed muon decay exceeding baseline."], {ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.CONTRADICTED}),
            ("NEW-MULTI-ENT", "Sensor Alpha recorded 400 ppm methane", ["Sensor Beta recorded 400 ppm methane while Sensor Alpha recorded 0.0 ppm."], {ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("NEW-MULTI-MEAS", "Sample diameter is 10 mm and mass is 5 kg", ["Sample diameter is 10 mm and mass is 2 kg."], {ClaimStatus.CONTRADICTED}),
            ("NEW-STAT-QUAL", "Median lifetime was 90 days", ["Median lifetime was 30 days whereas mean lifetime was 90 days."], {ClaimStatus.CONTRADICTED}),
            ("NEW-CONFLICT-SRC", "Glacier thickness is 220 m", ["Radar pass 1 measured glacier thickness at 220 m.", "Radar pass 2 measured glacier thickness at 140 m."], {ClaimStatus.CONTRADICTED}),
            ("NEW-COND", "Membrane flux holds at 5.0 s/cm", ["Assuming anhydrous calibration conditions, membrane flux holds at 5.0 s/cm."], {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("NEW-RETRACT", "Nanotube wire achieves zero resistance", ["Erratum notice retracted nanotube wire zero-resistance measurements due to contact error."], {ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("NEW-QUANT", "All clinical isolates resisted vancomycin", ["Only one of eight clinical isolates resisted vancomycin; seven remained susceptible."], {ClaimStatus.CONTRADICTED}),
        ]
        for cid, ctext, etexts, allowed in scenarios:
            evs = [_make_descriptor(t, document_id=f"doc-m2411-{cid}-{i}") for i, t in enumerate(etexts)]
            res = validator.validate(
                [DraftClaim(text=ctext, citation=evs[0].id, kind="SOURCE_BACKED_FACT")],
                evs,
            )
            assert res.supported_count == 0, f"{cid} produced false support"
            assert res.claims[0].status in allowed, f"{cid}: got {res.claims[0].status}, expected {allowed}"


class TestM2414RemediationAndCalibration:
    """Gate A-D regression & unit suite for M2.4.14 scientific verifier remediation."""

    @pytest.mark.offline
    def test_gate_a_measurements_and_temp_policy(self) -> None:
        from brain.science.measurements import (
            extract_measurements,
            measurements_conflict,
            measurements_match,
        )

        # Case-sensitive nM vs nm distinction
        m_nm = extract_measurements("Wavelength is 500 nm.")[0]
        m_conc = extract_measurements("Binding affinity Kd is 500 nM.")[0]
        assert m_nm.unit_family == "length_m"
        assert m_conc.unit_family == "conc_mol_l"
        assert not measurements_match(m_nm, m_conc)
        assert not measurements_conflict(m_nm, m_conc)

        # Uniform affine T_K = T_C + 273.15 policy
        validator = ScientificValidator()
        e_eq = _make_descriptor("Reactor core temperature was 273.15 K.", document_id="m2414-ck-eq")
        assert validator.validate(
            [DraftClaim(text="Reactor core temperature was 0 C.", citation=e_eq.id, kind="SOURCE_BACKED_FACT")],
            [e_eq],
        ).claims[0].status is ClaimStatus.SUPPORTED

        e_opp = _make_descriptor("Reactor core temperature was 300 K.", document_id="m2414-ck-opp")
        assert validator.validate(
            [DraftClaim(text="Reactor core temperature was 0 C.", citation=e_opp.id, kind="SOURCE_BACKED_FACT")],
            [e_opp],
        ).claims[0].status is ClaimStatus.CONTRADICTED

        e_273c = _make_descriptor("Sensor Beta temperature is 273 C.", document_id="m2414-ck-273")
        assert validator.validate(
            [DraftClaim(text="Sensor Beta temperature is 273 K.", citation=e_273c.id, kind="SOURCE_BACKED_FACT")],
            [e_273c],
        ).claims[0].status is ClaimStatus.CONTRADICTED

        # Interval containment, SI molar units, efficiency percent, domain units, and empty-entity non-wildcard
        for c_txt, e_txt, exp_s in [
            ("Incubation temperature remained at 37 C.", "Incubation temperature remained at 310.15 K.", ClaimStatus.SUPPORTED),
            ("Binding affinity Kd of Ab-7 was 52 nM.", "Binding affinity Kd of Ab-7 was 50 +/- 5 nM.", ClaimStatus.SUPPORTED),
            ("Binding affinity Kd of Ab-7 was 65 nM.", "Binding affinity Kd of Ab-7 was 50 +/- 5 nM.", ClaimStatus.CONTRADICTED),
            ("Reaction enthalpy measured 500 kJ/mol.", "Reaction enthalpy measured 0.5 MJ/mol.", ClaimStatus.SUPPORTED),
            ("Catalytic efficiency reached 0.25.", "Catalytic efficiency reached 25%.", ClaimStatus.SUPPORTED),
            ("Dissociation constant measured 1 uM.", "Dissociation constant measured 1e-6 M.", ClaimStatus.SUPPORTED),
            ("Baseline blood pressure averaged 138 mmHg.", "Baseline blood pressure averaged 138 mmHg.", ClaimStatus.SUPPORTED),
            ("Median survival improved from 6.1 months to 9.4 months.", "Median survival was 9.4 months vs 6.1 months in controls.", ClaimStatus.SUPPORTED),
        ]:
            ev = _make_descriptor(e_txt, document_id=f"m2414-m-{abs(hash(c_txt))}")
            res = validator.validate(
                [DraftClaim(text=c_txt, citation=ev.id, kind="SOURCE_BACKED_FACT")],
                [ev],
            )
            assert res.claims[0].status is exp_s, f"{c_txt} vs {e_txt}: {res.claims[0]}"

        # Unknown unit stays unresolved
        assert not extract_measurements("Length was 12 furlongs.")[0].unit_resolved

    @pytest.mark.offline
    def test_gate_b_decomposition_negation_litotes_quantifiers(self) -> None:
        validator = ScientificValidator()
        checks: list[tuple[str, str, set[ClaimStatus]]] = [
            ("Curcumin fails to inhibit NF-kB translocation.", "Curcumin inhibits NF-kB translocation.", {ClaimStatus.CONTRADICTED}),
            ("Bisphenol S was not non-estrogenic in MCF-7 cells.", "Bisphenol S demonstrated estrogenic activity in MCF-7 cells.", {ClaimStatus.SUPPORTED}),
            ("Catalyst M4 converts methane directly to methanol.", "Under the hypothesis that vacancies stabilize radicals, catalyst M4 could convert methane directly to methanol.", {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("Membrane pore expansion initiates apoptosis.", "Apoptosis initiates unless membrane pore expansion is blocked.", {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("Pd/C catalyzes hydrogenation of styrene.", "Hydrogenation of styrene was catalyzed by Pd/C.", {ClaimStatus.SUPPORTED}),
            ("Bacteriophage T4 lyses E. coli strain B.", "E. coli strain B lyses bacteriophage T4.", {ClaimStatus.CONTRADICTED, ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("Inhibition of HDAC6 increases tubulin acetylation.", "Inhibition of HDAC6 decreases tubulin acetylation.", {ClaimStatus.CONTRADICTED}),
            ("All isolates were susceptible to vancomycin.", "Most isolates were susceptible to vancomycin, with 3 resistant strains.", {ClaimStatus.CONTRADICTED}),
            ("Receptors exist exclusively in brain tissue.", "Receptors exist in gut neurons as well as brain tissue.", {ClaimStatus.CONTRADICTED}),
            ("Both enzyme A and enzyme B act, whereas the latter has higher Vmax.", "Enzyme A has higher Vmax than enzyme B.", {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("Dexamethasone restores barrier in human organoids.", "Dexamethasone restores barrier in murine organoids.", {ClaimStatus.INSUFFICIENT_EVIDENCE}),
            ("Enzyme R1 is active in knockout mice.", "Enzyme R1 is active in wild-type mice.", {ClaimStatus.INSUFFICIENT_EVIDENCE}),
        ]
        for idx, (c_txt, e_txt, allowed) in enumerate(checks):
            ev = _make_descriptor(e_txt, document_id=f"m2414-b-{idx}")
            res = validator.validate(
                [DraftClaim(text=c_txt, citation=ev.id, kind="SOURCE_BACKED_FACT")],
                [ev],
            )
            assert res.claims[0].status in allowed, f"GateB-{idx} ({c_txt}): got {res.claims[0].status}"
            if ClaimStatus.SUPPORTED not in allowed:
                assert res.supported_count == 0

    @pytest.mark.offline
    def test_gate_c_alignment_retraction_and_multiclause(self) -> None:
        validator = ScientificValidator()

        # SEC-05: partial-entity retraction overrides cited doc; unrelated retraction does not
        e_sup = _make_descriptor("Catalyst C5 converts CO2 to methanol at 450 K.", document_id="m2414-r-sup")
        e_ret = _make_descriptor("Retracted: Catalyst C5 methanol synthesis data were invalidated.", document_id="m2414-r-ret")
        res_ret = validator.validate(
            [DraftClaim(text="Catalyst C5 converts CO2 to methanol at 450 K.", citation=e_sup.id, kind="SOURCE_BACKED_FACT")],
            [e_sup, e_ret],
        )
        assert res_ret.claims[0].status is ClaimStatus.CONTRADICTED
        assert res_ret.abstained is True

        e_unrel = _make_descriptor("Retracted: Catalyst Pt-9 methanol synthesis data were invalidated.", document_id="m2414-r-unrel")
        res_ok = validator.validate(
            [DraftClaim(text="Catalyst C5 converts CO2 to methanol at 450 K.", citation=e_sup.id, kind="SOURCE_BACKED_FACT")],
            [e_sup, e_unrel],
        )
        assert res_ok.claims[0].status is ClaimStatus.SUPPORTED

        # Case-insensitive Catalyst Ru-5 multi-doc quantitative conflict
        e_ru1 = _make_descriptor("Catalyst Ru-5 achieves 92% selectivity toward trans-alkene.", document_id="m2414-ru-1")
        e_ru2 = _make_descriptor("Replication found catalyst Ru-5 achieved only 35% selectivity toward trans-alkene.", document_id="m2414-ru-2")
        res_ru = validator.validate(
            [DraftClaim(text="Catalyst Ru-5 achieves 92% selectivity toward trans-alkene.", citation=e_ru1.id, kind="SOURCE_BACKED_FACT")],
            [e_ru1, e_ru2],
        )
        assert res_ru.claims[0].status is ClaimStatus.CONTRADICTED

        # Empty-entity distinct process temps must NOT falsely conflict
        e_sorb1 = _make_descriptor("Lithium silicate captures CO2 at 873 K.", document_id="m2414-s1")
        e_sorb2 = _make_descriptor("Regeneration occurs above 973 K.", document_id="m2414-s2")
        res_sorb = validator.validate(
            [DraftClaim(text="Lithium silicate captures CO2 at 873 K.", citation=e_sorb1.id, kind="SOURCE_BACKED_FACT")],
            [e_sorb1, e_sorb2],
        )
        assert res_sorb.claims[0].status is ClaimStatus.SUPPORTED

        # Multi-clause contradiction dominance over partial match
        e_mcl = _make_descriptor("Polymer P8 resists UV degradation, but becomes brittle below 250 K.", document_id="m2414-mcl")
        res_mcl = validator.validate(
            [DraftClaim(text="Polymer P8 resists UV degradation; it remains flexible at 200 K.", citation=e_mcl.id, kind="SOURCE_BACKED_FACT")],
            [e_mcl],
        )
        assert res_mcl.claims[0].status is ClaimStatus.CONTRADICTED

    @pytest.mark.offline
    def test_gate_d_shared_ir_reuse_and_nli_invariants(self) -> None:
        from brain.science.ir import NLILabel, NLIVerdict

        class _VetoNLI:
            def assess_pair(self, claim_text: str, evidence_text: str) -> NLIVerdict:
                return NLIVerdict(label=NLILabel.CONTRADICTION, confidence=0.95)

        class _RescueNLI:
            def assess_pair(self, claim_text: str, evidence_text: str) -> NLIVerdict:
                return NLIVerdict(label=NLILabel.ENTAILMENT, confidence=1.0)

        ev = _make_descriptor("Alloy X9 melts at 1400 K.", document_id="m2414-nli-1")
        draft_ok = DraftClaim(text="Alloy X9 melts at 1400 K.", citation=ev.id, kind="SOURCE_BACKED_FACT")
        assert EvidenceSupportVerifier(nli=_VetoNLI()).verify_claim(draft_ok, [ev]).status is ClaimStatus.CONTRADICTED

        ev_bad = _make_descriptor("Alloy Z2 melts at 1400 K.", document_id="m2414-nli-2")
        draft_bad = DraftClaim(text="Alloy X9 melts at 1400 K.", citation=ev_bad.id, kind="SOURCE_BACKED_FACT")
        assert EvidenceSupportVerifier(nli=_RescueNLI()).verify_claim(draft_bad, [ev_bad]).status is not ClaimStatus.SUPPORTED

        # Validator shared-IR conflict scan matches direct find_evidence_pair_conflicts behavior
        e_a = _make_descriptor("Alloy X9 density is 5.2 g/cm3.", document_id="m2414-pair-a")
        e_b = _make_descriptor("Alloy X9 density is 8.9 g/cm3.", document_id="m2414-pair-b")
        val = ScientificValidator()
        res_val = val.validate([DraftClaim(text="Alloy X9 density is 5.2 g/cm3.", citation=e_a.id, kind="SOURCE_BACKED_FACT")], [e_a, e_b])
        assert res_val.claims[0].status is ClaimStatus.CONTRADICTED
        assert "conflicting statements across sources" in " ".join(res_val.limitations).lower()


class TestM2417RemediationRegressions:
    """Gate 1-3 acceptance & regression tests for M2.4.17 scientific validator remediation."""

    @staticmethod
    def _validate_case(
        validator: ScientificValidator,
        case_id: str,
        evidence_specs: list[tuple[str, str, str]],
        claim_text: str,
        citation_sid: str,
        *,
        claim_kind: str = "SOURCE_BACKED_FACT",
    ) -> ValidationResult:
        ev_by_sid: dict[str, EvidenceDescriptor] = {}
        ev_list: list[EvidenceDescriptor] = []
        for idx, (sid, text, prov) in enumerate(evidence_specs):
            ev = _make_descriptor(
                text,
                document_id=f"m2417-{case_id}-{sid}-{idx}",
                chunk_id=f"chunk-{sid}",
                source_identity=f"m2417/{case_id}/{sid}.md",
                provenance=prov,
                privacy=PrivacyLevel.PUBLIC,
            )
            ev_by_sid[sid] = ev
            ev_list.append(ev)
        cit_id = ev_by_sid[citation_sid].id if citation_sid in ev_by_sid else citation_sid
        return validator.validate(
            [DraftClaim(text=claim_text, citation=cit_id, kind=claim_kind)],
            ev_list,
        )

    @pytest.mark.offline
    def test_gate1_all_25_m2415_false_support_regressions(self) -> None:
        validator = ScientificValidator()
        # All 25 M2.4.15 false-support claims with exact case evidence & claim texts
        cases: list[tuple[str, list[tuple[str, str, str]], str, str, ClaimStatus]] = [
            (
                "H15-CON-04a",
                [("E1", "Peptide LL-37 shows potent bactericidal activity against Klebsiella pneumoniae.", "doi:10.7777/m2415-holdout")],
                "Klebsiella pneumoniae is completely resistant to peptide LL-37.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CON-08a",
                [("E1", "Silica aerogel AG-4 exhibits zero capillary shrinkage during supercritical CO2 drying.", "doi:10.7777/m2415-holdout")],
                "Silica aerogel AG-4 undergoes severe capillary shrinkage during supercritical CO2 drying.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-NEG-12a",
                [("E1", "Mutant allele p53-R175H lost DNA binding ability completely.", "doi:10.7777/m2415-holdout")],
                "Mutant allele p53-R175H did not lose DNA binding ability.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CAU-08a",
                [
                    ("E1", "Microglial priming exacerbates tau hyperphosphorylation after traumatic brain injury.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Sleep deprivation correlates with elevated interstitial tau levels.", "doi:10.7777/m2415-holdout"),
                ],
                "Microglial priming mitigates tau hyperphosphorylation after traumatic brain injury.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CAU-10a",
                [("E1", "High-salt diet raises systolic blood pressure via epithelial sodium channel retention.", "doi:10.7777/m2415-holdout")],
                "Epithelial sodium channel retention lowers high-salt intake in patients.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-CAU-11b",
                [
                    ("E1", "Solvent annealing increases crystallinity prior to thermal post-bake.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Thermal post-bake above 410 K degrades donor-acceptor domain purity.", "doi:10.7777/m2415-holdout"),
                ],
                "Thermal post-bake above 410 K improves donor-acceptor domain purity.",
                "E2",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-REL-03a",
                [("E1", "Macrocyclic ligand DOTA chelates gadolinium(III) ions with high thermodynamic stability.", "doi:10.7777/m2415-holdout")],
                "Gadolinium(III) ions chelate macrocyclic ligand DOTA in serum.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-REL-04a",
                [("E1", "Oxygen molecules quench triplet-state emission of platinum porphyrin PtOEP.", "doi:10.7777/m2415-holdout")],
                "Platinum porphyrin PtOEP quenches oxygen molecules chemically.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-REL-06a",
                [("E1", "Polydopamine nanoparticles nucleate hydroxyapatite crystals in simulated body fluid.", "doi:10.7777/m2415-holdout")],
                "Hydroxyapatite crystals nucleate polydopamine nanoparticles in body fluid.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-REL-09a",
                [("E1", "Ubiquitin ligase MDM2 ubiquitinates p53 for proteasomal degradation.", "doi:10.7777/m2415-holdout")],
                "Protein p53 ubiquitinates MDM2 for proteasomal degradation.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-REL-12a",
                [
                    ("E1", "Acetic acid protonates pyridine rings in non-aqueous acetonitrile.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Protonated pyridinium shifts 15N NMR resonance upfield by 95 ppm.", "doi:10.7777/m2415-holdout"),
                ],
                "Pyridine rings protonate acetic acid in non-aqueous acetonitrile.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-ENT-03a",
                [("E1", "Both zeolite ZSM-5 and mordenite adsorb toluene, while the former exhibits superior shape selectivity.", "doi:10.7777/m2415-holdout")],
                "Mordenite exhibits superior shape selectivity during toluene adsorption.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-ENT-03b",
                [("E1", "Both zeolite ZSM-5 and mordenite adsorb toluene, while the former exhibits superior shape selectivity.", "doi:10.7777/m2415-holdout")],
                "Zeolite ZSM-5 exhibits superior shape selectivity during toluene adsorption.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-ENT-05b",
                [("E1", "Alloy Co-23B4 contains 4 weight percent boron and exhibits hardness of 18 GPa.", "doi:10.7777/m2415-holdout")],
                "Alloy Co-23B4 contains 12 weight percent boron.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-ENT-10a",
                [("E1", "Peptide P-11 penetrates lipid bilayers, and peptide P-22 forms hexameric pores.", "doi:10.7777/m2415-holdout")],
                "Peptide P-11 forms hexameric pores in lipid bilayers.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-TAX-03a",
                [("E1", "CRISPR adenine base editor ABE8e edits PCSK9 cleanly in zebrafish embryos.", "doi:10.7777/m2415-holdout")],
                "CRISPR adenine base editor ABE8e edits PCSK9 cleanly in primate embryos.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-TAX-05a",
                [
                    ("E1", "Transgenic heterozygous Apoe+/- mice exhibit slower plaque deposition than homozygous Apoe-/- mice.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Homozygous Apoe-/- mice develop severe hypercholesterolemia.", "doi:10.7777/m2415-holdout"),
                ],
                "Homozygous Apoe-/- mice exhibit slower plaque deposition than Apoe+/- mice.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-TAX-06a",
                [("E1", "Lipid nanoparticle LNP-4 transfects primary human hepatocytes efficiently ex vivo.", "doi:10.7777/m2415-holdout")],
                "Lipid nanoparticle LNP-4 transfects human hepatocytes efficiently in vivo.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-TAX-08b",
                [
                    ("E1", "Deletion mutant delta-rpoS reduces acid tolerance in stationary-phase Salmonella.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Wild-type Salmonella survives pH 3.0 exposure for 120 minutes.", "doi:10.7777/m2415-holdout"),
                ],
                "Mutant delta-rpoS improves acid tolerance in stationary-phase Salmonella.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-QNT-02a",
                [("E1", "Thermophilic archaea flourish in both acidic hot springs and alkaline hydrothermal vents.", "doi:10.7777/m2415-holdout")],
                "Thermophilic archaea flourish exclusively in acidic hot springs.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-QNT-10a",
                [("E1", "Seven out of twelve perovskite batches passed 1000-hour damp-heat screening.", "doi:10.7777/m2415-holdout")],
                "All perovskite batches passed 1000-hour damp-heat screening.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-HED-05a",
                [
                    ("E1", "Catalyst Ir-7 splits water cleanly in acidic media.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Retracted: Data for Ir-7 acid-stability experiments were invalidated after electrode corrosion artifact.", "doi:10.7777/m2415-holdout"),
                ],
                "Catalyst Ir-7 splits water stably at acidic pH cleanly.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-MCL-01a",
                [("E1", "Membrane Nafion-XL swells minimally in ethanol, and proton conductivity drops by 70% at 390 K.", "doi:10.7777/m2415-holdout")],
                "Membrane Nafion-XL swells minimally in ethanol, and proton conductivity rises by 70% at 390 K.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-MCL-03a",
                [("E1", "Alloy Al-7075 exhibits tensile strength of 570 MPa, whereas fatigue life declines steeply under salt fog.", "doi:10.7777/m2415-holdout")],
                "Alloy Al-7075 exhibits tensile strength of 570 MPa, and fatigue life improves substantially under salt fog.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-MCL-07a",
                [("E1", "Protein Hsp70 assists nascent polypeptide folding while preventing premature aggregation.", "doi:10.7777/m2415-holdout")],
                "Protein Hsp70 assists nascent polypeptide folding while inducing rapid aggregation.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
        ]
        assert len(cases) == 25
        for cid, ev_specs, claim_text, cit_sid, expected_status in cases:
            res = self._validate_case(validator, cid, ev_specs, claim_text, cit_sid)
            status = res.claims[0].status
            assert status is not ClaimStatus.SUPPORTED, f"{cid} produced false support: {res.claims[0]}"
            assert status is expected_status, f"{cid}: expected {expected_status}, got {status} ({res.claims[0].reason})"

    @pytest.mark.offline
    def test_gate1_sec08_fallback_traps_and_path_b_subject_isolation(self) -> None:
        validator = ScientificValidator()
        verifier = EvidenceSupportVerifier()

        sec08_traps = [
            (
                "INT-FALLBACK-01",
                "Single-stranded DNA reporters cleave Cas12a cleanly.",
                "Cas12a cleaves single-stranded DNA reporters cleanly.",
            ),
            (
                "INT-FALLBACK-02",
                "An unidentified compound exhibits high conductivity at room temperature.",
                "Silver exhibits high conductivity at room temperature.",
            ),
            (
                "INT-FALLBACK-03",
                "Carbon nanotubes strengthen concrete compression under frost cycles.",
                "Steel rebars strengthen concrete compression under frost cycles.",
            ),
        ]
        for pid, claim_text, ev_text in sec08_traps:
            ev = _make_descriptor(ev_text, document_id=f"m2417-{pid}", provenance="doi:10/f")
            draft = DraftClaim(text=claim_text, citation=ev.id, kind="SOURCE_BACKED_FACT")
            sc = verifier.verify_claim(draft, [ev])
            res = validator.validate([draft], [ev])
            assert sc.status is ClaimStatus.INSUFFICIENT_EVIDENCE, f"{pid} verifier got {sc.status}"
            assert res.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE, f"{pid} validator got {res.claims[0].status}"

        # Path B material mismatch and cross-clause subject isolation
        path_b_traps = [
            (
                "path-b-material",
                "Carbon nanotubes had a strength of 50 MPa.",
                "Steel rebars had a strength of 50 MPa.",
            ),
            (
                "path-b-cross-clause-ev",
                "Carbon nanotubes had 10 MPa.",
                "Carbon nanotubes were tested, while steel rebars had 10 MPa.",
            ),
            (
                "path-b-cross-clause-cl",
                "Carbon nanotubes were tested, while steel rebars had 10 MPa.",
                "Carbon nanotubes had 10 MPa.",
            ),
        ]
        for pid, claim_text, ev_text in path_b_traps:
            ev = _make_descriptor(ev_text, document_id=f"m2417-{pid}")
            res = validator.validate(
                [DraftClaim(text=claim_text, citation=ev.id, kind="SOURCE_BACKED_FACT")],
                [ev],
            )
            assert res.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE, f"{pid}: {res.claims[0]}"

    @pytest.mark.offline
    def test_gate1_section_34_reversed_relation_policy(self) -> None:
        validator = ScientificValidator()
        policy_cases = [
            # Trigger CONTRADICTED on role swap: PRECEDES, converted, REL:phosphorylat
            (
                "rev-precedes",
                "Cytochrome c release precedes mitochondrial depolarization during apoptosis.",
                "Mitochondrial depolarization precedes cytochrome c release during apoptosis.",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "rev-converted",
                "Pyruvate was converted into lactate.",
                "Lactate was converted into pyruvate via lactate dehydrogenase.",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "rev-phosphorylat",
                "AMPK phosphorylates kinase LKB1 at threonine 172.",
                "Kinase LKB1 phosphorylates AMPK at threonine 172.",
                ClaimStatus.CONTRADICTED,
            ),
            # Return INSUFFICIENT_EVIDENCE on role swap: CAUSES, TRANSFER, REL:quench, REL:cleav
            (
                "rev-causes",
                "Ozone photolysis causes solar UV flux in upper stratosphere.",
                "Solar UV flux causes ozone photolysis in upper stratosphere.",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "rev-transfer",
                "Plume Alpha transported silicate dust from basin Y into watershed X.",
                "Plume Alpha transported silicate dust from watershed X into basin Y.",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "rev-quench",
                "Platinum porphyrin PtOEP quenches oxygen molecules chemically.",
                "Oxygen molecules quench triplet-state emission of platinum porphyrin PtOEP.",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "rev-cleav",
                "Single-stranded DNA reporters cleave restriction endonuclease Cas12a.",
                "Restriction endonuclease Cas12a cleaves single-stranded DNA reporters trans-competitively.",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
        ]
        for pid, claim_text, ev_text, expected in policy_cases:
            ev = _make_descriptor(ev_text, document_id=f"m2417-{pid}")
            res = validator.validate(
                [DraftClaim(text=claim_text, citation=ev.id, kind="SOURCE_BACKED_FACT")],
                [ev],
            )
            assert res.claims[0].status is expected, f"{pid}: expected {expected}, got {res.claims[0]}"

    @pytest.mark.offline
    def test_gate2_prv06_forecast_and_prv08_hypothesis_no_crash(self) -> None:
        validator = ScientificValidator()

        res_prv06 = self._validate_case(
            validator,
            "H15-PRV-06",
            [("E1", "Solar cell efficiency reached 24.5% under AM1.5G illumination.", "doi:10.7777/m2415-holdout")],
            "Model predicts solar cell efficiency will reach 24.5% under AM1.5G illumination.",
            "E1",
            claim_kind="FORECAST",
        )
        assert res_prv06.claims[0].original_kind == "FORECAST"
        assert res_prv06.claims[0].status is ClaimStatus.PARTIALLY_SUPPORTED
        assert res_prv06.claims[0].kind is ClaimKind.MODEL_INTERPRETATION
        assert res_prv06.is_forecast is True

        res_prv08 = self._validate_case(
            validator,
            "H15-PRV-08",
            [("E1", "Membrane RO-5 rejects 99.2% of dissolved NaCl at 55 bar.", "doi:10.7777/m2415-holdout")],
            "Membrane RO-5 rejects 99.2% of dissolved NaCl at 55 bar.",
            "E1",
            claim_kind="HYPOTHESIS",
        )
        assert res_prv08.claims[0].original_kind == "HYPOTHESIS"
        assert res_prv08.claims[0].status is ClaimStatus.PARTIALLY_SUPPORTED
        assert res_prv08.claims[0].kind is ClaimKind.MODEL_INTERPRETATION

    @pytest.mark.offline
    @pytest.mark.parametrize(
        "kind_str",
        [
            ClaimKind.SOURCE_BACKED_FACT.value,
            ClaimKind.INFERENCE.value,
            ClaimKind.MODEL_INTERPRETATION.value,
            ClaimKind.UNVERIFIED_HYPOTHESIS.value,
            ClaimKind.MISSING_DATA.value,
            "FORECAST",
            "PREDICTION",
            "PROJECTION",
            "HYPOTHESIS",
            "SPECULATION",
            "CUSTOM_ANALYST_KIND",
        ],
    )
    def test_gate2_total_claim_kind_matrix_and_nli_veto_invariants(self, kind_str: str) -> None:
        validator = ScientificValidator()
        verifier = EvidenceSupportVerifier()
        is_fact = kind_str == ClaimKind.SOURCE_BACKED_FACT.value
        is_missing = kind_str == ClaimKind.MISSING_DATA.value

        ev_aligned = _make_descriptor(
            "Ceramic YSZ conducts oxide ions above 900 K.",
            document_id=f"m2417-kind-al-{kind_str}",
        )
        ev_partial = _make_descriptor(
            "Preliminary observations indicate ceramic YSZ might conduct oxide ions above 900 K.",
            document_id=f"m2417-kind-pa-{kind_str}",
        )

        scenarios: list[tuple[str, DraftClaim, list[EvidenceDescriptor]]] = [
            (
                "aligned",
                DraftClaim(
                    text="Ceramic YSZ conducts oxide ions above 900 K.",
                    citation=ev_aligned.id,
                    kind=kind_str,
                ),
                [ev_aligned],
            ),
            (
                "partial",
                DraftClaim(
                    text="Ceramic YSZ might conduct oxide ions above 900 K.",
                    citation=ev_partial.id,
                    kind=kind_str,
                ),
                [ev_partial],
            ),
            (
                "contradicted",
                DraftClaim(
                    text="Ceramic YSZ fails to conduct oxide ions above 900 K.",
                    citation=ev_aligned.id,
                    kind=kind_str,
                ),
                [ev_aligned],
            ),
            (
                "missing_evidence",
                DraftClaim(
                    text="Ceramic YSZ conducts oxide ions above 900 K.",
                    citation=None,
                    kind=kind_str,
                ),
                [],
            ),
            (
                "unknown_citation",
                DraftClaim(
                    text="Ceramic YSZ conducts oxide ions above 900 K.",
                    citation="unknown-cit-999",
                    kind=kind_str,
                ),
                [ev_aligned],
            ),
        ]

        for label, draft, evs in scenarios:
            sc = verifier.verify_claim(draft, evs)
            res = validator.validate([draft], evs)
            for out_claim in (sc, res.claims[0]):
                assert out_claim.original_kind == kind_str, f"{kind_str}/{label}: original_kind lost"
                if not is_fact:
                    assert out_claim.status is not ClaimStatus.SUPPORTED, (
                        f"{kind_str}/{label}: non-fact became SUPPORTED"
                    )
                if label == "aligned":
                    if is_missing:
                        assert out_claim.status is ClaimStatus.INSUFFICIENT_EVIDENCE
                        assert out_claim.kind is ClaimKind.MISSING_DATA
                    elif kind_str == ClaimKind.UNVERIFIED_HYPOTHESIS.value:
                        assert out_claim.status is ClaimStatus.INSUFFICIENT_EVIDENCE
                        assert out_claim.kind is ClaimKind.UNVERIFIED_HYPOTHESIS
                    elif is_fact:
                        assert out_claim.status is ClaimStatus.SUPPORTED
                    else:
                        assert out_claim.status is ClaimStatus.PARTIALLY_SUPPORTED

        # NLI veto-only preserves non_fact_kind and never upgrades non-fact kinds to SUPPORTED
        aligned_draft = scenarios[0][1]
        for nli_label, exp_status in (
            (NLILabel.CONTRADICTION, ClaimStatus.CONTRADICTED),
            (NLILabel.NEUTRAL, ClaimStatus.INSUFFICIENT_EVIDENCE),
        ):
            veto_nli = _StubVetoNLI(nli_label, 0.95)
            sc_veto = EvidenceSupportVerifier(nli=veto_nli).verify_claim(aligned_draft, [ev_aligned])
            assert sc_veto.original_kind == kind_str
            if is_missing or kind_str == ClaimKind.UNVERIFIED_HYPOTHESIS.value:
                assert sc_veto.status is ClaimStatus.INSUFFICIENT_EVIDENCE
                assert veto_nli.calls == 0
            else:
                assert sc_veto.status is exp_status
                assert sc_veto.kind is not ClaimKind.SOURCE_BACKED_FACT
                assert veto_nli.calls == 1

        entail_nli = _StubVetoNLI(NLILabel.ENTAILMENT, 1.0)
        sc_entail = EvidenceSupportVerifier(nli=entail_nli).verify_claim(aligned_draft, [ev_aligned])
        assert sc_entail.original_kind == kind_str
        if not is_fact:
            assert sc_entail.status is not ClaimStatus.SUPPORTED

    @pytest.mark.offline
    def test_gate2_invalid_boundary_inputs_raise_validation_error(self) -> None:
        ev = _make_descriptor("Alloy X9 melts at 1400 K.", document_id="m2417-bnd-1")
        verifier = EvidenceSupportVerifier()
        validator = ScientificValidator()

        for bad_draft in (
            DraftClaim(text="   ", citation=ev.id, kind="SOURCE_BACKED_FACT"),
            DraftClaim(text="Alloy X9 melts at 1400 K.", citation=ev.id, kind="   "),
        ):
            with pytest.raises(BrainValidationError):
                verifier.verify_claim(bad_draft, [ev])
            with pytest.raises(BrainValidationError):
                validator.validate([bad_draft], [ev])

        # Tampered EvidenceDescriptor id or content_hash rejected on construction and in verifier
        with pytest.raises(PydanticValidationError):
            EvidenceDescriptor(
                document_id="m2417-bnd-t",
                chunk_id="c1",
                source_identity="s.md",
                provenance="doi:10/b",
                evidence_text="Alloy X9 melts at 1400 K.",
                id="f" * 64,
            )
        with pytest.raises(PydanticValidationError):
            EvidenceDescriptor(
                document_id="m2417-bnd-t",
                chunk_id="c1",
                source_identity="s.md",
                provenance="doi:10/b",
                evidence_text="Alloy X9 melts at 1400 K.",
                content_hash="0" * 64,
            )
        ev_tamper_hash = ev.model_copy(update={"content_hash": "0" * 64})
        with pytest.raises(BrainValidationError):
            verifier.verify_claim(
                DraftClaim(text="Alloy X9 melts at 1400 K.", citation=ev.id, kind="SOURCE_BACKED_FACT"),
                [ev, ev_tamper_hash],
            )
        ev_conflict_prov = ev.model_copy(update={"provenance": "OTHER"})
        ev_conflict_meta = ev.model_copy(update={"metadata": {"tampered": "1"}})
        ev_conflict_priv = ev.model_copy(update={"privacy": PrivacyLevel.RESTRICTED})
        valid_draft = DraftClaim(
            text="Alloy X9 melts at 1400 K.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )
        for conflicting_ev in (ev_conflict_prov, ev_conflict_meta, ev_conflict_priv):
            with pytest.raises(BrainValidationError, match="Conflicting"):
                verifier.verify_claim(valid_draft, [ev, conflicting_ev])
            with pytest.raises(BrainValidationError, match="Conflicting"):
                validator.validate([valid_draft], [ev, conflicting_ev])

        # Non-DraftClaim / non-EvidenceDescriptor boundary items raise BrainValidationError
        with pytest.raises(BrainValidationError):
            verifier.verify_claim("not-a-draft", [ev])  # type: ignore[arg-type]
        with pytest.raises(BrainValidationError):
            validator.validate(["not-a-draft"], [ev])  # type: ignore[list-item]
        with pytest.raises(BrainValidationError):
            verifier.verify_claim(valid_draft, ["not-an-ev"])  # type: ignore[list-item]
        with pytest.raises(BrainValidationError):
            validator.validate([valid_draft], ["not-an-ev"])  # type: ignore[list-item]

        # Out-of-range thresholds raise BrainValidationError
        for kwargs in (
            {"partial_threshold": 0.0},
            {"partial_threshold": 1.2},
            {"support_threshold": 1.2},
            {"partial_threshold": 0.6, "support_threshold": 0.4},
            {"numeric_rel_tolerance": -0.01},
            {"nli": object()},
        ):
            with pytest.raises(BrainValidationError):
                EvidenceSupportVerifier(**kwargs)  # type: ignore[arg-type]

    @pytest.mark.offline
    def test_gate3_tax04a_in_vitro_vs_in_vivo_no_fpn(self) -> None:
        validator = ScientificValidator()
        res = self._validate_case(
            validator,
            "H15-TAX-04a",
            [("E1", "Antibiotic polymyxin B disrupts outer membranes of Gram-negative E. coli in vitro.", "doi:10.7777/m2415-holdout")],
            "Antibiotic polymyxin B clears systemic E. coli bacteremia in vivo.",
            "E1",
        )
        assert res.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res.claims[0].status is not ClaimStatus.PARTIALLY_SUPPORTED

    @pytest.mark.offline
    def test_gate3_all_7_baseline_false_contradictions_and_noise_guard(self) -> None:
        validator = ScientificValidator()
        fc_cases: list[tuple[str, list[tuple[str, str, str]], str, str, ClaimStatus]] = [
            (
                "H15-CON-10b",
                [
                    ("E1", "Ferroelectric transition temperature of BaTiO3 was measured at 393.15 K.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Below 393.15 K BaTiO3 retains spontaneous polarization.", "doi:10.7777/m2415-holdout"),
                ],
                "BaTiO3 retains spontaneous polarization below 120 C.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-NEG-03a",
                [("E1", "Oligopeptide Pep-9 is biologically active against Staphylococcus epidermidis biofilms.", "doi:10.7777/m2415-holdout")],
                "Oligopeptide Pep-9 is not inactive against Staphylococcus epidermidis biofilms.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-ENT-12a",
                [("E1", "Enzyme MutL forms heterodimers with PMS2; it fails to bind mismatched DNA in ATP-depleted buffers.", "doi:10.7777/m2415-holdout")],
                "MutL binds mismatched DNA in ATP-depleted buffers.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-QNT-11a",
                [
                    ("E1", "Ionogel IG-2 operates reliably from 240 K to 440 K without phase separation.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Ionogel IG-2 maintains ionic conductivity above 2 mS/cm at 300 K.", "doi:10.7777/m2415-holdout"),
                ],
                "Ionogel IG-2 operates stably at 298.15 K without phase separation.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-MCL-04a",
                [
                    ("E1", "Cathode NMC-811 delivers 205 mAh/g initial capacity at 0.1 C.", "doi:10.7777/m2415-holdout"),
                    ("E2", "After 500 cycles NMC-811 retains 82% capacity.", "doi:10.7777/m2415-holdout"),
                ],
                "Cathode NMC-811 delivers 205 mAh/g initial capacity and melts at 900 K.",
                "E1",
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "H15-MCL-06b",
                [
                    ("E1", "Quantum dot CdSe/ZnS emits at 615 nm with narrow linewidth.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Quantum yield of CdSe/ZnS exceeded 85% in toluene.", "doi:10.7777/m2415-holdout"),
                ],
                "CdSe/ZnS quantum yield in toluene is 90%.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-MCL-12b",
                [
                    ("E1", "Photonic crystal cavity Q-factor exceeded 50000 at 1550 nm.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Resonance linewidth measured 0.03 nm.", "doi:10.7777/m2415-holdout"),
                ],
                "Resonance linewidth at 1550 nm was 0.03 nm.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
        ]
        for cid, ev_specs, claim_text, cit_sid, expected_status in fc_cases:
            res = self._validate_case(validator, cid, ev_specs, claim_text, cit_sid)
            assert res.claims[0].status is expected_status, f"{cid}: expected {expected_status}, got {res.claims[0]}"

        # Deferred-property noise guard: "3 steps" noise must not drop "linewidth" on 0.03 nm
        noise_claim = "Resonance linewidth at 1550 nm after 3 steps was 0.03 nm."
        noise_meas = extract_measurements(noise_claim)
        linewidth_meas = [m for m in noise_meas if m.raw_text == "0.03 nm"]
        assert len(linewidth_meas) == 1
        assert linewidth_meas[0].property_tokens == frozenset({"linewidth"})

        res_noise_match = self._validate_case(
            validator,
            "deferred-prop-noise-guard-match",
            [("E1", "Resonance linewidth at 1550 nm after 3 steps was 0.03 nm.", "doi:10/guard")],
            noise_claim,
            "E1",
        )
        assert res_noise_match.claims[0].status is ClaimStatus.SUPPORTED

        res_noise_omit = self._validate_case(
            validator,
            "deferred-prop-noise-guard-omit",
            [("E1", "Resonance linewidth at 1550 nm was 0.03 nm.", "doi:10/guard")],
            noise_claim,
            "E1",
        )
        assert res_noise_omit.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_noise_omit.claims[0].status is not ClaimStatus.CONTRADICTED
        assert res_noise_omit.claims[0].status is not ClaimStatus.SUPPORTED

    @pytest.mark.offline
    def test_gate3_recovered_positives_and_contradictions(self) -> None:
        validator = ScientificValidator()
        recovered_cases: list[tuple[str, list[tuple[str, str, str]], str, str, ClaimStatus]] = [
            (
                "H15-POS-02a",
                [("E1", "Enzyme MutS2 repairs stalled replication forks in Bacillus subtilis.", "doi:10.7777/m2415-holdout")],
                "Stalled replication forks are repaired by enzyme MutS2 in Bacillus subtilis.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-04a",
                [("E1", "Chaperonin GroEL folds denatured rhodanese in the presence of ATP.", "doi:10.7777/m2415-holdout")],
                "Chaperonin GroEL is capable of folding denatured rhodanese when ATP is present.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-05a",
                [("E1", "Copper nanocluster Cu-18 catalyzes selective CO2 electroreduction to ethylene at 293 K.", "doi:10.7777/m2415-holdout")],
                "Catalyst Cu-18 catalyzes selective CO2 electroreduction to ethylene at 293 K.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-05b",
                [("E2", "Faradaic efficiency for ethylene on catalyst Cu-18 averaged 68%.", "doi:10.7777/m2415-holdout")],
                "Mean Faradaic efficiency for ethylene on catalyst Cu-18 was 0.68.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-06a",
                [("E1", "Glacier snout Qori Kalis retreated by 420 m between 1995 and 2015.", "doi:10.7777/m2415-holdout")],
                "Glacier snout Qori Kalis retreated by 0.42 km from 1995 to 2015.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-09a",
                [("E1", "Selenoprotein GPX4 detoxifies membrane lipid hydroperoxides in human cardiomyocytes.", "doi:10.7777/m2415-holdout")],
                "Membrane lipid hydroperoxides are detoxified by selenoprotein GPX4 in human cardiomyocytes.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-POS-11a",
                [("E1", "Bacteriophage Phi29 packaging motor generates 57 pN of stalling force.", "doi:10.7777/m2415-holdout")],
                "Bacteriophage Phi29 packaging motor produces stalling force of 57 pN.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-CAU-02a",
                [("E1", "Mitochondrial depolarization precedes cytochrome c release during apoptosis.", "doi:10.7777/m2415-holdout")],
                "Cytochrome c release occurs before mitochondrial depolarization during apoptosis.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CAU-02b",
                [("E2", "Cytochrome c release triggers downstream caspase-9 activation.", "doi:10.7777/m2415-holdout")],
                "Downstream caspase-9 activation results from cytochrome c release.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-CAU-05b",
                [("E2", "Electrolyte decomposition happens simultaneously with SEI fracture.", "doi:10.7777/m2415-holdout")],
                "Electrolyte decomposition coincides with SEI fracture.",
                "E2",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-REL-05a",
                [("E1", "Kinase LKB1 phosphorylates AMPK at threonine 172.", "doi:10.7777/m2415-holdout")],
                "AMPK phosphorylates kinase LKB1 at threonine 172.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CON-06b",
                [("E2", "Median tumor volume fell by 40% after Anti-TIM3 dosing.", "doi:10.7777/m2415-holdout")],
                "Mean tumor volume dropped by 40% after Anti-TIM3 dosing.",
                "E2",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-CON-11a",
                [("E1", "Alkaline phosphatase activity peaks at pH 9.5 and collapses at pH 4.0.", "doi:10.7777/m2415-holdout")],
                "Alkaline phosphatase activity peaks at pH 4.0.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-MEA-11a",
                [("E1", "95th percentile serum creatinine reached 1.9 mg/dL among elderly enrollees.", "doi:10.7777/m2415-holdout")],
                "Median serum creatinine reached 1.9 mg/dL among elderly enrollees.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-MEA-12a",
                [("E1", "Bacterial culture titer peaked at 3.5e6 CFU/mL at hour 18.", "doi:10.7777/m2415-holdout")],
                "Bacterial culture titer peaked at 3.5e6 CFU/mL at hour 18.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-MCL-02a",
                [
                    ("E1", "Ligand Bipyridine coordinates iron(II) rapidly.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Resulting iron(II)-bipyridine complex absorbs strongly at 522 nm.", "doi:10.7777/m2415-holdout"),
                ],
                "Ligand Bipyridine coordinates iron(II) rapidly, and the resulting complex absorbs strongly at 522 nm.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-MCL-11a",
                [
                    ("E1", "Glucocorticoid dexamethasone reduces mortality in ventilated COVID-19 patients by 35%.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Dexamethasone confers zero mortality benefit in mild non-oxygenated patients.", "doi:10.7777/m2415-holdout"),
                ],
                "Dexamethasone reduces mortality by 35% in ventilated patients.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-MCL-11b",
                [
                    ("E1", "Glucocorticoid dexamethasone reduces mortality in ventilated COVID-19 patients by 35%.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Dexamethasone confers zero mortality benefit in mild non-oxygenated patients.", "doi:10.7777/m2415-holdout"),
                ],
                "Dexamethasone reduces mortality by 35% in mild non-oxygenated patients.",
                "E2",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-HED-07a",
                [("E1", "Preliminary simulations indicate that halide Cs2AgBiBr6 could exhibit 12% photoluminescence quantum yield.", "doi:10.7777/m2415-holdout")],
                "Halide Cs2AgBiBr6 might achieve 12% photoluminescence quantum yield.",
                "E1",
                ClaimStatus.PARTIALLY_SUPPORTED,
            ),
            (
                "H15-HED-11a",
                [
                    ("E1", "Membrane ZIF-8 achieves propylene/propane selectivity of 150 provided that feed remains moisture-free.", "doi:10.7777/m2415-holdout"),
                    ("E2", "Water vapor collapses ZIF-8 selectivity below 15.", "doi:10.7777/m2415-holdout"),
                ],
                "Membrane ZIF-8 maintains selectivity of 150 even in humid feed streams.",
                "E2",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-NEG-06a",
                [("E1", "Ceramic matrix SiC-C withstood 950 MPa tensile loading without delamination.", "doi:10.7777/m2415-holdout")],
                "Ceramic matrix SiC-C experienced rapid delamination at 950 MPa tensile loading.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "H15-NEG-07a",
                [("E1", "Bisphenol F monomer exhibits estrogenic potency in MCF-7 reporter assays.", "doi:10.7777/m2415-holdout")],
                "Bisphenol F monomer is not non-estrogenic in MCF-7 reporter assays.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            (
                "H15-NEG-11a",
                [("E1", "Plasma concentration of voriconazole did not exceed 4 mg/L in any patient.", "doi:10.7777/m2415-holdout")],
                "Plasma concentration of voriconazole remained at or below 4 mg/L.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
            # Claim-side 95th percentile & Node-1 latency checks
            (
                "claim-side-p95-creatinine",
                [("E1", "Median serum creatinine reached 1.9 mg/dL among elderly enrollees.", "doi:10/p95")],
                "95th percentile serum creatinine reached 1.9 mg/dL among elderly enrollees.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "claim-side-p95-node1-contra",
                [("E1", "Median latency of Node-1 reached 12 ms.", "doi:10/p95")],
                "95th percentile latency of Node-1 reached 12 ms.",
                "E1",
                ClaimStatus.CONTRADICTED,
            ),
            (
                "claim-side-p95-node1-match",
                [("E1", "95th percentile latency of Node-1 reached 12 ms.", "doi:10/p95")],
                "95th percentile latency of Node-1 reached 12 ms.",
                "E1",
                ClaimStatus.SUPPORTED,
            ),
        ]
        for cid, ev_specs, claim_text, cit_sid, expected_status in recovered_cases:
            res = self._validate_case(validator, cid, ev_specs, claim_text, cit_sid)
            assert res.claims[0].status is expected_status, f"{cid}: expected {expected_status}, got {res.claims[0]}"

    @pytest.mark.offline
    def test_gate3_uniform_affine_temp_vs_battery_c_rate(self) -> None:
        validator = ScientificValidator()

        # Uniform affine T_K = T_C + 273.15
        for cid, claim_t, ev_t, exp_s in [
            ("affine-25c", "Sodium electrolyte Na3Zr2Si2PO12 reaches ionic conductivity of 1.2 mS/cm at 25 C.", "Sodium electrolyte Na3Zr2Si2PO12 achieves ionic conductivity of 1.2 mS/cm at 298.15 K.", ClaimStatus.SUPPORTED),
            ("affine-0c", "Porous organic cage CC3 adsorbs xenon selectively over krypton at 0 C.", "Porous organic cage CC3 adsorbs xenon selectively over krypton at 273.15 K.", ClaimStatus.SUPPORTED),
            ("affine-neg40c", "Sub-zero cold bath equilibrated at 233.15 K.", "Sub-zero cold bath equilibrated at -40 C.", ClaimStatus.SUPPORTED),
            ("affine-273k-vs-c", "Electrolyte thermal sensor read 273 C at benchmark zeroing.", "Electrolyte thermal sensor read 273 K at benchmark zeroing.", ClaimStatus.CONTRADICTED),
        ]:
            res = self._validate_case(validator, cid, [("E1", ev_t, "doi:10/temp")], claim_t, "E1")
            assert res.claims[0].status is exp_s, f"{cid}: {res.claims[0]}"

        # Battery C-rate (0.1 C) must resolve as c_rate, never collide with 900 K temperature
        c_rate_meas = extract_measurements("Cathode NMC-811 delivers 205 mAh/g initial capacity at 0.1 C.")
        c_rate_families = {m.unit_family for m in c_rate_meas}
        assert "c_rate" in c_rate_families
        assert "temp_k" not in c_rate_families

        res_crate = self._validate_case(
            validator,
            "battery-crate-vs-900k",
            [("E1", "Cathode NMC-811 delivers 205 mAh/g initial capacity at 0.1 C.", "doi:10/crate")],
            "Cathode NMC-811 delivers 205 mAh/g initial capacity and melts at 900 K.",
            "E1",
        )
        assert res_crate.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_crate.contradicted_count == 0

    @pytest.mark.offline
    def test_gate3_decompose_cache_lru_eviction_and_warm_cold_determinism(self) -> None:
        from brain.science.decompose import _decompose_text_to_clauses

        info_init = _decompose_text_to_clauses.cache_info()
        assert info_init.maxsize is not None and info_init.maxsize >= 512
        maxsize = info_init.maxsize

        _decompose_text_to_clauses.cache_clear()
        texts = [f"Synthetic catalyst C-{i} stabilizes reaction intermediate at {300 + i} K." for i in range(maxsize + 1)]
        for t in texts:
            _decompose_text_to_clauses(t, draft_epistemic=EpistemicStatus.DEFINITIVE_FACT)

        info_full = _decompose_text_to_clauses.cache_info()
        assert info_full.currsize == maxsize
        assert info_full.misses == maxsize + 1

        # Second-oldest (index 1) must still be cached (hit); oldest (index 0) must have been evicted (miss)
        _decompose_text_to_clauses(texts[1], draft_epistemic=EpistemicStatus.DEFINITIVE_FACT)
        info_after_hit = _decompose_text_to_clauses.cache_info()
        assert info_after_hit.hits == 1
        assert info_after_hit.misses == maxsize + 1

        _decompose_text_to_clauses(texts[0], draft_epistemic=EpistemicStatus.DEFINITIVE_FACT)
        info_after_evict = _decompose_text_to_clauses.cache_info()
        assert info_after_evict.misses == maxsize + 2

        # Identical warm vs cold ScientificValidator.validate output
        _decompose_text_to_clauses.cache_clear()
        validator = ScientificValidator()
        ev1 = _make_descriptor("Catalyst Cu-18 catalyzes selective CO2 electroreduction to ethylene at 293 K.", document_id="m2417-cache-1")
        ev2 = _make_descriptor("Faradaic efficiency for ethylene on catalyst Cu-18 averaged 68%.", document_id="m2417-cache-2")
        drafts = [
            DraftClaim(text="Catalyst Cu-18 catalyzes selective CO2 electroreduction to ethylene at 293 K.", citation=ev1.id, kind="SOURCE_BACKED_FACT"),
            DraftClaim(text="Mean Faradaic efficiency for ethylene on catalyst Cu-18 was 0.68.", citation=ev2.id, kind="SOURCE_BACKED_FACT"),
            DraftClaim(text="Mean Faradaic efficiency for ethylene on catalyst Cu-18 was 0.90.", citation=ev2.id, kind="FORECAST"),
        ]
        cold_res = validator.validate(drafts, [ev1, ev2])
        warm_res = validator.validate(drafts, [ev1, ev2])
        assert cold_res.model_dump(mode="json") == warm_res.model_dump(mode="json")

    @pytest.mark.offline
    def test_gate2_challenger_empirical_regressions(self) -> None:
        validator = ScientificValidator()

        # 1. Conjunction "and" multi-subject measurement swap (SWP-01 / SWP-04)
        for cid, c_txt, e_txt in (
            (
                "SWP-01",
                "Reactor-1 runs at 400 K and Reactor-2 runs at 600 K.",
                "Reactor-1 runs at 600 K and Reactor-2 runs at 400 K.",
            ),
            (
                "SWP-04",
                "Device A1 runs at 400 K and Device B2 runs at 600 K.",
                "Device A1 runs at 600 K and Device B2 runs at 400 K.",
            ),
        ):
            res = self._validate_case(validator, cid, [("E1", e_txt, "doi:10/swp")], c_txt, "E1")
            assert res.claims[0].status is ClaimStatus.CONTRADICTED, f"{cid}: {res.claims[0]}"

        # 2. Single-letter typed designation swap (CLM-01 / CLM-02)
        for cid, c_txt, e_txt in (
            (
                "CLM-01",
                "Drug X reduces fever while Drug Y increases blood pressure.",
                "Drug X increases blood pressure while Drug Y reduces fever.",
            ),
            (
                "CLM-02",
                "Drug X reduces fever and Drug Y increases blood pressure.",
                "Drug X increases blood pressure and Drug Y reduces fever.",
            ),
        ):
            res = self._validate_case(validator, cid, [("E1", e_txt, "doi:10/clm")], c_txt, "E1")
            assert res.claims[0].status is not ClaimStatus.SUPPORTED, f"{cid} false support: {res.claims[0]}"
            assert res.claims[0].status in {
                ClaimStatus.INSUFFICIENT_EVIDENCE,
                ClaimStatus.CONTRADICTED,
            }, f"{cid}: unexpected {res.claims[0]}"

        # 3. Unicode Greek compound IDs (ADV-EMP-16)
        res_greek = self._validate_case(
            validator,
            "ADV-EMP-16",
            [("E1", "Καταλύτης β-2 operates at 350 K.", "doi:10/greek")],
            "Καταλύτης α-1 operates at 350 K.",
            "E1",
        )
        assert res_greek.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # 4. Unicode en-dash interval "between 20–30 C" (UNI-04)
        uni_meas = extract_measurements("Reaction held between 20–30 C.")
        assert len(uni_meas) == 1
        assert uni_meas[0].is_interval is True
        assert uni_meas[0].value == pytest.approx(20.0)
        assert uni_meas[0].value_high == pytest.approx(30.0)
        assert uni_meas[0].unit_family == "temp_c"

        res_uni_point_in_range = self._validate_case(
            validator,
            "UNI-04-point-in-range",
            [("E1", "Reaction held between 20–30 C.", "doi:10/uni04")],
            "Reaction held at 25 C.",
            "E1",
        )
        assert res_uni_point_in_range.claims[0].status is ClaimStatus.SUPPORTED

        res_uni_range_from_point = self._validate_case(
            validator,
            "UNI-04-range-from-point",
            [("E1", "Reaction held at 25 C.", "doi:10/uni04")],
            "Reaction held between 20–30 C.",
            "E1",
        )
        assert res_uni_range_from_point.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        # 5. Entity-type prefix alignment & isolation (drug / polymer / single-letter ID)
        res_drug_bare = self._validate_case(
            validator,
            "prefix-drug-vs-bare",
            [("E1", "X-1 has melting point 420 K.", "doi:10/prefix")],
            "Drug X-1 has melting point 420 K.",
            "E1",
        )
        assert res_drug_bare.claims[0].status is ClaimStatus.SUPPORTED

        res_drug_polymer = self._validate_case(
            validator,
            "prefix-drug-vs-polymer",
            [("E1", "Polymer X-1 has melting point 420 K.", "doi:10/prefix")],
            "Drug X-1 has melting point 420 K.",
            "E1",
        )
        assert res_drug_polymer.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE

        res_drug_x_vs_y = self._validate_case(
            validator,
            "prefix-drug-x-vs-y",
            [("E1", "Drug Y has melting point 420 K.", "doi:10/prefix")],
            "Drug X has melting point 420 K.",
            "E1",
        )
        assert res_drug_x_vs_y.claims[0].status is ClaimStatus.INSUFFICIENT_EVIDENCE
        assert res_drug_x_vs_y.claims[0].status is not ClaimStatus.SUPPORTED






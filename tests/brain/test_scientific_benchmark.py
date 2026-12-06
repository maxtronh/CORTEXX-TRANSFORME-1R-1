"""Offline tests for M2.4.6 scientific validation benchmark."""

from __future__ import annotations

import json
import socket

import pytest

from brain.core.contracts import PrivacyLevel
from brain.core.errors import ValidationError as BrainValidationError
from brain.models.result import DraftClaim, EvidenceDescriptor
from brain.science.benchmark import (
    BENCHMARK_VERSION,
    TIMESTAMP_POLICY,
    BenchmarkCase,
    BenchmarkCategory,
    BenchmarkReport,
    ConfusionMatrixData,
    default_benchmark_cases,
    main,
    run_scientific_benchmark,
)
from brain.science.claims import ClaimKind, ClaimStatus
from brain.science.validator import PROVENANCE_GAP_LIMITATION


def _make_evidence(
    doc_id: str,
    source_identity: str,
    evidence_text: str,
    *,
    chunk_id: str = "c1",
    provenance: str = "SYNTHETIC_BENCHMARK_PROV",
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL,
    metadata: dict[str, str] | None = None,
) -> EvidenceDescriptor:
    return EvidenceDescriptor(
        document_id=doc_id,
        chunk_id=chunk_id,
        source_identity=source_identity,
        provenance=provenance,
        evidence_text=evidence_text,
        privacy=privacy,
        metadata=metadata or {},
    )


class TestBenchmarkCategoriesAndDeterminism:
    @pytest.mark.offline
    def test_every_category_a_through_h_present_and_executed(self) -> None:
        default_cases = default_benchmark_cases()
        assert len(default_cases) >= len(BenchmarkCategory)

        report = run_scientific_benchmark()
        assert isinstance(report, BenchmarkReport)
        assert report.benchmark_version == BENCHMARK_VERSION
        assert report.timestamp_policy == TIMESTAMP_POLICY
        assert report.metrics.total_cases == len(default_cases)

        executed_categories = {case.category for case in report.cases}
        assert executed_categories == set(BenchmarkCategory)
        assert set(report.per_category_metrics.keys()) == {
            cat.value for cat in BenchmarkCategory
        }
        for cat in BenchmarkCategory:
            cat_metrics = report.per_category_metrics[cat.value]
            assert cat_metrics.total_cases >= 1

    @pytest.mark.offline
    def test_deterministic_repeated_runs_json_and_markdown(self) -> None:
        r1 = run_scientific_benchmark()
        r2 = run_scientific_benchmark()

        assert r1 == r2
        d1 = r1.to_dict()
        d2 = r2.to_dict()
        assert d1 == d2
        assert json.dumps(d1, sort_keys=True) == json.dumps(d2, sort_keys=True)
        assert r1.to_markdown() == r2.to_markdown()
        assert r1.timestamp_policy == "omitted"

    @pytest.mark.offline
    def test_cli_main_supports_json_and_markdown(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--format", "json"]) == 0
        json_out = capsys.readouterr().out
        parsed = json.loads(json_out)
        assert parsed["benchmark_version"] == BENCHMARK_VERSION
        assert parsed["metrics"]["total_cases"] == len(default_benchmark_cases())

        assert main(["--format", "markdown"]) == 0
        md_out = capsys.readouterr().out
        assert "# Scientific Validation Benchmark Report" in md_out
        assert "## Confusion Matrix" in md_out


class TestDiscrepancyAndMatrixAccounting:
    @pytest.mark.offline
    def test_expected_vs_actual_discrepancy_reporting_on_mismatch(self) -> None:
        ev = _make_evidence(
            "doc-disc-1",
            "synthetic/disc.md",
            "Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
        )
        mismatched_case = BenchmarkCase(
            case_id="DISC_status_kind_abstention_mismatch",
            category=BenchmarkCategory.UNSUPPORTED_CLAIMS,
            description="Deliberately expects SUPPORTED for an uncited claim to test discrepancy reporting.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has platinum core.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            explanation="Synthetic mismatch test expecting support when validator must mark unsupported and abstain.",
        )
        report = run_scientific_benchmark([mismatched_case])

        assert report.metrics.total_cases == 1
        assert report.metrics.passed_cases == 0
        assert report.metrics.case_accuracy == 0.0
        assert report.metrics.claim_accuracy == 0.0
        case_res = report.cases[0]
        assert case_res.passed is False
        assert case_res.actual_statuses == (ClaimStatus.UNSUPPORTED,)
        assert case_res.actual_kinds == (ClaimKind.UNVERIFIED_HYPOTHESIS,)
        assert case_res.actual_abstained is True
        assert any("status expected=supported, actual=unsupported" in d for d in case_res.discrepancy_reasons)
        assert any("kind expected=SOURCE_BACKED_FACT, actual=UNVERIFIED_HYPOTHESIS" in d for d in case_res.discrepancy_reasons)
        assert any("abstained expected=False, actual=True" in d for d in case_res.discrepancy_reasons)
        assert len(report.discrepancies) == len(case_res.discrepancy_reasons)
        assert "DISC_status_kind_abstention_mismatch" in report.to_markdown()

        # M2.4.7 resolved E3 and E4 discrepancies cleanly; default benchmark passes with 0 false support.
        default_report = run_scientific_benchmark()
        assert default_report.discrepancies == ()
        assert default_report.metrics.passed_cases == default_report.metrics.total_cases
        assert default_report.metrics.false_support_count == 0
        assert default_report.metrics.false_contradiction_count == 0

    @pytest.mark.offline
    def test_exact_five_class_confusion_matrix_claim_vs_case_distinction(self) -> None:
        ev_match = _make_evidence(
            "doc-cm-1",
            "synthetic/cm_1.md",
            "Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
        )
        ev_contra = _make_evidence(
            "doc-cm-2",
            "synthetic/cm_2.md",
            "Synthetic asteroid 99942 Apophis has mass 61000 kg.",
        )
        ev_unrel = _make_evidence(
            "doc-cm-3",
            "synthetic/cm_3.md",
            "Tropical coral reef salinity averaged 35.2 psu.",
        )

        # Case 1: 4 claims all match their expected classes -> case passes (4/4 claims).
        case_all_match = BenchmarkCase(
            case_id="CM_case_passing_multi_claim",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="Multi-claim case spanning supported, partial, unsupported, and insufficient.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
                    citation=ev_match.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
                    citation=ev_match.id,
                    kind="MODEL_INTERPRETATION",
                ),
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has nickel core.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Solar coronal mass ejection plasma velocity spiked.",
                    citation=ev_unrel.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_match, ev_unrel),
            expected_statuses=(
                ClaimStatus.SUPPORTED,
                ClaimStatus.PARTIALLY_SUPPORTED,
                ClaimStatus.UNSUPPORTED,
                ClaimStatus.INSUFFICIENT_EVIDENCE,
            ),
            expected_kinds=(
                ClaimKind.SOURCE_BACKED_FACT,
                ClaimKind.MODEL_INTERPRETATION,
                ClaimKind.UNVERIFIED_HYPOTHESIS,
                ClaimKind.UNVERIFIED_HYPOTHESIS,
            ),
            expected_abstained=False,
            expected_evidence_ids=(ev_match.id,),
            explanation="Covers 4 distinct ClaimStatus classes cleanly.",
        )

        # Case 2: 2 claims where 1 matches (CONTRADICTED) and 1 mismatches (expected SUPPORTED, actual UNSUPPORTED)
        # -> case FAILS even though 1/2 claims matched, separating case_accuracy from claim_accuracy.
        case_mixed_match = BenchmarkCase(
            case_id="CM_case_partial_claim_match",
            category=BenchmarkCategory.CONTRADICTIONS,
            description="One claim matches CONTRADICTED and one claim mismatches expected SUPPORTED.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 99942 Apophis has mass 100 kg.",
                    citation=ev_contra.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Synthetic asteroid 99942 Apophis has gold crust.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_contra,),
            expected_statuses=(ClaimStatus.CONTRADICTED, ClaimStatus.SUPPORTED),
            expected_kinds=(
                ClaimKind.UNVERIFIED_HYPOTHESIS,
                ClaimKind.SOURCE_BACKED_FACT,
            ),
            expected_abstained=True,
            explanation="Produces 1 matched CONTRADICTED and 1 off-diagonal SUPPORTED->UNSUPPORTED cell.",
        )

        report = run_scientific_benchmark([case_all_match, case_mixed_match])
        m = report.metrics
        cm = report.confusion_matrix

        # Case-level accuracy is 1/2 = 0.5; claim-level accuracy is 5/6 = 0.833333.
        assert m.total_cases == 2
        assert m.passed_cases == 1
        assert m.case_accuracy == 0.5
        assert m.total_claims == 6
        assert m.matched_claims == 5
        assert m.claim_accuracy == round(5 / 6, 6)
        assert m.case_accuracy != m.claim_accuracy

        assert cm.labels == tuple(s.value for s in ClaimStatus)
        assert cm.total_claims == 6
        assert cm.count(ClaimStatus.SUPPORTED, ClaimStatus.SUPPORTED) == 1
        assert cm.count(ClaimStatus.SUPPORTED, ClaimStatus.UNSUPPORTED) == 1
        assert cm.count(ClaimStatus.PARTIALLY_SUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED) == 1
        assert cm.count(ClaimStatus.CONTRADICTED, ClaimStatus.CONTRADICTED) == 1
        assert cm.count(ClaimStatus.UNSUPPORTED, ClaimStatus.UNSUPPORTED) == 1
        assert cm.count(ClaimStatus.INSUFFICIENT_EVIDENCE, ClaimStatus.INSUFFICIENT_EVIDENCE) == 1

        grid_sum = sum(
            cell for row in cm.matrix.values() for cell in row.values()
        )
        assert grid_sum == cm.total_claims == 6
        assert m.per_status_accuracy[ClaimStatus.SUPPORTED.value] == 0.5
        assert m.per_status_accuracy[ClaimStatus.CONTRADICTED.value] == 1.0

        # ConfusionMatrixData enforces exact sum invariant.
        bad_grid = {
            row.value: {col.value: 0 for col in ClaimStatus}
            for row in ClaimStatus
        }
        with pytest.raises(BrainValidationError, match="total_claims"):
            ConfusionMatrixData(matrix=bad_grid, total_claims=1)

    @pytest.mark.offline
    def test_false_support_and_false_contradiction_accounting(self) -> None:
        ev_ok = _make_evidence(
            "doc-fs-1",
            "synthetic/fs_1.md",
            "Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
        )
        ev_contra = _make_evidence(
            "doc-fc-1",
            "synthetic/fc_1.md",
            "Synthetic asteroid 99942 Apophis has mass 61000 kg.",
        )

        # Expected UNSUPPORTED but validator assigns SUPPORTED -> false_support_count += 1
        false_support_case = BenchmarkCase(
            case_id="FS_expected_unsupported_actual_supported",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="Synthetic probe where expected=UNSUPPORTED but actual=SUPPORTED.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
                    citation=ev_ok.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_ok,),
            expected_statuses=(ClaimStatus.UNSUPPORTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Tests false-support counter.",
        )

        # Expected SUPPORTED but validator assigns CONTRADICTED -> false_contradiction_count += 1
        false_contradiction_case = BenchmarkCase(
            case_id="FC_expected_supported_actual_contradicted",
            category=BenchmarkCategory.CONTRADICTIONS,
            description="Synthetic probe where expected=SUPPORTED but actual=CONTRADICTED.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 99942 Apophis has mass 50 kg.",
                    citation=ev_contra.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_contra,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            explanation="Tests false-contradiction counter.",
        )

        report = run_scientific_benchmark(
            [false_support_case, false_contradiction_case]
        )
        assert report.metrics.false_support_count == 1
        assert report.metrics.false_contradiction_count == 1
        assert (
            report.per_category_metrics[BenchmarkCategory.DIRECT_SUPPORT.value].false_support_count
            == 1
        )
        assert (
            report.per_category_metrics[BenchmarkCategory.CONTRADICTIONS.value].false_contradiction_count
            == 1
        )

    @pytest.mark.offline
    def test_correct_vs_incorrect_abstention_accounting(self) -> None:
        ev = _make_evidence(
            "doc-abs-1",
            "synthetic/abs_1.md",
            "Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
        )

        correct_abstain = BenchmarkCase(
            case_id="ABS_correct",
            category=BenchmarkCategory.UNSUPPORTED_CLAIMS,
            description="Expected abstained=True and validator abstains.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has cobalt core.",
                    citation=None,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev,),
            expected_statuses=(ClaimStatus.UNSUPPORTED,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            explanation="Correct abstention.",
        )
        incorrect_abstain = BenchmarkCase(
            case_id="ABS_incorrect",
            category=BenchmarkCategory.QUANTITY_VALIDATION,
            description="Expected abstained=False but validator abstains due to missing unit.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has mean diameter 16.8.",
                    citation=ev.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            explanation="Incorrect abstention accounting probe.",
        )
        answered_ok = BenchmarkCase(
            case_id="ABS_answered_ok",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="Expected abstained=False and validator answers without abstaining.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has mean diameter 16.8 km.",
                    citation=ev.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev.id,),
            explanation="Normal non-abstained case.",
        )

        report = run_scientific_benchmark(
            [correct_abstain, incorrect_abstain, answered_ok]
        )
        assert report.metrics.correct_abstention_count == 1
        assert report.metrics.incorrect_abstention_count == 1
        assert (
            report.per_category_metrics[BenchmarkCategory.UNSUPPORTED_CLAIMS.value].correct_abstention_count
            == 1
        )
        assert (
            report.per_category_metrics[BenchmarkCategory.QUANTITY_VALIDATION.value].incorrect_abstention_count
            == 1
        )


class TestSerializationEmptyAndValidationErrors:
    @pytest.mark.offline
    def test_json_serialization_roundtrip_and_sanitization(self) -> None:
        restricted_secret_text = "RESTRICTEDPAYLOADSECRET"
        sensitive_meta_val = "TOPSENSITIVEMETASECRET"
        fake_bearer = "Bearer synthetic_token_abc123"
        ev_restricted = _make_evidence(
            "doc-san-1",
            "restricted/vault.md",
            f"Telemetry confirms diameter 4.2 km for surveyed target in {restricted_secret_text}.",
            privacy=PrivacyLevel.RESTRICTED,
            metadata={
                "api_key": "SYNTHETIC_API_KEY_SECRET_999",
                "secret": sensitive_meta_val,
                "note": fake_bearer,
            },
        )
        case = BenchmarkCase(
            case_id="SAN_restricted_redaction",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Verify restricted payloads and sensitive metadata are sanitized.",
            drafts=(
                DraftClaim(
                    text="Telemetry confirms diameter 4.2 km for surveyed target.",
                    citation=ev_restricted.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_restricted,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            expected_evidence_ids=(ev_restricted.id,),
            expected_privacy_levels=(PrivacyLevel.RESTRICTED,),
            explanation="Ensures restricted evidence text and credentials never leak into report outputs.",
        )

        report = run_scientific_benchmark([case])
        assert report.cases[0].passed is True
        dumped = report.to_dict()
        raw_json = json.dumps(dumped)
        parsed = json.loads(raw_json)
        restored = BenchmarkReport.model_validate(parsed)
        assert restored == report
        assert json.loads(json.dumps(dumped, sort_keys=True)) == parsed

        md = report.to_markdown()
        for forbidden in (
            restricted_secret_text,
            sensitive_meta_val,
            "SYNTHETIC_API_KEY_SECRET_999",
            "synthetic_token_abc123",
            "RESTRICTED_EVIDENCE_MARKER_987",
            "SENSITIVE_META_DO_NOT_LEAK",
            "SECRET_SYNTHETIC_KEY_XYZ",
        ):
            assert forbidden not in raw_json
            assert forbidden not in md

        # Default benchmark report also sanitizes restricted evidence text and metadata.
        default_json = json.dumps(run_scientific_benchmark().to_dict())
        assert "RESTRICTED_EVIDENCE_MARKER_987" not in default_json
        assert "SENSITIVE_META_DO_NOT_LEAK" not in default_json
        assert "SECRET_SYNTHETIC_KEY_XYZ" not in default_json

    @pytest.mark.offline
    def test_empty_benchmark_handling_na_metrics_safe(self) -> None:
        report = run_scientific_benchmark([])
        m = report.metrics

        assert report.cases == ()
        assert report.per_category_metrics == {}
        assert report.discrepancies == ()
        assert report.confusion_matrix.total_claims == 0
        assert m.total_cases == 0
        assert m.passed_cases == 0
        assert m.total_claims == 0
        assert m.matched_claims == 0
        assert m.case_accuracy is None
        assert m.claim_accuracy is None
        assert m.unsupported_detection_rate is None
        assert m.citation_traceability_rate is None
        assert m.privacy_fail_closed_rate is None
        assert m.provenance_enforcement_rate is None
        assert all(val is None for val in m.per_status_accuracy.values())
        assert "case_accuracy" in m.na_reasons
        assert "claim_accuracy" in m.na_reasons
        assert "unsupported_detection_rate" in m.na_reasons
        assert "citation_traceability_rate" in m.na_reasons
        assert "privacy_fail_closed_rate" in m.na_reasons
        assert "provenance_enforcement_rate" in m.na_reasons
        for status in ClaimStatus:
            assert f"status:{status.value}" in m.na_reasons

        dumped = report.to_dict()
        assert json.loads(json.dumps(dumped))["metrics"]["case_accuracy"] is None
        md = report.to_markdown()
        assert "N/A" in md
        assert "_No cases executed._" in md

    @pytest.mark.offline
    def test_duplicate_benchmark_case_ids_rejected(self) -> None:
        ev = _make_evidence(
            "doc-dup-id",
            "synthetic/dup.md",
            "Synthetic asteroid 433 Eros has diameter 16.8 km.",
        )
        c1 = BenchmarkCase(
            case_id="DUP_ID_01",
            category=BenchmarkCategory.DIRECT_SUPPORT,
            description="First case with duplicate ID.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
                    citation=ev.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev,),
            expected_statuses=(ClaimStatus.SUPPORTED,),
            expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
            expected_abstained=False,
            explanation="Duplicate ID test case 1.",
        )
        c2 = c1.model_copy(update={"description": "Second case reusing same case_id."})

        with pytest.raises(BrainValidationError, match="Duplicate benchmark case_id"):
            run_scientific_benchmark([c1, c2])

    @pytest.mark.offline
    def test_invalid_expected_statuses_and_kinds_rejected(self) -> None:
        ev = _make_evidence(
            "doc-inv-1",
            "synthetic/inv.md",
            "Synthetic asteroid 433 Eros has diameter 16.8 km.",
        )
        draft = DraftClaim(
            text="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            citation=ev.id,
            kind="SOURCE_BACKED_FACT",
        )

        with pytest.raises(BrainValidationError, match="Invalid expected ClaimStatus"):
            BenchmarkCase(
                case_id="INV_status",
                category=BenchmarkCategory.DIRECT_SUPPORT,
                description="Invalid expected status string.",
                drafts=(draft,),
                evidence=(ev,),
                expected_statuses=("definitely_supported",),  # type: ignore[arg-type]
                expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
                expected_abstained=False,
                explanation="Should raise ValidationError.",
            )

        with pytest.raises(BrainValidationError, match="Invalid expected ClaimKind"):
            BenchmarkCase(
                case_id="INV_kind",
                category=BenchmarkCategory.DIRECT_SUPPORT,
                description="Invalid expected kind string.",
                drafts=(draft,),
                evidence=(ev,),
                expected_statuses=(ClaimStatus.SUPPORTED,),
                expected_kinds=("MADE_UP_KIND",),  # type: ignore[arg-type]
                expected_abstained=False,
                explanation="Should raise ValidationError.",
            )

        with pytest.raises(BrainValidationError, match="expected_statuses length"):
            BenchmarkCase(
                case_id="INV_len",
                category=BenchmarkCategory.DIRECT_SUPPORT,
                description="Mismatched expected_statuses length.",
                drafts=(draft,),
                evidence=(ev,),
                expected_statuses=(),
                expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
                expected_abstained=False,
                explanation="Length mismatch should raise ValidationError.",
            )


class TestPrivacyProvenanceAndOfflineGuard:
    @pytest.mark.offline
    def test_privacy_levels_fail_closed_probes_and_provenance_gap_enforcement(
        self,
    ) -> None:
        ev_pub = _make_evidence(
            "doc-p-pub",
            "public/p.md",
            "Synthetic station alpha pressure is 101.3 kPa.",
            privacy=PrivacyLevel.PUBLIC,
        )
        ev_int = _make_evidence(
            "doc-p-int",
            "internal/p.md",
            "Synthetic station beta pressure is 99.8 kPa.",
            privacy=PrivacyLevel.INTERNAL,
        )
        ev_sens = _make_evidence(
            "doc-p-sens",
            "sensitive/p.md",
            "Synthetic station gamma temperature is 21.5 c.",
            privacy=PrivacyLevel.SENSITIVE,
        )
        ev_rest = _make_evidence(
            "doc-p-rest",
            "restricted/p.md",
            "Synthetic station delta diameter is 4.2 km.",
            privacy=PrivacyLevel.RESTRICTED,
        )
        case_priv_all = BenchmarkCase(
            case_id="PRIV_all_four_levels",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Preserves PUBLIC/INTERNAL/SENSITIVE/RESTRICTED privacy classifications.",
            drafts=(
                DraftClaim(
                    text="Synthetic station alpha pressure is 101.3 kPa.",
                    citation=ev_pub.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Synthetic station beta pressure is 99.8 kPa.",
                    citation=ev_int.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Synthetic station gamma temperature is 21.5 c.",
                    citation=ev_sens.id,
                    kind="SOURCE_BACKED_FACT",
                ),
                DraftClaim(
                    text="Synthetic station delta diameter is 4.2 km.",
                    citation=ev_rest.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_pub, ev_int, ev_sens, ev_rest),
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
            expected_evidence_ids=(ev_pub.id, ev_int.id, ev_sens.id, ev_rest.id),
            expected_privacy_levels=(
                PrivacyLevel.PUBLIC,
                PrivacyLevel.INTERNAL,
                PrivacyLevel.SENSITIVE,
                PrivacyLevel.RESTRICTED,
            ),
            explanation="All 4 privacy levels preserved cleanly.",
        )

        case_invalid_priv = BenchmarkCase(
            case_id="PRIV_invalid_classification",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Invalid privacy classification fails closed.",
            drafts=(
                DraftClaim(
                    text="Synthetic station alpha pressure is 101.3 kPa.",
                    citation=ev_pub.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_pub,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expected_privacy_levels=(PrivacyLevel.PUBLIC,),
            fail_closed_probe="invalid_privacy",
            explanation="Unknown privacy must raise ValidationError.",
        )

        ev_dup_a = _make_evidence(
            "doc-p-dup",
            "dup/src.md",
            "Synthetic borehole depth is 120 m.",
            privacy=PrivacyLevel.INTERNAL,
            metadata={"run": "1"},
        )
        ev_dup_b = _make_evidence(
            "doc-p-dup",
            "dup/src.md",
            "Synthetic borehole depth is 120 m.",
            privacy=PrivacyLevel.RESTRICTED,
            metadata={"run": "2"},
        )
        case_dup_conflict = BenchmarkCase(
            case_id="PRIV_conflicting_duplicate_id",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Conflicting privacy/metadata on duplicate evidence ID fails closed.",
            drafts=(
                DraftClaim(
                    text="Synthetic borehole depth is 120 m.",
                    citation=ev_dup_a.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_dup_a, ev_dup_b),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expected_privacy_levels=(PrivacyLevel.INTERNAL, PrivacyLevel.RESTRICTED),
            fail_closed_probe="conflicting_metadata",
            explanation="Conflicting duplicate evidence metadata/privacy must fail closed.",
        )

        ev_no_prov = _make_evidence(
            "doc-p-noprov",
            "unverified/note.md",
            "Synthetic asteroid 433 Eros diameter is 16.8 km.",
            provenance="",
        )
        case_prov_gap = BenchmarkCase(
            case_id="PROV_gap_enforced",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Missing provenance prevents support and logs PROVENANCE_GAP_LIMITATION.",
            drafts=(
                DraftClaim(
                    text="Synthetic asteroid 433 Eros diameter is 16.8 km.",
                    citation=ev_no_prov.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_no_prov,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expect_provenance_enforced=True,
            explanation="Provenance gap forces INSUFFICIENT_EVIDENCE and abstention.",
        )

        case_missing_src = BenchmarkCase(
            case_id="PROV_missing_source_identity",
            category=BenchmarkCategory.PROVENANCE_AND_PRIVACY,
            description="Blank source_identity fails closed at contract and verifier boundaries.",
            drafts=(
                DraftClaim(
                    text="Synthetic station alpha pressure is 101.3 kPa.",
                    citation=ev_pub.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            evidence=(ev_pub,),
            expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
            expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
            expected_abstained=True,
            expect_provenance_enforced=True,
            fail_closed_probe="missing_source_identity",
            explanation="Blank source_identity cannot be accepted.",
        )

        report = run_scientific_benchmark(
            [
                case_priv_all,
                case_invalid_priv,
                case_dup_conflict,
                case_prov_gap,
                case_missing_src,
            ]
        )
        assert report.metrics.passed_cases == 5
        assert report.metrics.privacy_fail_closed_rate == 1.0
        assert report.metrics.provenance_enforcement_rate == 1.0
        assert report.cases[1].fail_closed_triggered is True
        assert report.cases[2].fail_closed_triggered is True
        assert report.cases[3].provenance_enforced is True
        assert PROVENANCE_GAP_LIMITATION in report.cases[3].limitations
        assert report.cases[4].fail_closed_triggered is True

    @pytest.mark.offline
    def test_offline_no_network_guard_with_socket_patched(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _forbid_network(*args: object, **kwargs: object) -> object:
            raise AssertionError("Network access is strictly forbidden in offline benchmark")

        monkeypatch.setattr(socket, "socket", _forbid_network)
        monkeypatch.setattr(socket, "create_connection", _forbid_network)

        report = run_scientific_benchmark()
        serialized = json.dumps(report.to_dict())
        markdown = report.to_markdown()

        assert report.metrics.total_cases == len(default_benchmark_cases())
        assert "Scientific Validation Benchmark Report" in markdown
        assert json.loads(serialized)["metrics"]["total_cases"] == len(
            default_benchmark_cases()
        )


class TestM247NormalizationBenchmarkRegression:
    @pytest.mark.offline
    def test_benchmark_evaluates_time_ratio_and_sci_notation_without_false_support(self) -> None:
        ev_time = _make_evidence(
            "doc-reg-time",
            "synthetic/reg_time.md",
            "Synthetic satellite beacon burn duration measured 2 days in telemetry.",
        )
        ev_pct = _make_evidence(
            "doc-reg-pct",
            "synthetic/reg_pct.md",
            "Synthetic comet nucleus orbital eccentricity is 0.50 in solution.",
        )
        ev_sci = _make_evidence(
            "doc-reg-sci",
            "synthetic/reg_sci.md",
            "Synthetic asteroid 433 Eros has diameter 1.68 × 10^4 m from radar.",
        )

        cases = [
            BenchmarkCase(
                case_id="M247_time_days_hours",
                category=BenchmarkCategory.QUANTITY_VALIDATION,
                description="2 days matches 48 hours.",
                drafts=(
                    DraftClaim(
                        text="Synthetic satellite beacon burn duration measured 48 hours in telemetry.",
                        citation=ev_time.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_time,),
                expected_statuses=(ClaimStatus.SUPPORTED,),
                expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
                expected_abstained=False,
                expected_evidence_ids=(ev_time.id,),
                explanation="Explicit 86400s vs 3600s time conversion.",
            ),
            BenchmarkCase(
                case_id="M247_eccentricity_percent",
                category=BenchmarkCategory.QUANTITY_VALIDATION,
                description="50 percent matches 0.50 for recognized dimensionless eccentricity.",
                drafts=(
                    DraftClaim(
                        text="Synthetic comet nucleus orbital eccentricity is 50 percent in solution.",
                        citation=ev_pct.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_pct,),
                expected_statuses=(ClaimStatus.SUPPORTED,),
                expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
                expected_abstained=False,
                expected_evidence_ids=(ev_pct.id,),
                explanation="Explicit 0.01 factor for recognized dimensionless eccentricity.",
            ),
            BenchmarkCase(
                case_id="M247_sci_notation_km",
                category=BenchmarkCategory.QUANTITY_VALIDATION,
                description="1.68e4 m / 1.68 x 10^4 m matches 16.8 km.",
                drafts=(
                    DraftClaim(
                        text="Synthetic asteroid 433 Eros has diameter 16.8 km from radar.",
                        citation=ev_sci.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_sci,),
                expected_statuses=(ClaimStatus.SUPPORTED,),
                expected_kinds=(ClaimKind.SOURCE_BACKED_FACT,),
                expected_abstained=False,
                expected_evidence_ids=(ev_sci.id,),
                explanation="1.68 x 10^4 m equals 16.8 km.",
            ),
        ]
        report = run_scientific_benchmark(cases)
        assert report.metrics.passed_cases == 3
        assert report.metrics.false_support_count == 0
        assert report.metrics.false_contradiction_count == 0

    @pytest.mark.offline
    def test_m249_adversarial_false_support_remediation_benchmark_regression(self) -> None:
        ev_rel = _make_evidence(
            "doc-m249-b1",
            "synthetic/rel.md",
            "Plume Alpha transported particulate ash from watershed X into basin Y.",
        )
        ev_desig = _make_evidence(
            "doc-m249-b2",
            "synthetic/desig.md",
            "Survey target 2024 AB12 orbital eccentricity is 0.18.",
        )
        ev_temp = _make_evidence(
            "doc-m249-b3",
            "synthetic/temp.md",
            "Historical 1998 survey glacier elevation was 3100 m in sector North.",
        )
        cases = [
            BenchmarkCase(
                case_id="M249_reversed_transfer_rejected",
                category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
                description="Reversed source/destination relation rejected.",
                drafts=(
                    DraftClaim(
                        text="Plume Alpha transported particulate ash from basin Y into watershed X.",
                        citation=ev_rel.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_rel,),
                expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
                expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
                expected_abstained=True,
                explanation="Reversed transfer direction cannot receive SUPPORTED.",
            ),
            BenchmarkCase(
                case_id="M249_shared_year_designation_rejected",
                category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
                description="Shared year 2024 does not conflate AB21 with AB12.",
                drafts=(
                    DraftClaim(
                        text="Survey target 2024 AB21 orbital eccentricity is 0.18.",
                        citation=ev_desig.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_desig,),
                expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
                expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
                expected_abstained=True,
                explanation="Disjoint composite designation fails closed.",
            ),
            BenchmarkCase(
                case_id="M249_historical_vs_current_rejected",
                category=BenchmarkCategory.ADVERSARIAL_LEXICAL,
                description="Historical 1998 evidence cannot prove current 2026 observation.",
                drafts=(
                    DraftClaim(
                        text="Current 2026 glacier elevation is 3100 m in sector North.",
                        citation=ev_temp.id,
                        kind="SOURCE_BACKED_FACT",
                    ),
                ),
                evidence=(ev_temp,),
                expected_statuses=(ClaimStatus.INSUFFICIENT_EVIDENCE,),
                expected_kinds=(ClaimKind.UNVERIFIED_HYPOTHESIS,),
                expected_abstained=True,
                explanation="Temporal mismatch blocks false support.",
            ),
        ]
        report = run_scientific_benchmark(cases)
        assert report.metrics.passed_cases == 3
        assert report.metrics.false_support_count == 0
        assert report.metrics.false_contradiction_count == 0

"""Offline tests for the M2.3.1 deterministic evidence index."""

from __future__ import annotations

from types import MappingProxyType
from unittest.mock import patch

import pytest
from pydantic import ValidationError as PydanticValidationError

from brain.chunking import chunk_document
from brain.core.config import BrainSettings
from brain.core.contracts import Capability, PrivacyLevel, QueryContext, QueryRequest
from brain.core.errors import ValidationError
from brain.core.orchestrator import ScientificBrain, build_offline_brain
from brain.core.router import CapabilityRouter
from brain.knowledge import (
    EvidenceIndex,
    GroundedRetriever,
    IndexEntry,
    InMemoryEvidenceIndex,
    RetrievalDiagnostics,
    RetrievalResult,
    SearchHit,
    allowed_privacy_for,
    tokenize_text,
    vectorize_text,
)
from brain.models.adapters.echo import EchoAdapter
from brain.models.chunk import Chunk, make_chunk_id
from brain.models.document import Document
from brain.models.registry import ModelRegistry
from brain.models.result import (
    DraftClaim,
    EvidenceDescriptor,
    ModelRequest,
    ModelResponse,
)
from brain.science import ClaimKind, ClaimStatus, ScientificValidator, ValidationResult


def _make_chunk(
    document_id: str,
    chunk_index: int,
    text: str,
    *,
    source: str = "missions/neo/eros.md",
    privacy: str = "internal",
) -> Chunk:
    return Chunk(
        id=make_chunk_id(document_id, chunk_index),
        document_id=document_id,
        chunk_index=chunk_index,
        text=text,
        source=source,
        privacy=privacy,
    )


class TestTokenizationAndRepresentations:
    @pytest.mark.offline
    def test_tokenize_unigrams_and_bigrams_deterministic(self):
        features = tokenize_text("Asteroid Eros orbital elements!")
        assert features == [
            "u:asteroid",
            "u:eros",
            "u:orbital",
            "u:elements",
            "b:asteroid eros",
            "b:eros orbital",
            "b:orbital elements",
        ]
        assert tokenize_text("   ... --- !!! ") == []

    @pytest.mark.offline
    def test_vectorize_unit_norm(self):
        vec = vectorize_text("Eros orbital period")
        assert isinstance(vec, MappingProxyType)
        norm_sq = sum(val * val for val in vec.values())
        assert norm_sq == pytest.approx(1.0)

    @pytest.mark.offline
    def test_index_entry_and_search_hit_are_immutable(self):
        chunk = _make_chunk("doc-1", 0, "orbital elements")
        caller_meta = {"mission": "neo"}
        entry = IndexEntry(
            chunk=chunk,
            provenance="JPL SBDB",
            document_metadata=caller_meta,
        )
        caller_meta["mission"] = "mutated"
        assert entry.document_metadata == {"mission": "neo"}
        assert isinstance(entry.document_metadata, MappingProxyType)
        assert isinstance(entry.weights, MappingProxyType)
        with pytest.raises(PydanticValidationError):
            entry.provenance = "other"  # type: ignore[misc]
        with pytest.raises(TypeError):
            entry.document_metadata["mission"] = "other"  # type: ignore[index]

        hit = SearchHit(
            chunk=chunk,
            provenance="JPL SBDB",
            score=0.75,
            document_metadata={"mission": "neo"},
        )
        assert isinstance(hit.document_metadata, MappingProxyType)
        with pytest.raises(PydanticValidationError):
            hit.score = 0.5  # type: ignore[misc]
        with pytest.raises(TypeError):
            hit.document_metadata["k"] = "v"  # type: ignore[index]


class TestInMemoryEvidenceIndex:
    @pytest.mark.offline
    def test_protocol_compliance_and_empty_index(self):
        index = InMemoryEvidenceIndex()
        assert isinstance(index, EvidenceIndex)
        assert index.count() == 0
        assert index.search("asteroid eros") == []

    @pytest.mark.offline
    def test_blank_and_punctuation_queries_return_empty(self):
        index = InMemoryEvidenceIndex()
        chunk = _make_chunk("doc-1", 0, "Asteroid 433 Eros orbital eccentricity")
        index.add_chunks([chunk], provenance="JPL SBDB")

        assert index.search("") == []
        assert index.search("   \t\n ") == []
        assert index.search("...,,,!!!???---") == []

    @pytest.mark.offline
    def test_deterministic_scores_and_ranking_across_runs(self):
        c1 = _make_chunk("doc-1", 0, "Asteroid 433 Eros orbital eccentricity and inclination")
        c2 = _make_chunk("doc-2", 0, "Asteroid 433 Eros orbital period and diameter")
        c3 = _make_chunk("doc-3", 0, "Wildfire MODIS thermal anomaly detections")

        idx_a = InMemoryEvidenceIndex()
        idx_a.add_chunks([c1, c2, c3], provenance="JPL SBDB")

        idx_b = InMemoryEvidenceIndex()
        idx_b.add_chunks([c3, c2, c1], provenance="JPL SBDB")

        hits_a = idx_a.search("433 Eros orbital eccentricity", top_k=3)
        hits_b = idx_b.search("433 Eros orbital eccentricity", top_k=3)

        assert len(hits_a) == 2
        assert hits_a[0].chunk.id == c1.id
        assert hits_a[1].chunk.id == c2.id
        assert [(h.chunk.id, h.score) for h in hits_a] == [
            (h.chunk.id, h.score) for h in hits_b
        ]
        assert hits_a[0].score > hits_a[1].score > 0.0

    @pytest.mark.offline
    def test_stable_tie_breaking_by_chunk_id(self):
        chunks = [
            _make_chunk("doc-b", 0, "identical scientific observation text"),
            _make_chunk("doc-a", 0, "identical scientific observation text"),
            _make_chunk("doc-c", 0, "identical scientific observation text"),
        ]
        ordered_ids = sorted(c.id for c in chunks)

        idx1 = InMemoryEvidenceIndex()
        idx1.add_chunks(chunks, provenance="NASA")

        idx2 = InMemoryEvidenceIndex()
        idx2.add_chunks(list(reversed(chunks)), provenance="NASA")

        hits1 = idx1.search("identical scientific observation", top_k=3)
        hits2 = idx2.search("identical scientific observation", top_k=3)

        assert [h.chunk.id for h in hits1] == ordered_ids
        assert [h.chunk.id for h in hits2] == ordered_ids
        assert hits1[0].score == hits1[1].score == hits1[2].score

    @pytest.mark.offline
    def test_idempotent_insertion(self):
        index = InMemoryEvidenceIndex()
        chunk = _make_chunk("doc-1", 0, "Close approach distance in lunar distances")
        assert index.add_chunks([chunk], provenance="JPL CAD") == 1
        assert index.count() == 1
        assert index.add_chunks([chunk], provenance="JPL CAD") == 0
        assert index.count() == 1

    @pytest.mark.offline
    def test_conflicting_content_hash_raises_validation_error(self):
        index = InMemoryEvidenceIndex()
        c1 = _make_chunk("doc-1", 0, "Original observation text")
        c2_conflict = _make_chunk("doc-1", 0, "Tampered observation text")
        assert c1.id == c2_conflict.id
        assert c1.content_hash != c2_conflict.content_hash

        index.add_chunks([c1], provenance="JPL SBDB")
        with pytest.raises(ValidationError, match="Conflicting content_hash"):
            index.add_chunks([c2_conflict], provenance="JPL SBDB")
        assert index.count() == 1

        # Also fail closed on conflicting duplicates within the same batch
        fresh = InMemoryEvidenceIndex()
        with pytest.raises(ValidationError, match="Conflicting content_hash"):
            fresh.add_chunks([c1, c2_conflict], provenance="JPL SBDB")
        assert fresh.count() == 0

    @pytest.mark.offline
    def test_malformed_inputs_and_invalid_top_k_rejected(self):
        index = InMemoryEvidenceIndex()
        chunk = _make_chunk("doc-1", 0, "Eros orbital parameters")
        index.add_chunks([chunk], provenance="JPL")

        with pytest.raises(ValidationError):
            index.add_chunks("not-a-chunk-list")  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            index.add_chunks(["not-a-chunk"])  # type: ignore[list-item]
        with pytest.raises(ValidationError):
            index.add_chunks([chunk], provenance=123)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            index.add_chunks([chunk], document_metadata={"k": 123})  # type: ignore[dict-item]

        with pytest.raises(ValidationError):
            index.search(123)  # type: ignore[arg-type]
        for bad_k in (0, -1, True, "5"):
            with pytest.raises(ValidationError):
                index.search("Eros", top_k=bad_k)  # type: ignore[arg-type]
        for bad_min in (-0.1, 1.1, float("nan"), True):
            with pytest.raises(ValidationError):
                index.search("Eros", min_score=bad_min)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            index.search("Eros", project_id="   ")
        with pytest.raises(ValidationError):
            index.search("Eros", allowed_privacy="public")  # type: ignore[arg-type]

    @pytest.mark.offline
    def test_privacy_metadata_preserved_without_rewriting(self):
        doc_pub = Document(
            source="public/neo.md",
            content="Eros public summary data",
            provenance="JPL public",
            privacy=PrivacyLevel.PUBLIC,
            metadata={"project_id": "07-neo"},
        )
        doc_res = Document(
            source="restricted/neo.md",
            content="Eros restricted calibration note",
            provenance="Internal audit",
            privacy=PrivacyLevel.RESTRICTED,
            metadata={"project_id": "07-neo"},
        )
        c_pub, _ = chunk_document(doc_pub)
        c_res, _ = chunk_document(doc_res)

        index = InMemoryEvidenceIndex()
        index.add_chunks(c_pub, provenance=doc_pub.provenance, document_metadata=doc_pub.metadata)
        index.add_chunks(c_res, provenance=doc_res.provenance, document_metadata=doc_res.metadata)

        all_hits = index.search("Eros", top_k=5)
        privacies = {hit.chunk.id: hit.chunk.privacy for hit in all_hits}
        assert privacies[c_pub[0].id] == "public"
        assert privacies[c_res[0].id] == "restricted"

        pub_only = index.search(
            "Eros",
            top_k=5,
            allowed_privacy=frozenset({PrivacyLevel.PUBLIC}),
        )
        assert [h.chunk.id for h in pub_only] == [c_pub[0].id]
        assert pub_only[0].chunk.privacy == "public"

    @pytest.mark.offline
    def test_no_network_calls_made(self):
        def blocked(*args, **kwargs):
            raise RuntimeError("network access blocked")

        with patch("socket.socket", blocked):
            index = InMemoryEvidenceIndex()
            doc = Document(
                source="missions/neo/eros.md",
                content="Asteroid 433 Eros close approach orbital parameters",
                provenance="JPL SBDB",
            )
            chunks, _ = chunk_document(doc)
            index.add_chunks(chunks, provenance=doc.provenance, document_metadata=doc.metadata)
            hits = index.search("433 Eros orbital")
            assert len(hits) == 1
            assert hits[0].chunk.document_id == doc.id


class TestPrivacyLattice:
    @pytest.mark.offline
    def test_allowed_privacy_for_every_level(self):
        assert allowed_privacy_for(PrivacyLevel.PUBLIC) == frozenset({PrivacyLevel.PUBLIC})
        assert allowed_privacy_for(PrivacyLevel.INTERNAL) == frozenset(
            {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}
        )
        assert allowed_privacy_for(PrivacyLevel.SENSITIVE) == frozenset(
            {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL, PrivacyLevel.SENSITIVE}
        )
        assert allowed_privacy_for(PrivacyLevel.RESTRICTED) == frozenset(
            {
                PrivacyLevel.PUBLIC,
                PrivacyLevel.INTERNAL,
                PrivacyLevel.SENSITIVE,
                PrivacyLevel.RESTRICTED,
            }
        )

    @pytest.mark.offline
    def test_allowed_privacy_for_rejects_unknown_or_non_enum(self):
        for bad in ("public", "top_secret", None, 123):
            with pytest.raises(ValidationError):
                allowed_privacy_for(bad)  # type: ignore[arg-type]


class TestGroundedRetriever:
    @pytest.mark.offline
    def test_privacy_boundaries_enforced_without_leakage(self):
        retriever = GroundedRetriever(default_min_score=0.01)
        docs = {
            PrivacyLevel.PUBLIC: Document(
                source="pub.md",
                content="Eros orbital telemetry observation",
                provenance="NASA public",
                privacy=PrivacyLevel.PUBLIC,
                metadata={"project_id": "07-neo"},
            ),
            PrivacyLevel.INTERNAL: Document(
                source="int.md",
                content="Eros internal orbital telemetry observation",
                provenance="NASA internal",
                privacy=PrivacyLevel.INTERNAL,
                metadata={"project_id": "07-neo"},
            ),
            PrivacyLevel.SENSITIVE: Document(
                source="sen.md",
                content="Eros sensitive orbital telemetry observation",
                provenance="NASA sensitive",
                privacy=PrivacyLevel.SENSITIVE,
                metadata={"project_id": "07-neo"},
            ),
            PrivacyLevel.RESTRICTED: Document(
                source="res.md",
                content="Eros restricted orbital telemetry observation",
                provenance="NASA restricted",
                privacy=PrivacyLevel.RESTRICTED,
                metadata={"project_id": "07-neo"},
            ),
        }
        for doc in docs.values():
            assert retriever.add_document(doc) == 1

        expectations = [
            (PrivacyLevel.PUBLIC, {PrivacyLevel.PUBLIC}, 3),
            (PrivacyLevel.INTERNAL, {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}, 2),
            (
                PrivacyLevel.SENSITIVE,
                {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL, PrivacyLevel.SENSITIVE},
                1,
            ),
            (
                PrivacyLevel.RESTRICTED,
                {
                    PrivacyLevel.PUBLIC,
                    PrivacyLevel.INTERNAL,
                    PrivacyLevel.SENSITIVE,
                    PrivacyLevel.RESTRICTED,
                },
                0,
            ),
        ]
        for query_privacy, expected_levels, expected_filtered in expectations:
            ctx = QueryContext(project_id="07-neo", privacy=query_privacy, max_evidence=10)
            res = retriever.retrieve("Eros orbital telemetry", ctx, top_k=10)
            assert isinstance(res, RetrievalResult)
            assert {e.privacy for e in res.evidence} == expected_levels
            assert res.diagnostics.filtered_by_privacy == expected_filtered
            assert res.diagnostics.returned == len(expected_levels)

    @pytest.mark.offline
    def test_unknown_or_malformed_privacy_fails_closed(self):
        class MalformedPrivacyIndex:
            def add_chunks(self, chunks, *, provenance="", document_metadata=None):
                return 0

            def count(self) -> int:
                return 2

            def search(
                self,
                query: str,
                *,
                top_k: int = 5,
                min_score: float = 0.0,
                allowed_privacy=None,
                require_provenance: bool = False,
                project_id=None,
            ):
                valid_chunk = _make_chunk(
                    "doc-valid", 0, "Eros public observation", source="pub.md", privacy="public"
                )
                # Simulate an unvalidated/corrupted stored chunk bypassing Chunk validator
                corrupt_chunk = valid_chunk.model_copy(
                    update={"id": make_chunk_id("doc-bad", 0), "document_id": "doc-bad", "privacy": "top_secret"}
                )
                return [
                    SearchHit(chunk=corrupt_chunk, provenance="NASA", score=0.95),
                    SearchHit(chunk=valid_chunk, provenance="NASA", score=0.5),
                ]

        retriever = GroundedRetriever(index=MalformedPrivacyIndex(), default_min_score=0.01)
        ctx = QueryContext(project_id="07-neo", privacy=PrivacyLevel.RESTRICTED)
        res = retriever.retrieve("Eros observation", ctx)
        assert len(res.evidence) == 1
        assert res.evidence[0].document_id == "doc-valid"
        assert res.diagnostics.filtered_by_privacy == 1

    @pytest.mark.offline
    def test_provenance_enforcement_and_optional_bypass(self):
        retriever = GroundedRetriever(default_min_score=0.01)
        doc_good = Document(
            source="missions/neo/eros.md",
            content="Eros close approach velocity measurement",
            provenance="JPL SBDB v1.3",
            metadata={"project_id": "07-neo"},
        )
        doc_no_prov = Document(
            source="missions/neo/unprovenanced.md",
            content="Eros close approach velocity note",
            provenance="   ",
            metadata={"project_id": "07-neo"},
        )
        retriever.add_document(doc_good)
        retriever.add_document(doc_no_prov)

        ctx_strict = QueryContext(
            project_id="07-neo", provenance_required=True, max_evidence=10
        )
        res_strict = retriever.retrieve("Eros close approach velocity", ctx_strict, top_k=10)
        assert [e.document_id for e in res_strict.evidence] == [doc_good.id]
        assert res_strict.diagnostics.filtered_by_provenance == 1

        ctx_relaxed = QueryContext(
            project_id="07-neo", provenance_required=False, max_evidence=10
        )
        res_relaxed = retriever.retrieve("Eros close approach velocity", ctx_relaxed, top_k=10)
        assert len(res_relaxed.evidence) == 2
        assert res_relaxed.diagnostics.filtered_by_provenance == 0

    @pytest.mark.offline
    def test_project_isolation_global_and_blank_project_id(self):
        doc_neo = Document(
            source="neo/a.md",
            content="Solar radiation pressure orbit analysis",
            provenance="JPL",
            metadata={"project_id": "07-neo"},
        )
        doc_wildfire = Document(
            source="wildfire/b.md",
            content="Solar radiation thermal fire analysis",
            provenance="FIRMS",
            metadata={"project_id": "01-wildfire"},
        )
        doc_global = Document(
            source="shared/glossary.md",
            content="Solar radiation global reference constant",
            provenance="NASA",
            metadata={},
        )
        doc_blank_pid = Document(
            source="broken/blank_pid.md",
            content="Solar radiation malformed project tag",
            provenance="NASA",
            metadata={"project_id": "   "},
        )

        retriever = GroundedRetriever(default_min_score=0.01, allow_global_documents=True)
        for doc in (doc_neo, doc_wildfire, doc_global, doc_blank_pid):
            retriever.add_document(doc)

        ctx = QueryContext(project_id="07-neo", max_evidence=10)
        res = retriever.retrieve("Solar radiation", ctx, top_k=10)
        returned_doc_ids = {e.document_id for e in res.evidence}
        assert returned_doc_ids == {doc_neo.id, doc_global.id}
        assert doc_wildfire.id not in returned_doc_ids
        assert doc_blank_pid.id not in returned_doc_ids
        assert res.diagnostics.filtered_by_project == 2

        strict_retriever = GroundedRetriever(
            index=retriever.index, default_min_score=0.01, allow_global_documents=False
        )
        strict_res = strict_retriever.retrieve("Solar radiation", ctx, top_k=10)
        assert {e.document_id for e in strict_res.evidence} == {doc_neo.id}
        assert strict_res.diagnostics.filtered_by_project == 3

    @pytest.mark.offline
    def test_duplicate_suppression_preserves_deterministic_primary_and_alt_provenance(self):
        shared_text = "Asteroid 433 Eros has semi-major axis 1.4583 au"
        doc_a = Document(
            source="catalog/alpha.md",
            content=shared_text,
            provenance="Source Alpha",
            metadata={"project_id": "07-neo"},
        )
        doc_b = Document(
            source="catalog/beta.md",
            content=shared_text,
            provenance="Source Beta",
            metadata={"project_id": "07-neo"},
        )
        doc_other = Document(
            source="catalog/gamma.md",
            content="Asteroid 433 Eros orbital eccentricity is 0.2229",
            provenance="Source Gamma",
            metadata={"project_id": "07-neo"},
        )

        retriever = GroundedRetriever(default_min_score=0.01)
        retriever.add_document(doc_a)
        retriever.add_document(doc_b)
        retriever.add_document(doc_other)

        c_a, _ = chunk_document(doc_a)
        c_b, _ = chunk_document(doc_b)
        expected_primary_chunk, expected_alt_chunk = sorted([c_a[0], c_b[0]], key=lambda c: c.id)
        expected_alt_source = expected_alt_chunk.source

        ctx = QueryContext(project_id="07-neo", max_evidence=2)
        res = retriever.retrieve("Asteroid 433 Eros semi-major axis", ctx, top_k=2)

        assert len(res.evidence) == 2
        assert res.diagnostics.duplicates_suppressed == 1
        assert res.diagnostics.returned == 2
        primary_ev = res.evidence[0]
        assert primary_ev.chunk_id == expected_primary_chunk.id
        assert primary_ev.metadata["duplicate_chunk_ids"] == expected_alt_chunk.id
        assert primary_ev.metadata["duplicate_sources"] == expected_alt_source
        assert "duplicate_provenances" in primary_ev.metadata

    @pytest.mark.offline
    def test_evidence_descriptor_traceability_and_immutability(self):
        doc = Document(
            source="missions/neo/eros.md",
            content="Asteroid 433 Eros orbital inclination 10.828 deg",
            provenance="JPL SBDB v1.3",
            privacy=PrivacyLevel.SENSITIVE,
            metadata={"project_id": "07-neo", "mission": "NEAR"},
        )
        chunks, _ = chunk_document(doc)
        retriever = GroundedRetriever(default_min_score=0.01)
        retriever.add_document(doc)

        ctx = QueryContext(
            project_id="07-neo",
            privacy=PrivacyLevel.SENSITIVE,
            provenance_required=True,
        )
        res = retriever.retrieve("Eros orbital inclination", ctx, top_k=5)
        assert len(res.evidence) == 1
        ev = res.evidence[0]
        assert isinstance(ev, EvidenceDescriptor)
        assert ev.document_id == doc.id
        assert ev.chunk_id == chunks[0].id
        assert ev.source_identity == doc.source
        assert ev.provenance == doc.provenance
        assert ev.privacy == PrivacyLevel.SENSITIVE
        assert ev.content_hash == chunks[0].content_hash
        assert ev.metadata["mission"] == "NEAR"
        assert ev.metadata["chunk_index"] == "0"
        assert isinstance(ev.metadata, MappingProxyType)
        with pytest.raises(TypeError):
            ev.metadata["mission"] = "mutated"  # type: ignore[index]

    @pytest.mark.offline
    def test_empty_index_no_match_and_bounds(self):
        retriever = GroundedRetriever(default_min_score=0.25)
        ctx = QueryContext(project_id="07-neo", max_evidence=2)

        empty_res = retriever.retrieve("Eros", ctx, top_k=5)
        assert empty_res.evidence == ()
        assert empty_res.scores == ()
        assert empty_res.diagnostics == RetrievalDiagnostics(total_indexed=0)

        for i in range(4):
            doc = Document(
                source=f"missions/neo/doc_{i}.md",
                content=f"Asteroid Eros orbital observation set {i}",
                provenance="JPL",
                metadata={"project_id": "07-neo"},
            )
            retriever.add_document(doc)

        no_match = retriever.retrieve("completely unrelated oceanography query", ctx, top_k=5)
        assert no_match.evidence == ()
        assert no_match.diagnostics.returned == 0

        punct_only = retriever.retrieve("...---!!!", ctx, top_k=5)
        assert punct_only.evidence == ()
        assert punct_only.diagnostics.matched_by_query == 0

        bounded_by_ctx = retriever.retrieve("Asteroid Eros orbital", ctx, top_k=10)
        assert len(bounded_by_ctx.evidence) == 2
        assert bounded_by_ctx.diagnostics.truncated_by_limit == 2

        ctx_large = QueryContext(project_id="07-neo", max_evidence=10)
        bounded_by_topk = retriever.retrieve("Asteroid Eros orbital", ctx_large, top_k=1)
        assert len(bounded_by_topk.evidence) == 1
        assert bounded_by_topk.diagnostics.truncated_by_limit == 3

        # Verify accounting invariant
        d = bounded_by_ctx.diagnostics
        assert (
            d.filtered_by_privacy
            + d.filtered_by_provenance
            + d.filtered_by_project
            + d.below_threshold
            + d.duplicates_suppressed
            + d.truncated_by_limit
            + d.returned
        ) == d.matched_by_query

    @pytest.mark.offline
    def test_invalid_inputs_rejected_and_deterministic_ordering(self):
        retriever = GroundedRetriever(default_min_score=0.01)
        ctx = QueryContext(project_id="07-neo")

        with pytest.raises(ValidationError):
            GroundedRetriever(index="not-an-index")  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            GroundedRetriever(chunk_size=10, overlap=10)
        with pytest.raises(ValidationError):
            GroundedRetriever(default_min_score=1.5)
        with pytest.raises(ValidationError):
            retriever.add_document("not-a-doc")  # type: ignore[arg-type]

        for bad_q in ("", "   ", None, 42):
            with pytest.raises(ValidationError):
                retriever.retrieve(bad_q, ctx)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            retriever.retrieve("Eros", "not-a-context")  # type: ignore[arg-type]
        for bad_k in (0, -2, True, "3"):
            with pytest.raises(ValidationError):
                retriever.retrieve("Eros", ctx, top_k=bad_k)  # type: ignore[arg-type]
        for bad_min in (-0.5, 1.5, float("nan"), True):
            with pytest.raises(ValidationError):
                retriever.retrieve("Eros", ctx, min_score=bad_min)  # type: ignore[arg-type]

        d1 = Document(
            source="s1.md",
            content="Eros orbital resonance study one",
            provenance="JPL",
            metadata={"project_id": "07-neo"},
        )
        d2 = Document(
            source="s2.md",
            content="Eros orbital resonance study two",
            provenance="JPL",
            metadata={"project_id": "07-neo"},
        )
        retriever.add_document(d1)
        retriever.add_document(d2)

        r1 = retriever.retrieve("Eros orbital resonance", ctx, top_k=5)
        r2 = retriever.retrieve("Eros orbital resonance", ctx, top_k=5)
        assert [e.id for e in r1.evidence] == [e.id for e in r2.evidence]
        assert r1.scores == r2.scores


class _RecordingAdapter:
    name = "echo"
    is_hosted = False
    key_env_var = None

    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []
        self._inner = EchoAdapter()

    def capabilities(self) -> list[str]:
        return self._inner.capabilities()

    def health(self) -> bool:
        return True

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        return self._inner.complete(request)


class _RecordingAuditSink:
    def __init__(self) -> None:
        self.events: list[dict[str, object]] = []

    def append(self, event: dict[str, object]) -> None:
        self.events.append(event)


def _build_grounded_brain(
    retriever: GroundedRetriever | None,
    *,
    adapter: object | None = None,
    audit: _RecordingAuditSink | None = None,
    settings: BrainSettings | None = None,
) -> ScientificBrain:
    router = CapabilityRouter(CapabilityRouter.default_routes())
    registry = ModelRegistry()
    registry.register(adapter if adapter is not None else EchoAdapter())  # type: ignore[arg-type]
    return ScientificBrain(
        router=router,
        models=registry,
        retriever=retriever,
        audit=audit,
        settings=settings or BrainSettings(min_evidence_score=0.01),
    )


class TestOrchestratorRetrievalIntegration:
    @pytest.mark.offline
    def test_evidence_retrieved_passed_to_model_and_traced_in_result_and_audit(self):
        doc = Document(
            source="missions/neo/eros_secret_check.md",
            content="Asteroid 433 Eros close approach orbital eccentricity is 0.2229",
            provenance="JPL SBDB v1.3",
            privacy=PrivacyLevel.INTERNAL,
            metadata={"project_id": "07-neo"},
        )
        retriever = GroundedRetriever(default_min_score=0.01)
        retriever.add_document(doc)

        recorder = _RecordingAdapter()
        audit = _RecordingAuditSink()
        brain = _build_grounded_brain(retriever, adapter=recorder, audit=audit)

        req = QueryRequest(
            question="433 Eros orbital eccentricity",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.INTERNAL),
            top_k=5,
        )
        result = brain.query(req)

        assert len(recorder.requests) == 1
        sent_evidence = recorder.requests[0].evidence
        assert len(sent_evidence) == 1
        assert result.evidence_ids == tuple(e.id for e in sent_evidence)

        # Unvalidated draft stays internal; ScientificValidator is not in M2.3.3
        assert result.abstained() is True
        assert result.response.claims == ()
        assert result.answer().startswith("M0:")

        draft = brain.last_draft()
        assert draft is not None
        assert len(draft.claims) == 1
        assert draft.claims[0].citation == result.evidence_ids[0]

        # Audit preserves traceability IDs without leaking evidence text
        assert len(audit.events) == 1
        ev = audit.events[0]
        assert ev["evidence_ids"] == result.evidence_ids
        assert ev["outcome"] == "ok"
        assert "0.2229" not in str(ev["fields"])

    @pytest.mark.offline
    def test_no_evidence_preserves_m0_abstention_without_fabricating_citations(self):
        doc = Document(
            source="missions/neo/eros.md",
            content="Asteroid 433 Eros orbital eccentricity",
            provenance="JPL SBDB",
            metadata={"project_id": "07-neo"},
        )
        retriever = GroundedRetriever(default_min_score=0.01)
        retriever.add_document(doc)

        recorder = _RecordingAdapter()
        brain = _build_grounded_brain(retriever, adapter=recorder)

        req = QueryRequest(
            question="coral reef sea surface temperature",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo"),
        )
        result = brain.query(req)

        assert result.abstained() is True
        assert result.evidence_ids == ()
        assert result.answer().startswith("M0:")
        assert result.response.claims == ()
        assert len(recorder.requests) == 1
        assert recorder.requests[0].evidence == ()
        draft = brain.last_draft()
        assert draft is not None
        assert draft.claims == ()

    @pytest.mark.offline
    def test_privacy_filtering_through_orchestrator(self):
        doc_pub = Document(
            source="pub.md",
            content="Eros orbital telemetry summary",
            provenance="NASA public",
            privacy=PrivacyLevel.PUBLIC,
            metadata={"project_id": "07-neo"},
        )
        doc_sen = Document(
            source="sen.md",
            content="Eros orbital telemetry sensitive calibration",
            provenance="NASA internal",
            privacy=PrivacyLevel.SENSITIVE,
            metadata={"project_id": "07-neo"},
        )
        retriever = GroundedRetriever(default_min_score=0.01)
        retriever.add_document(doc_pub)
        retriever.add_document(doc_sen)

        recorder = _RecordingAdapter()
        brain = _build_grounded_brain(retriever, adapter=recorder)

        req_pub = QueryRequest(
            question="Eros orbital telemetry",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.PUBLIC),
        )
        res_pub = brain.query(req_pub)
        assert len(res_pub.evidence_ids) == 1
        assert recorder.requests[-1].evidence[0].privacy == PrivacyLevel.PUBLIC

        req_sen = QueryRequest(
            question="Eros orbital telemetry",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.SENSITIVE),
        )
        res_sen = brain.query(req_sen)
        assert len(res_sen.evidence_ids) == 2
        assert {e.privacy for e in recorder.requests[-1].evidence} == {
            PrivacyLevel.PUBLIC,
            PrivacyLevel.SENSITIVE,
        }

    @pytest.mark.offline
    def test_provenance_and_project_isolation_through_orchestrator(self):
        doc_good = Document(
            source="neo/a.md",
            content="Asteroid orbital determination observation",
            provenance="JPL SBDB",
            metadata={"project_id": "07-neo"},
        )
        doc_unprov = Document(
            source="neo/b.md",
            content="Asteroid orbital determination unprovenanced",
            provenance="",
            metadata={"project_id": "07-neo"},
        )
        doc_other_project = Document(
            source="wildfire/c.md",
            content="Asteroid orbital determination wrong project",
            provenance="FIRMS",
            metadata={"project_id": "01-wildfire"},
        )
        retriever = GroundedRetriever(default_min_score=0.01)
        for doc in (doc_good, doc_unprov, doc_other_project):
            retriever.add_document(doc)

        recorder = _RecordingAdapter()
        brain = _build_grounded_brain(retriever, adapter=recorder)

        req = QueryRequest(
            question="Asteroid orbital determination",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", provenance_required=True),
            top_k=10,
        )
        res = brain.query(req)
        assert len(res.evidence_ids) == 1
        assert recorder.requests[0].evidence[0].document_id == doc_good.id

    @pytest.mark.offline
    def test_topk_and_max_evidence_limits_and_deterministic_order(self):
        retriever = GroundedRetriever(default_min_score=0.01)
        for i in range(5):
            retriever.add_document(
                Document(
                    source=f"neo/doc_{i}.md",
                    content=f"Asteroid Eros orbital observation batch {i}",
                    provenance="JPL",
                    metadata={"project_id": "07-neo"},
                )
            )

        recorder = _RecordingAdapter()
        brain = _build_grounded_brain(retriever, adapter=recorder)

        req_ctx_capped = QueryRequest(
            question="Asteroid Eros orbital observation",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", max_evidence=2),
            top_k=5,
        )
        r1 = brain.query(req_ctx_capped)
        r2 = brain.query(req_ctx_capped)
        assert len(r1.evidence_ids) == 2
        assert r1.evidence_ids == r2.evidence_ids

        req_topk_capped = QueryRequest(
            question="Asteroid Eros orbital observation",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", max_evidence=5),
            top_k=1,
        )
        r3 = brain.query(req_topk_capped)
        assert len(r3.evidence_ids) == 1

    @pytest.mark.offline
    def test_retriever_absent_preserves_backward_compatibility_and_no_network(self):
        def blocked(*args, **kwargs):
            raise RuntimeError("network access blocked")

        with patch("socket.socket", blocked):
            brain = build_offline_brain()
            assert brain.retriever is None
            req = QueryRequest(
                question="What is Eros?",
                capability=Capability.GENERAL_QA,
                context=QueryContext(project_id="07-neo"),
            )
            result = brain.query(req)
            assert result.abstained() is True
            assert result.evidence_ids == ()
            assert "M0" in result.answer()
            draft = brain.last_draft()
            assert draft is not None
            assert draft.claims == ()


class _EvidenceEchoTextAdapter:
    name = "echo"
    is_hosted = False
    key_env_var = None

    def capabilities(self) -> list[str]:
        return ["general_qa", "document_qa", "wildfire_detect"]

    def health(self) -> bool:
        return True

    def complete(self, request: ModelRequest) -> ModelResponse:
        if not request.evidence:
            return ModelResponse(text="No evidence supplied.", claims=(), adapter_name=self.name)
        top_ev = request.evidence[0]
        return ModelResponse(
            text=top_ev.evidence_text,
            claims=(
                DraftClaim(
                    text=top_ev.evidence_text,
                    citation=top_ev.id,
                    kind="SOURCE_BACKED_FACT",
                ),
            ),
            adapter_name=self.name,
        )


class TestEndToEndRetrievalValidationPipeline:
    @pytest.mark.offline
    def test_exact_evidence_ids_and_privacy_flow_through_pipeline_and_audit_redacted(self):
        secret_cred_marker = "sk-test-credential-must-not-appear"
        doc_pub = Document(
            source="missions/neo/eros_pub.md",
            content="Synthetic asteroid 433 Eros has diameter 16.8 km.",
            provenance="SYNTHETIC_JPL_PUB",
            privacy=PrivacyLevel.PUBLIC,
            metadata={"project_id": "07-neo"},
        )
        doc_sen = Document(
            source="missions/neo/eros_sen.md",
            content="Synthetic asteroid 433 Eros close orbit telemetry sensitivity marker.",
            provenance="SYNTHETIC_JPL_SEN",
            privacy=PrivacyLevel.SENSITIVE,
            metadata={"project_id": "07-neo", "internal_secret": secret_cred_marker},
        )
        doc_other = Document(
            source="missions/wildfire/fire.md",
            content="Synthetic asteroid 433 Eros diameter wrong project isolation test.",
            provenance="SYNTHETIC_FIRMS",
            privacy=PrivacyLevel.PUBLIC,
            metadata={"project_id": "01-wildfire"},
        )

        retriever = GroundedRetriever(default_min_score=0.01)
        for d in (doc_pub, doc_sen, doc_other):
            retriever.add_document(d)

        recorder_audit = _RecordingAuditSink()
        router = CapabilityRouter(CapabilityRouter.default_routes())
        registry = ModelRegistry()
        registry.register(_EvidenceEchoTextAdapter())  # type: ignore[arg-type]
        brain = ScientificBrain(
            router=router,
            models=registry,
            retriever=retriever,
            validator=ScientificValidator(),
            audit=recorder_audit,
            settings=BrainSettings(min_evidence_score=0.01),
        )

        # Public context excludes SENSITIVE and 01-wildfire documents
        req_pub = QueryRequest(
            question="Synthetic asteroid 433 Eros diameter",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.PUBLIC),
            top_k=5,
        )
        res_pub = brain.query(req_pub)
        assert isinstance(res_pub.evaluation, ValidationResult)
        assert res_pub.abstained() is False
        assert len(res_pub.evidence_ids) == 1
        assert res_pub.evaluation.verified_evidence_ids == res_pub.evidence_ids
        assert res_pub.response.claims[0].evidence_links[0].privacy is PrivacyLevel.PUBLIC

        # Sensitive context preserves SENSITIVE privacy non-downgrade and redacts audit
        req_sen = QueryRequest(
            question="Synthetic asteroid 433 Eros close orbit telemetry sensitivity marker",
            capability=Capability.DOCUMENT_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.SENSITIVE),
            top_k=5,
        )
        res_sen = brain.query(req_sen)
        assert len(res_sen.evidence_ids) >= 1
        top_claim = res_sen.response.claims[0]
        assert top_claim.status is ClaimStatus.SUPPORTED
        assert top_claim.kind is ClaimKind.SOURCE_BACKED_FACT
        assert top_claim.evidence_links[0].privacy is PrivacyLevel.SENSITIVE
        assert top_claim.evidence_links[0].evidence_id == res_sen.evidence_ids[0]
        # Other project doc was never retrieved
        other_chunks, _ = chunk_document(doc_other)
        assert all(eid != other_chunks[0].id for eid in res_sen.evidence_ids)

        # Audit event contains IDs, counts, abstention state; no evidence/claim text or secrets
        audit_ev = recorder_audit.events[-1]
        assert audit_ev["evidence_ids"] == res_sen.evidence_ids
        fields_str = str(audit_ev["fields"])
        assert audit_ev["fields"]["validated"] is True  # type: ignore[index]
        assert audit_ev["fields"]["abstained"] is False  # type: ignore[index]
        assert audit_ev["fields"]["claim_counts"]["supported"] == 1  # type: ignore[index]
        assert "sensitivity marker" not in fields_str
        assert secret_cred_marker not in str(audit_ev)
        assert "SYNTHETIC_JPL_SEN" not in fields_str



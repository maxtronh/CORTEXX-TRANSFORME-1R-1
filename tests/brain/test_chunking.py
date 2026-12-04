"""Offline tests for the M2 Document, Chunk, and deterministic chunking modules."""

from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from brain.chunking import chunk_document, chunk_text, validate_chunk_params
from brain.core.contracts import PrivacyLevel
from brain.models.chunk import Chunk, make_chunk_id
from brain.models.document import Document


class TestDocumentModel:
    @pytest.mark.offline
    def test_document_deterministic_id_and_hash(self):
        d1 = Document(source="docs/sample.md", content="hello world", provenance="test")
        d2 = Document(source="docs/sample.md", content="hello world", provenance="test")
        assert d1.id == d2.id
        assert len(d1.id) == 64
        assert d1.content_hash == hashlib.sha256(b"hello world").hexdigest()
        assert d1.privacy == "internal"
        assert d1 == d2
        assert hash(d1) == hash(d2)

    @pytest.mark.offline
    def test_document_is_frozen_and_forbids_extra(self):
        doc = Document(source="src.txt", content="abc")
        with pytest.raises(ValidationError):
            doc.content = "mutated"
        with pytest.raises(ValidationError):
            Document(source="src.txt", content="abc", extra_field="bad")

    @pytest.mark.offline
    def test_document_rejects_bad_id_or_tampered_hash(self):
        with pytest.raises(ValueError, match="64-character hex"):
            Document(id="not-a-hex-id", source="src.txt", content="abc")
        with pytest.raises(ValueError, match="content_hash"):
            Document(source="src.txt", content="abc", content_hash="0" * 64)

    @pytest.mark.offline
    def test_document_normalizes_privacy_and_rejects_invalid(self):
        doc = Document(source="src.txt", content="abc", privacy=PrivacyLevel.SENSITIVE)
        assert doc.privacy == "sensitive"
        doc2 = Document(source="src.txt", content="abc", privacy="RESTRICTED")
        assert doc2.privacy == "restricted"
        with pytest.raises(ValueError):
            Document(source="src.txt", content="abc", privacy="secret")


class TestChunkModel:
    @pytest.mark.offline
    def test_chunk_deterministic_id_and_hash(self):
        c1 = Chunk(document_id="doc-1", chunk_index=0, text="chunk text", source="src.txt")
        c2 = Chunk(
            id=make_chunk_id("doc-1", 0),
            document_id="doc-1",
            chunk_index=0,
            text="chunk text",
            source="src.txt",
        )
        assert c1.id == c2.id
        assert len(c1.id) == 64
        assert c1.content_hash == hashlib.sha256(b"chunk text").hexdigest()
        assert c1 == c2

    @pytest.mark.offline
    def test_chunk_is_frozen_and_forbids_extra(self):
        chunk = Chunk(document_id="doc-1", chunk_index=0, text="chunk text")
        with pytest.raises(ValidationError):
            chunk.text = "mutated"
        with pytest.raises(ValidationError):
            Chunk(document_id="doc-1", chunk_index=0, text="chunk text", unknown="x")

    @pytest.mark.offline
    def test_chunk_rejects_mismatched_id_or_hash(self):
        with pytest.raises(ValueError, match="deterministic"):
            Chunk(
                id="a" * 64,
                document_id="doc-1",
                chunk_index=0,
                text="chunk text",
            )
        with pytest.raises(ValueError, match="content_hash"):
            Chunk(
                document_id="doc-1",
                chunk_index=0,
                text="chunk text",
                content_hash="b" * 64,
            )


class TestChunking:
    @pytest.mark.offline
    def test_validate_chunk_params(self):
        validate_chunk_params(10, 0)
        validate_chunk_params(10, 9)
        for bad_size, bad_overlap in [(0, 0), (-5, 0), (10, -1), (10, 10), (10, 12), (True, 0), (10, False)]:
            with pytest.raises(ValueError):
                validate_chunk_params(bad_size, bad_overlap)

    @pytest.mark.offline
    def test_chunk_text_rejects_non_str(self):
        with pytest.raises(TypeError):
            chunk_text(123)  # type: ignore[arg-type]

    @pytest.mark.offline
    def test_chunk_text_empty_and_whitespace(self):
        c1, info1 = chunk_text("", source="empty.txt", privacy="sensitive")
        c2, _ = chunk_text("   \n\t ", source="empty.txt", privacy="sensitive")
        assert len(c1) == 1
        assert c1[0].text == ""
        assert c1[0].chunk_index == 0
        assert c1[0].source == "empty.txt"
        assert c1[0].privacy == "sensitive"
        assert c1[0].content_hash == hashlib.sha256(b"").hexdigest()
        assert info1["num_chunks"] == 1
        assert len(c2) == 1
        assert c2[0].source == "empty.txt"

    @pytest.mark.offline
    def test_chunk_text_overlap_and_determinism(self):
        text = "abcdefghij"
        chunks_a, info = chunk_text(text, chunk_size=6, overlap=2, document_id="doc-42")
        chunks_b, _ = chunk_text(text, chunk_size=6, overlap=2, document_id="doc-42")

        assert [c.text for c in chunks_a] == ["abcdef", "efghij"]
        assert [c.chunk_index for c in chunks_a] == [0, 1]
        assert info == {"num_chunks": 2, "chunk_size": 6, "overlap": 2}
        assert [c.id for c in chunks_a] == [c.id for c in chunks_b]
        assert all(c.document_id == "doc-42" for c in chunks_a)

    @pytest.mark.offline
    def test_chunk_text_deterministic_without_explicit_document_id(self):
        c1, _ = chunk_text("scientific corpus sample", chunk_size=10, overlap=2, source="a.txt")
        c2, _ = chunk_text("scientific corpus sample", chunk_size=10, overlap=2, source="a.txt")
        assert [c.id for c in c1] == [c.id for c in c2]
        assert [c.document_id for c in c1] == [c.document_id for c in c2]
        assert len({c.document_id for c in c1}) == 1

    @pytest.mark.offline
    def test_chunk_document_preserves_id_source_and_privacy(self):
        doc = Document(
            source="missions/neo/eros.json",
            content="0123456789abcdef",
            provenance="JPL SBDB",
            privacy=PrivacyLevel.RESTRICTED,
        )
        chunks, info = chunk_document(doc, chunk_size=8, overlap=3)
        assert info["num_chunks"] == 3
        assert [c.text for c in chunks] == ["01234567", "56789abc", "abcdef"]
        for idx, chunk in enumerate(chunks):
            assert chunk.document_id == doc.id
            assert chunk.chunk_index == idx
            assert chunk.source == doc.source
            assert chunk.privacy == "restricted"
            assert chunk.id == make_chunk_id(doc.id, idx)

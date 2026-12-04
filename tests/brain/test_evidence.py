"""Tests for EvidenceDescriptor (M2.2.1 evidence and provenance model)."""

from __future__ import annotations

import hashlib
import json
from types import MappingProxyType

import pytest

from brain.core.contracts import PrivacyLevel
from brain.models.result import EvidenceDescriptor, ModelRequest


def _make_ed(
    document_id: str = "doc1",
    chunk_id: str = "chunk1",
    source_identity: str = "src1",
    evidence_text: str = "sample evidence text",
    provenance: str = "test provenance",
    privacy: PrivacyLevel | str = PrivacyLevel.INTERNAL,
    metadata=None,
    id_override: str | None = None,
    content_hash_override: str | None = None,
) -> EvidenceDescriptor:
    return EvidenceDescriptor(
        document_id=document_id,
        chunk_id=chunk_id,
        source_identity=source_identity,
        evidence_text=evidence_text,
        provenance=provenance,
        privacy=privacy,
        metadata=metadata,
        id=id_override,
        content_hash=content_hash_override,
    )


class TestEvidenceDescriptorConstruction:
    @pytest.mark.offline
    def test_valid_construction(self):
        ed = _make_ed()
        assert ed.document_id == "doc1"
        assert ed.chunk_id == "chunk1"
        assert ed.source_identity == "src1"
        assert ed.evidence_text == "sample evidence text"
        assert ed.provenance == "test provenance"
        assert ed.privacy == PrivacyLevel.INTERNAL
        assert ed.metadata == {}
        assert isinstance(ed.metadata, MappingProxyType)

    @pytest.mark.offline
    def test_deterministic_canonical_json_id(self):
        ed1 = _make_ed()
        ed2 = _make_ed()
        expected = hashlib.sha256(
            json.dumps(["doc1", "chunk1", "src1"], separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        assert ed1.id == ed2.id == expected

    @pytest.mark.offline
    def test_explicit_matching_id_and_content_hash_accepted(self):
        expected_id = hashlib.sha256(b'["doc1","chunk1","src1"]').hexdigest()
        expected_hash = hashlib.sha256(b"sample evidence text").hexdigest()
        ed = _make_ed(id_override=expected_id, content_hash_override=expected_hash)
        assert ed.id == expected_id
        assert ed.content_hash == expected_hash

    @pytest.mark.offline
    def test_delimiter_collision_prevented(self):
        ed1 = _make_ed(document_id="a:b", chunk_id="c", source_identity="d")
        ed2 = _make_ed(document_id="a", chunk_id="b:c", source_identity="d")
        ed3 = _make_ed(document_id="a", chunk_id="b", source_identity="c:d")
        assert len({ed1.id, ed2.id, ed3.id}) == 3

    @pytest.mark.offline
    def test_unicode_identity(self):
        ed1 = _make_ed(
            document_id="doc-日本語",
            chunk_id="café-1",
            source_identity="src-αβγ",
            evidence_text="résumé Δt",
        )
        ed2 = _make_ed(
            document_id="doc-日本語",
            chunk_id="café-1",
            source_identity="src-αβγ",
            evidence_text="résumé Δt",
        )
        expected_id = hashlib.sha256(
            json.dumps(["doc-日本語", "café-1", "src-αβγ"], separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        assert ed1.id == ed2.id == expected_id
        assert ed1.content_hash == hashlib.sha256("résumé Δt".encode("utf-8")).hexdigest()

    @pytest.mark.offline
    def test_content_hash(self):
        ed = _make_ed()
        assert ed.content_hash == hashlib.sha256("sample evidence text".encode("utf-8")).hexdigest()

    @pytest.mark.offline
    def test_provenance_preserved(self):
        ed = _make_ed(provenance="test lab, 2024-01-01")
        assert ed.provenance == "test lab, 2024-01-01"


class TestEvidenceDescriptorValidation:
    @pytest.mark.offline
    @pytest.mark.parametrize(
        "kwargs",
        [
            {"chunk_id": "chunk1", "source_identity": "src1", "evidence_text": "text"},
            {"document_id": "doc1", "source_identity": "src1", "evidence_text": "text"},
            {"document_id": "doc1", "chunk_id": "chunk1", "evidence_text": "text"},
            {"document_id": "doc1", "chunk_id": "chunk1", "source_identity": "src1"},
        ],
    )
    def test_missing_required_fields_rejected(self, kwargs):
        with pytest.raises(ValueError):
            EvidenceDescriptor(**kwargs)

    @pytest.mark.offline
    @pytest.mark.parametrize("field", ["document_id", "chunk_id", "source_identity", "evidence_text"])
    @pytest.mark.parametrize("bad_value", ["", "   ", "\t\n"])
    def test_blank_identity_and_text_rejected(self, field, bad_value):
        kwargs = {
            "document_id": "doc1",
            "chunk_id": "chunk1",
            "source_identity": "src1",
            "evidence_text": "text",
        }
        kwargs[field] = bad_value
        with pytest.raises(ValueError):
            EvidenceDescriptor(**kwargs)

    @pytest.mark.offline
    def test_mismatched_id_rejected(self):
        with pytest.raises(ValueError):
            _make_ed(id_override="0" * 64)

    @pytest.mark.offline
    def test_mismatched_content_hash_rejected(self):
        with pytest.raises(ValueError):
            _make_ed(content_hash_override="wronghash")

    @pytest.mark.offline
    def test_invalid_privacy_rejected(self):
        with pytest.raises(ValueError):
            _make_ed(privacy="invalid")

    @pytest.mark.offline
    def test_none_privacy_rejected(self):
        with pytest.raises(ValueError):
            _make_ed(privacy=None)


class TestEvidenceDescriptorPrivacyAndMetadata:
    @pytest.mark.offline
    def test_privacy_preserved_no_downgrade(self):
        ed = _make_ed(privacy=PrivacyLevel.RESTRICTED)
        assert ed.privacy == PrivacyLevel.RESTRICTED
        dumped = ed.model_dump(mode="json")
        assert dumped["privacy"] == "restricted"
        restored = EvidenceDescriptor.model_validate_json(ed.model_dump_json())
        assert restored.privacy == PrivacyLevel.RESTRICTED

    @pytest.mark.offline
    def test_privacy_from_valid_string(self):
        ed = _make_ed(privacy="sensitive")
        assert ed.privacy == PrivacyLevel.SENSITIVE

    @pytest.mark.offline
    def test_metadata_none_and_empty_dict_default_to_empty_immutable(self):
        ed_default = EvidenceDescriptor(
            document_id="doc1",
            chunk_id="chunk1",
            source_identity="src1",
            evidence_text="text",
        )
        ed_none = _make_ed(metadata=None)
        ed_empty = _make_ed(metadata={})
        for ed in (ed_default, ed_none, ed_empty):
            assert ed.metadata == {}
            assert isinstance(ed.metadata, MappingProxyType)
            with pytest.raises(TypeError):
                ed.metadata["k"] = "v"

    @pytest.mark.offline
    def test_metadata_runtime_immutability(self):
        ed = _make_ed(metadata={"key": "value"})
        assert isinstance(ed.metadata, MappingProxyType)
        with pytest.raises(TypeError):
            ed.metadata["key"] = "changed"
        with pytest.raises(TypeError):
            ed.metadata["new_key"] = "added"

    @pytest.mark.offline
    def test_metadata_defensive_copy(self):
        caller_dict = {"key": "value"}
        ed = _make_ed(metadata=caller_dict)
        caller_dict["key"] = "mutated"
        caller_dict["extra"] = "added"
        assert ed.metadata == {"key": "value"}

    @pytest.mark.offline
    @pytest.mark.parametrize("bad_metadata", ["not a dict", ["a", "b"], 42])
    def test_metadata_non_mapping_rejected(self, bad_metadata):
        with pytest.raises(ValueError):
            _make_ed(metadata=bad_metadata)

    @pytest.mark.offline
    @pytest.mark.parametrize(
        "bad_metadata",
        [
            {1: "value"},
            {None: "value"},
            {"key": 123},
            {"key": True},
            {"key": None},
            {"key": ["nested"]},
        ],
    )
    def test_metadata_non_string_key_or_value_rejected(self, bad_metadata):
        with pytest.raises(ValueError):
            _make_ed(metadata=bad_metadata)


class TestEvidenceDescriptorBehaviorAndSerialization:
    @pytest.mark.offline
    def test_model_immutability(self):
        ed = _make_ed()
        with pytest.raises((ValueError, TypeError)):
            ed.evidence_text = "changed"

    @pytest.mark.offline
    def test_equality_and_hash_based_on_id(self):
        ed1 = _make_ed(evidence_text="text one")
        ed2 = _make_ed(evidence_text="text two")
        ed3 = _make_ed(document_id="doc2")
        assert ed1 == ed2
        assert hash(ed1) == hash(ed2) == hash(ed1.id)
        assert ed1 != ed3

    @pytest.mark.offline
    def test_repr_safe(self):
        ed = _make_ed()
        r = repr(ed)
        assert ed.id[:8] in r
        assert ed.privacy.value in r

    @pytest.mark.offline
    def test_json_round_trip(self):
        ed = _make_ed(
            privacy=PrivacyLevel.RESTRICTED,
            metadata={"source": "lab", "lang": "en"},
        )
        dumped_py = ed.model_dump()
        dumped_json_mode = ed.model_dump(mode="json")
        assert dumped_py["metadata"] == {"source": "lab", "lang": "en"}
        assert type(dumped_py["metadata"]) is dict
        assert dumped_json_mode["metadata"] == {"source": "lab", "lang": "en"}
        assert dumped_json_mode["privacy"] == "restricted"
        assert dumped_json_mode["id"] == ed.id
        assert dumped_json_mode["content_hash"] == ed.content_hash

        json_str = ed.model_dump_json()
        ed2 = EvidenceDescriptor.model_validate_json(json_str)
        assert ed2 == ed
        assert ed2.metadata == {"source": "lab", "lang": "en"}
        assert isinstance(ed2.metadata, MappingProxyType)
        assert ed2.privacy == PrivacyLevel.RESTRICTED
        assert ed2.content_hash == ed.content_hash

    @pytest.mark.offline
    def test_model_request_compatibility(self):
        ed = _make_ed(metadata={"k": "v"})
        req = ModelRequest(
            prompt="test prompt",
            capability="general_qa",
            project_id="07-neo",
            evidence=(ed,),
        )
        assert len(req.evidence) == 1
        assert req.evidence[0].id == ed.id
        canonical = req.canonical_json()
        assert ed.id in canonical

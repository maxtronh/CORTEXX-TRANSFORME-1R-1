"""Transport-neutral model request/response types.

M2.2: EvidenceDescriptor now carries full provenance and privacy metadata
with deterministic IDs and content hashing.
M2.2.1: ID generation uses canonical JSON array serialization to prevent
delimiter collision. Metadata uses a genuinely immutable, validated mapping.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from enum import Enum
from types import MappingProxyType
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_serializer,
    field_validator,
    model_validator,
)

from ..core.contracts import PrivacyLevel


class FinishReason(str, Enum):
    STOP = "stop"
    LENGTH = "length"
    TOOL_USE = "tool_use"
    ERROR = "error"


class Message(BaseModel):
    """A single chat-style message (kept for future chat adapters)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    role: str = "user"
    content: str


class Usage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    input_tokens: int = 0
    output_tokens: int = 0


def _compute_evidence_id(document_id: str, chunk_id: str, source_identity: str) -> str:
    """Return deterministic SHA-256 hex ID from canonical JSON identity array."""
    payload = json.dumps([document_id, chunk_id, source_identity], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _compute_content_hash(evidence_text: str) -> str:
    """Return SHA-256 hex digest of evidence_text."""
    return hashlib.sha256(evidence_text.encode("utf-8")).hexdigest()


class EvidenceDescriptor(BaseModel):
    """Immutable evidence descriptor with provenance and privacy.

    EvidenceDescriptor represents a unit of retrieved evidence. It carries:

    - identity fields (document_id, chunk_id, source_identity) from which the
      evidence id is deterministically derived via canonical JSON serialization;
    - evidence_text and its SHA-256 content_hash (rejecting mismatched hashes);
    - provenance information (who/when/how obtained, without claiming
      authenticity verification);
    - a PrivacyLevel classification preserved on serialization and never
      silently downgraded;
    - metadata, defensively copied into an immutable MappingProxyType to
      prevent mutable state leakage.

    The model is frozen (ConfigDict frozen=True, extra="forbid") so that
    instances are immutable. Equality and hashing are based on the evidence
    id, consistent with Document and Chunk in M2.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    document_id: str = Field(..., min_length=1, description="ID of the parent document.")
    chunk_id: str = Field(..., min_length=1, description="ID of the source chunk.")
    source_identity: str = Field(..., min_length=1, description="Source identity of the evidence.")
    id: str = Field(
        default="",
        description="Deterministic evidence ID (SHA-256 of canonical identity array).",
    )
    provenance: str = Field(
        default="",
        description="Provenance information (who/when/how obtained).",
    )
    evidence_text: str = Field(
        ...,
        min_length=1,
        description="Evidence text content (untrusted data).",
    )
    content_hash: str = Field(
        default="",
        description="SHA-256 hash of evidence_text.",
    )
    privacy: PrivacyLevel = Field(
        default=PrivacyLevel.INTERNAL,
        description="Privacy classification.",
    )
    metadata: Mapping[str, str] = Field(
        default_factory=lambda: MappingProxyType({}),
        description="Additional metadata (immutable mapping).",
    )

    @field_validator("document_id", "chunk_id", "source_identity", "evidence_text")
    @classmethod
    def _validate_non_blank(cls, v: str, info: ValidationInfo) -> str:
        if not v or not v.strip():
            raise ValueError(f"{info.field_name} must not be blank")
        return v

    @field_validator("privacy", mode="before")
    @classmethod
    def _validate_privacy(cls, v: Any) -> PrivacyLevel:
        if isinstance(v, PrivacyLevel):
            return v
        if isinstance(v, str):
            return PrivacyLevel(v)
        raise ValueError(f"privacy must be a PrivacyLevel or valid string, got {type(v).__name__}")

    @field_validator("metadata", mode="before")
    @classmethod
    def _validate_metadata_mapping(cls, v: Any) -> dict[str, str]:
        if v is None:
            return {}
        if not isinstance(v, Mapping):
            raise ValueError("metadata must be a mapping")
        copied: dict[str, str] = {}
        for k, val in v.items():
            if not isinstance(k, str):
                raise ValueError(f"metadata key must be str, got {type(k).__name__}: {k!r}")
            if not isinstance(val, str):
                raise ValueError(f"metadata value must be str, got {type(val).__name__}: {val!r}")
            copied[k] = val
        return copied

    @field_validator("metadata", mode="after")
    @classmethod
    def _freeze_metadata(cls, v: Mapping[str, str]) -> MappingProxyType[str, str]:
        return MappingProxyType(dict(v))

    @field_serializer("metadata")
    def _serialize_metadata(self, v: Mapping[str, str]) -> dict[str, str]:
        return dict(v)

    @model_validator(mode="before")
    @classmethod
    def _populate_and_verify_hashes(cls, data: Any) -> Any:
        if not isinstance(data, Mapping):
            return data
        payload = dict(data)

        document_id = payload.get("document_id")
        chunk_id = payload.get("chunk_id")
        source_identity = payload.get("source_identity")
        if (
            isinstance(document_id, str)
            and document_id.strip()
            and isinstance(chunk_id, str)
            and chunk_id.strip()
            and isinstance(source_identity, str)
            and source_identity.strip()
        ):
            expected_id = _compute_evidence_id(document_id, chunk_id, source_identity)
            raw_id = payload.get("id")
            if raw_id is None or raw_id == "":
                payload["id"] = expected_id
            elif not isinstance(raw_id, str) or raw_id != expected_id:
                raise ValueError("evidence id must match deterministic value")

        evidence_text = payload.get("evidence_text")
        if isinstance(evidence_text, str) and evidence_text.strip():
            expected_hash = _compute_content_hash(evidence_text)
            raw_hash = payload.get("content_hash")
            if raw_hash is None or raw_hash == "":
                payload["content_hash"] = expected_hash
            elif not isinstance(raw_hash, str) or raw_hash != expected_hash:
                raise ValueError("content_hash must match SHA-256 of evidence_text")

        return payload

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, EvidenceDescriptor):
            return NotImplemented
        return self.id == other.id

    def __repr__(self) -> str:
        return f"EvidenceDescriptor(id={self.id[:8]}..., privacy={self.privacy.value})"


class DraftClaim(BaseModel):
    """A claim as produced by an adapter, before scientific validation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    citation: str | None = None
    quantity: Any | None = None
    contradicts: tuple[str, ...] = ()
    kind: str


class ModelRequest(BaseModel):
    """Everything an adapter needs; contains no secrets."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prompt: str = Field(..., min_length=1)
    evidence: tuple[EvidenceDescriptor, ...] = ()
    seed: str = "cortexx-echo-v1"
    privacy: str = "internal"
    capability: str
    project_id: str

    def canonical_json(self) -> str:
        """Return canonical JSON for hashing."""
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


class ModelResponse(BaseModel):
    """Structured draft returned by an adapter."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    claims: tuple[DraftClaim, ...] = ()
    finish_reason: FinishReason = FinishReason.STOP
    usage: Usage = Field(default_factory=Usage)
    adapter_name: str

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

"""Chunk model for M2 retrieval foundation.

Stable chunk contract with document association, content hash,
and provenance tracking. Chunks are deterministic subdivisions
of document content with reproducible IDs and ordering.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..core.contracts import PrivacyLevel
from .document import _HEX64_RE, _normalize_privacy, _sha256_hex


def make_chunk_id(document_id: str, chunk_index: int) -> str:
    """Return deterministic 64-char SHA-256 hex ID for ``(document_id, chunk_index)``."""
    return _sha256_hex(f"{document_id}:{chunk_index}")


class Chunk(BaseModel):
    """Immutable chunk contract for M2 retrieval foundation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(
        default="",
        description="Stable chunk ID (deterministic SHA-256 hash of document_id:chunk_index).",
    )
    document_id: str = Field(
        ...,
        min_length=1,
        description="ID of the parent document.",
    )
    chunk_index: int = Field(
        ...,
        ge=0,
        description="Zero-based index of this chunk in the document.",
    )
    text: str = Field(
        ...,
        description="Chunk text content (treated as untrusted data).",
    )
    content_hash: str = Field(
        default="",
        description="SHA-256 hash of chunk text, reproducibly calculated.",
    )
    source: str = Field(
        default="",
        description="Source identity (inherited from parent document).",
    )
    privacy: str = Field(
        default=PrivacyLevel.INTERNAL.value,
        description="Privacy classification (public, internal, sensitive, restricted).",
    )

    @field_validator("document_id")
    @classmethod
    def _validate_document_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Chunk document_id must not be blank")
        return stripped

    @field_validator("privacy", mode="before")
    @classmethod
    def _validate_privacy(cls, value: Any) -> str:
        return _normalize_privacy(value)

    @model_validator(mode="before")
    @classmethod
    def _populate_and_verify_hashes(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)

        text = payload.get("text")
        if isinstance(text, str):
            computed_content_hash = _sha256_hex(text)
            raw_content_hash = payload.get("content_hash")
            if raw_content_hash in (None, ""):
                payload["content_hash"] = computed_content_hash
            elif (
                not isinstance(raw_content_hash, str)
                or raw_content_hash.lower() != computed_content_hash
            ):
                raise ValueError(
                    "Chunk content_hash does not match SHA-256 digest of text"
                )
            else:
                payload["content_hash"] = raw_content_hash.lower()

        document_id = payload.get("document_id")
        chunk_index = payload.get("chunk_index")
        if (
            isinstance(document_id, str)
            and document_id.strip()
            and isinstance(chunk_index, int)
            and not isinstance(chunk_index, bool)
            and chunk_index >= 0
        ):
            expected_id = make_chunk_id(document_id.strip(), chunk_index)
            raw_id = payload.get("id")
            if raw_id in (None, ""):
                payload["id"] = expected_id
            elif not isinstance(raw_id, str) or not _HEX64_RE.fullmatch(raw_id.lower()):
                raise ValueError(
                    f"Chunk ID must be a 64-character hex string, got: {raw_id!r}"
                )
            elif raw_id.lower() != expected_id:
                raise ValueError(
                    "Chunk ID must be deterministic from document_id + chunk_index. "
                    f"Expected: {expected_id}, Got: {raw_id}"
                )
            else:
                payload["id"] = raw_id.lower()

        return payload

    def __hash__(self) -> int:
        return hash((self.id, self.document_id))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Chunk):
            return NotImplemented
        return self.id == other.id and self.document_id == other.document_id

    def __repr__(self) -> str:
        return f"Chunk(id={self.id[:8]}..., doc={self.document_id[:8]}..., idx={self.chunk_index})"

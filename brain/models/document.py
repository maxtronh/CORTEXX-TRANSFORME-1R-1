"""Document model for M2 retrieval foundation.

Stable document contract with provenance, privacy classification,
and verifiable SHA-256 content hash and deterministic ID.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..core.contracts import PrivacyLevel

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_VALID_PRIVACY = frozenset(level.value for level in PrivacyLevel)


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize_privacy(value: Any) -> str:
    if isinstance(value, PrivacyLevel):
        return value.value
    if not isinstance(value, str):
        raise TypeError(f"Privacy must be a string or PrivacyLevel, got: {type(value).__name__}")
    normalized = value.strip().lower()
    if normalized not in _VALID_PRIVACY:
        raise ValueError(f"Privacy must be one of {sorted(_VALID_PRIVACY)}, got: {value!r}")
    return normalized


class Document(BaseModel):
    """Immutable document contract for M2 retrieval foundation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(
        default="",
        description="Stable 64-character SHA-256 hex document ID.",
    )
    source: str = Field(
        ...,
        min_length=1,
        description="Source identity (file path, URI, or descriptor).",
    )
    metadata: dict[str, str] = Field(
        default_factory=dict,
        description="Additional metadata (version, date, author, etc.).",
    )
    content: str = Field(
        ...,
        description="Full text content (treated as untrusted data).",
    )
    content_hash: str = Field(
        default="",
        description="SHA-256 hash of content, reproducibly calculated.",
    )
    provenance: str = Field(
        default="",
        description="Provenance information (who/when/added-by).",
    )
    privacy: str = Field(
        default=PrivacyLevel.INTERNAL.value,
        description="Privacy classification (public, internal, sensitive, restricted).",
    )

    @field_validator("source")
    @classmethod
    def _validate_source(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Document source must not be blank")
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
        content = payload.get("content")
        if not isinstance(content, str):
            return payload

        computed_content_hash = _sha256_hex(content)
        raw_content_hash = payload.get("content_hash")
        if raw_content_hash in (None, ""):
            payload["content_hash"] = computed_content_hash
        elif not isinstance(raw_content_hash, str) or raw_content_hash.lower() != computed_content_hash:
            raise ValueError(
                "Document content_hash does not match SHA-256 digest of content"
            )
        else:
            payload["content_hash"] = raw_content_hash.lower()

        raw_id = payload.get("id")
        source = payload.get("source")
        if raw_id in (None, "") and isinstance(source, str) and source.strip():
            payload["id"] = _sha256_hex(f"{source.strip()}\0{payload['content_hash']}")
        elif isinstance(raw_id, str) and raw_id != "":
            lowered = raw_id.lower()
            if not _HEX64_RE.fullmatch(lowered):
                raise ValueError(f"Document ID must be a 64-character hex string, got: {raw_id!r}")
            payload["id"] = lowered

        return payload

    def __hash__(self) -> int:
        return hash((self.id, self.content_hash))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Document):
            return NotImplemented
        return self.id == other.id and self.content_hash == other.content_hash

    def __repr__(self) -> str:
        return f"Document(id={self.id[:8]}..., source={self.source}, privacy={self.privacy})"

"""Transport-neutral model request/response types."""

from __future__ import annotations

import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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


class EvidenceDescriptor(BaseModel):
    """A minimal, hash-stable description of retrieved evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    text_preview: str
    source_id: str
    content_hash: str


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

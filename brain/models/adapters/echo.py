"""Deterministic offline Echo adapter.

Produces a structured draft that references only the supplied evidence ids. It
never invents citations, quantities or facts, and performs no network I/O.
"""

from __future__ import annotations

import hashlib
from typing import Any

from ..result import ModelRequest, ModelResponse, DraftClaim, FinishReason, Usage

DEFAULT_SEED = "cortexx-echo-v1"


class EchoAdapter:
    """Seeded, reproducible adapter used as the M1 offline provider."""

    is_hosted: bool = False
    key_env_var: str | None = None

    def __init__(self, seed: str = DEFAULT_SEED, name: str = "echo") -> None:
        self._seed = seed
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def capabilities(self) -> list[str]:
        return ["general_qa", "document_qa", "wildfire_detect"]

    def health(self) -> bool:
        return True

    def _digest(self, request: ModelRequest) -> str:
        canonical = request.canonical_json()
        return hashlib.sha256(f"{self._seed}:{canonical}".encode()).hexdigest()

    def complete(self, request: ModelRequest) -> ModelResponse:
        digest = self._digest(request)
        evidence_ids = [e.id for e in request.evidence] if request.evidence else []
        citation = evidence_ids[0] if evidence_ids else None
        claim_text = f"Echo response (seed={self._seed}, digest={digest[:12]})"
        claims = (DraftClaim(text=claim_text, citation=citation, kind="MODEL_INTERPRETATION"),) if evidence_ids else ()
        return ModelResponse(
            text=claim_text,
            claims=claims,
            finish_reason=FinishReason.STOP,
            usage=Usage(input_tokens=len(request.prompt.split()), output_tokens=len(claim_text.split())),
            adapter_name=self._name,
        )

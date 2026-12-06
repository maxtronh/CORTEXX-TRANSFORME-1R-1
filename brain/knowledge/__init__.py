"""Documents, deterministic embeddings, indexing, retrieval and provenance."""

from __future__ import annotations

from .index import (
    EvidenceIndex,
    IndexEntry,
    InMemoryEvidenceIndex,
    SearchHit,
    tokenize_text,
    vectorize_text,
)
from .retriever import (
    GroundedRetriever,
    RetrievalDiagnostics,
    RetrievalResult,
    allowed_privacy_for,
)

__all__ = [
    "EvidenceIndex",
    "GroundedRetriever",
    "InMemoryEvidenceIndex",
    "IndexEntry",
    "RetrievalDiagnostics",
    "RetrievalResult",
    "SearchHit",
    "allowed_privacy_for",
    "tokenize_text",
    "vectorize_text",
]

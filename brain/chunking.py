"""Deterministic chunking for M2 retrieval foundation.

Provides configurable chunking with stable IDs, validation, and
reproducible output. No network, no filesystem writes, no external
tokenizers.

Chunk size and overlap represent character counts.
"""

from __future__ import annotations

import hashlib

from .core.contracts import PrivacyLevel
from .models.chunk import Chunk, make_chunk_id
from .models.document import Document


def validate_chunk_params(chunk_size: int, overlap: int) -> None:
    """Validate chunking parameters before chunking.

    Raises:
        ValueError: If parameters are invalid.
    """
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError(f"chunk_size must be > 0, got: {chunk_size}")
    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise ValueError(f"overlap must be >= 0, got: {overlap}")
    if overlap >= chunk_size:
        raise ValueError(
            f"overlap must be < chunk_size, got overlap={overlap} >= chunk_size={chunk_size}"
        )


def _make_chunk_id(document_id: str, chunk_index: int) -> str:
    """Generate deterministic chunk ID from document_id and chunk_index."""
    return make_chunk_id(document_id, chunk_index)


def _deterministic_document_id(text: str, source: str) -> str:
    return hashlib.sha256(f"{source}\0{text}".encode()).hexdigest()


def chunk_text(
    text: str,
    chunk_size: int = 512,
    overlap: int = 64,
    document_id: str | None = None,
    *,
    source: str = "",
    privacy: str | PrivacyLevel = PrivacyLevel.INTERNAL.value,
) -> tuple[list[Chunk], dict[str, object]]:
    """Deterministic chunking of text into overlapping chunks.

    Args:
        text: Document text to chunk.
        chunk_size: Number of characters per chunk (default: 512).
        overlap: Number of overlap characters between consecutive chunks (default: 64).
        document_id: ID of the parent document (defaults to deterministic SHA-256 digest).
        source: Source identity to propagate onto emitted chunks.
        privacy: Privacy classification to propagate onto emitted chunks.

    Returns:
        Tuple of (list of Chunks, debug info dict).

    Raises:
        TypeError: If ``text`` is not a ``str``.
        ValueError: If ``chunk_size <= 0``, ``overlap < 0``, ``overlap >= chunk_size``,
            or an explicit ``document_id`` is blank.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got: {type(text).__name__}")
    validate_chunk_params(chunk_size, overlap)

    if document_id is None:
        doc_id = _deterministic_document_id(text, source)
    else:
        doc_id = document_id.strip()
        if not doc_id:
            raise ValueError("document_id must not be blank")

    privacy_val = privacy.value if isinstance(privacy, PrivacyLevel) else str(privacy).strip().lower()

    if not text or not text.strip():
        chunk = Chunk(
            id=_make_chunk_id(doc_id, 0),
            document_id=doc_id,
            chunk_index=0,
            text="",
            content_hash=hashlib.sha256(b"").hexdigest(),
            source=source,
            privacy=privacy_val,
        )
        return [chunk], {
            "num_chunks": 1,
            "chunk_size": chunk_size,
            "overlap": overlap,
            "note": "Empty document returned single empty chunk",
        }

    chunks: list[Chunk] = []
    start = 0
    chunk_index = 0
    step = chunk_size - overlap

    while start < len(text):
        end = min(start + chunk_size, len(text))
        piece = text[start:end]
        chunk_id = _make_chunk_id(doc_id, chunk_index)
        content_hash = hashlib.sha256(piece.encode("utf-8")).hexdigest()

        chunks.append(
            Chunk(
                id=chunk_id,
                document_id=doc_id,
                chunk_index=chunk_index,
                text=piece,
                content_hash=content_hash,
                source=source,
                privacy=privacy_val,
            )
        )

        if end >= len(text):
            break
        start += step
        chunk_index += 1

    return chunks, {
        "num_chunks": len(chunks),
        "chunk_size": chunk_size,
        "overlap": overlap,
    }


def chunk_document(
    document: Document,
    chunk_size: int = 512,
    overlap: int = 64,
) -> tuple[list[Chunk], dict[str, object]]:
    """Chunk a Document instance while preserving ID, source, and privacy metadata."""
    return chunk_text(
        text=document.content,
        chunk_size=chunk_size,
        overlap=overlap,
        document_id=document.id,
        source=document.source,
        privacy=document.privacy,
    )

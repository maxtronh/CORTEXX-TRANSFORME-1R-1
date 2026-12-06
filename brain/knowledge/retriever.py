"""Grounded retriever with privacy, provenance, project isolation, and deduplication (M2.3.2)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..chunking import chunk_document, validate_chunk_params
from ..core.contracts import PrivacyLevel, QueryContext
from ..core.errors import ValidationError
from ..models.document import Document
from ..models.result import EvidenceDescriptor
from .index import EvidenceIndex, InMemoryEvidenceIndex, SearchHit

_PRIVACY_ORDER: dict[PrivacyLevel, int] = {
    PrivacyLevel.PUBLIC: 0,
    PrivacyLevel.INTERNAL: 1,
    PrivacyLevel.SENSITIVE: 2,
    PrivacyLevel.RESTRICTED: 3,
}


def allowed_privacy_for(max_privacy: PrivacyLevel) -> frozenset[PrivacyLevel]:
    """Return all ``PrivacyLevel`` values permitted at or below ``max_privacy``.

    Uses explicit ordering ``PUBLIC < INTERNAL < SENSITIVE < RESTRICTED``.
    Fails closed (raises ``ValidationError``) on any non-``PrivacyLevel`` input.
    """
    if not isinstance(max_privacy, PrivacyLevel):
        raise ValidationError(
            f"max_privacy must be a PrivacyLevel, got {type(max_privacy).__name__}"
        )
    max_rank = _PRIVACY_ORDER[max_privacy]
    return frozenset(
        level for level, rank in _PRIVACY_ORDER.items() if rank <= max_rank
    )


class RetrievalDiagnostics(BaseModel):
    """Exact accounting counters for one ``GroundedRetriever.retrieve`` call.

    Counter invariant for any non-empty query against a non-empty index:
    ``matched_by_query == filtered_by_privacy + filtered_by_provenance
    + filtered_by_project + below_threshold + duplicates_suppressed
    + truncated_by_limit + returned``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_indexed: int = Field(default=0, ge=0)
    matched_by_query: int = Field(default=0, ge=0)
    filtered_by_privacy: int = Field(default=0, ge=0)
    filtered_by_provenance: int = Field(default=0, ge=0)
    filtered_by_project: int = Field(default=0, ge=0)
    below_threshold: int = Field(default=0, ge=0)
    duplicates_suppressed: int = Field(default=0, ge=0)
    truncated_by_limit: int = Field(default=0, ge=0)
    returned: int = Field(default=0, ge=0)


class RetrievalResult(BaseModel):
    """Immutable grounded retrieval output with aligned scores and diagnostics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence: tuple[EvidenceDescriptor, ...] = ()
    scores: tuple[float, ...] = ()
    diagnostics: RetrievalDiagnostics


class GroundedRetriever:
    """Offline grounded retriever enforcing privacy, provenance, project isolation, and deduplication.

    Project isolation policy:
    - Documents whose metadata carries ``project_id`` are visible ONLY when
      ``metadata["project_id"] == context.project_id``. A blank ``project_id``
      metadata value is denied (never treated as global).
    - Documents without a ``project_id`` metadata key are treated as global
      shared corpus documents when ``allow_global_documents=True`` (default),
      or denied when ``allow_global_documents=False``.

    Duplicate suppression policy:
    - Eligible hits above ``min_score`` are sorted deterministically by
      ``(-score, chunk.id, chunk.document_id, chunk.chunk_index)`` and
      deduplicated by ``chunk.content_hash`` BEFORE applying ``min(top_k,
      context.max_evidence)``.
    - The highest-ranked hit is kept as primary; any suppressed alternative
      chunk IDs and sources/provenances for the same ``content_hash`` are
      preserved in ``EvidenceDescriptor.metadata`` under
      ``duplicate_chunk_ids`` and ``duplicate_sources`` so alternative
      provenance is never silently lost.
    """

    def __init__(
        self,
        index: EvidenceIndex | None = None,
        *,
        chunk_size: int = 512,
        overlap: int = 64,
        default_min_score: float = 0.1,
        allow_global_documents: bool = True,
    ) -> None:
        if index is None:
            self._index: EvidenceIndex = InMemoryEvidenceIndex()
        elif isinstance(index, EvidenceIndex):
            self._index = index
        else:
            raise ValidationError(
                f"index must implement EvidenceIndex, got {type(index).__name__}"
            )
        try:
            validate_chunk_params(chunk_size, overlap)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if (
            isinstance(default_min_score, bool)
            or not isinstance(default_min_score, (int, float))
            or not math.isfinite(default_min_score)
            or default_min_score < 0.0
            or default_min_score > 1.0
        ):
            raise ValidationError(
                f"default_min_score must be finite in [0.0, 1.0], got {default_min_score!r}"
            )
        if not isinstance(allow_global_documents, bool):
            raise ValidationError(
                f"allow_global_documents must be bool, got {type(allow_global_documents).__name__}"
            )

        self.chunk_size = chunk_size
        self.overlap = overlap
        self.default_min_score = float(default_min_score)
        self.allow_global_documents = allow_global_documents

    @property
    def index(self) -> EvidenceIndex:
        """Return the underlying ``EvidenceIndex``."""
        return self._index

    def add_document(self, document: Document) -> int:
        """Chunk and index ``document`` while preserving privacy, source, and provenance."""
        if not isinstance(document, Document):
            raise ValidationError(
                f"document must be a Document, got {type(document).__name__}"
            )
        try:
            PrivacyLevel(document.privacy)
        except ValueError as exc:
            raise ValidationError(
                f"Document {document.id} has invalid privacy: {document.privacy!r}"
            ) from exc

        chunks, _ = chunk_document(
            document,
            chunk_size=self.chunk_size,
            overlap=self.overlap,
        )
        return self._index.add_chunks(
            chunks,
            provenance=document.provenance,
            document_metadata=document.metadata,
        )

    def retrieve(
        self,
        query: str,
        context: QueryContext,
        *,
        top_k: int = 5,
        min_score: float | None = None,
    ) -> RetrievalResult:
        """Retrieve grounded, deduplicated ``EvidenceDescriptor`` items for ``query``."""
        if not isinstance(query, str) or not query.strip():
            raise ValidationError("query must be a non-blank str")
        if not isinstance(context, QueryContext):
            raise ValidationError(
                f"context must be a QueryContext, got {type(context).__name__}"
            )
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValidationError(f"top_k must be a positive int, got {top_k!r}")

        threshold = self.default_min_score if min_score is None else min_score
        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not math.isfinite(threshold)
            or threshold < 0.0
            or threshold > 1.0
        ):
            raise ValidationError(
                f"min_score must be finite in [0.0, 1.0], got {threshold!r}"
            )
        threshold_val = float(threshold)

        allowed_privacy = allowed_privacy_for(context.privacy)
        total_indexed = self._index.count()
        if total_indexed == 0:
            return RetrievalResult(
                evidence=(),
                scores=(),
                diagnostics=RetrievalDiagnostics(total_indexed=0),
            )

        raw_hits = self._index.search(
            query,
            top_k=total_indexed,
            min_score=0.0,
            allowed_privacy=None,
            require_provenance=False,
            project_id=None,
        )
        # Re-sort deterministically regardless of custom EvidenceIndex implementation.
        sorted_hits = sorted(
            raw_hits,
            key=lambda hit: (
                -hit.score,
                hit.chunk.id,
                hit.chunk.document_id,
                hit.chunk.chunk_index,
            ),
        )

        filtered_by_privacy = 0
        filtered_by_provenance = 0
        filtered_by_project = 0
        below_threshold = 0
        eligible: list[tuple[SearchHit, PrivacyLevel]] = []

        for hit in sorted_hits:
            chunk_privacy = _resolve_privacy_default_deny(hit.chunk.privacy)
            if chunk_privacy is None or chunk_privacy not in allowed_privacy:
                filtered_by_privacy += 1
                continue

            if context.provenance_required and (
                not hit.provenance.strip() or not hit.chunk.source.strip()
            ):
                filtered_by_provenance += 1
                continue

            if not self._is_project_allowed(hit.document_metadata, context.project_id):
                filtered_by_project += 1
                continue

            if hit.score < threshold_val:
                below_threshold += 1
                continue

            eligible.append((hit, chunk_privacy))

        # Deduplicate by content_hash before applying effective limit.
        dedup_groups: dict[str, list[tuple[SearchHit, PrivacyLevel]]] = {}
        dedup_order: list[str] = []
        duplicates_suppressed = 0
        for item in eligible:
            chash = item[0].chunk.content_hash
            if chash not in dedup_groups:
                dedup_groups[chash] = [item]
                dedup_order.append(chash)
            else:
                dedup_groups[chash].append(item)
                duplicates_suppressed += 1

        effective_limit = min(top_k, context.max_evidence)
        selected_hashes = dedup_order[:effective_limit]
        truncated_by_limit = max(0, len(dedup_order) - len(selected_hashes))

        descriptors: list[EvidenceDescriptor] = []
        scores: list[float] = []
        for chash in selected_hashes:
            group = dedup_groups[chash]
            primary_hit, primary_privacy = group[0]
            suppressed = group[1:]

            meta: dict[str, str] = dict(primary_hit.document_metadata)
            meta["chunk_index"] = str(primary_hit.chunk.chunk_index)
            if suppressed:
                alt_ids = [item[0].chunk.id for item in suppressed]
                alt_sources = [
                    item[0].chunk.source.strip() or item[0].chunk.document_id
                    for item in suppressed
                ]
                alt_provs = [item[0].provenance for item in suppressed if item[0].provenance]
                meta["duplicate_chunk_ids"] = ",".join(alt_ids)
                meta["duplicate_sources"] = ",".join(alt_sources)
                if alt_provs:
                    meta["duplicate_provenances"] = "|".join(alt_provs)

            source_identity = primary_hit.chunk.source.strip() or primary_hit.chunk.document_id
            descriptor = EvidenceDescriptor(
                document_id=primary_hit.chunk.document_id,
                chunk_id=primary_hit.chunk.id,
                source_identity=source_identity,
                provenance=primary_hit.provenance,
                evidence_text=primary_hit.chunk.text,
                content_hash=primary_hit.chunk.content_hash,
                privacy=primary_privacy,
                metadata=meta,
            )
            descriptors.append(descriptor)
            scores.append(primary_hit.score)

        diagnostics = RetrievalDiagnostics(
            total_indexed=total_indexed,
            matched_by_query=len(sorted_hits),
            filtered_by_privacy=filtered_by_privacy,
            filtered_by_provenance=filtered_by_provenance,
            filtered_by_project=filtered_by_project,
            below_threshold=below_threshold,
            duplicates_suppressed=duplicates_suppressed,
            truncated_by_limit=truncated_by_limit,
            returned=len(descriptors),
        )
        return RetrievalResult(
            evidence=tuple(descriptors),
            scores=tuple(scores),
            diagnostics=diagnostics,
        )

    def _is_project_allowed(
        self, document_metadata: Mapping[str, str], query_project_id: str
    ) -> bool:
        if "project_id" not in document_metadata:
            return self.allow_global_documents
        doc_project_id = document_metadata["project_id"].strip()
        if not doc_project_id:
            return False
        return doc_project_id == query_project_id


def _resolve_privacy_default_deny(value: Any) -> PrivacyLevel | None:
    if isinstance(value, PrivacyLevel):
        return value
    if not isinstance(value, str):
        return None
    try:
        return PrivacyLevel(value)
    except ValueError:
        return None

"""Offline deterministic evidence index for M2.3.1.

Provides immutable index representations, deterministic unigram/bigram
tokenization, sparse L2-normalized cosine similarity without Python's salted
``hash()``, stable tie-breaking, idempotent chunk insertion, and fail-closed
conflict/input validation. No network calls or external vector databases.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from ..core.contracts import PrivacyLevel
from ..core.errors import ValidationError
from ..models.chunk import Chunk

_TOKEN_RE = re.compile(r"[^\W_]+")


def tokenize_text(text: str) -> list[str]:
    """Return deterministic lowercase unigram and bigram feature keys for ``text``."""
    if not isinstance(text, str):
        raise ValidationError(f"text must be a str, got {type(text).__name__}")
    unigrams = _TOKEN_RE.findall(text.lower())
    if not unigrams:
        return []
    features = [f"u:{tok}" for tok in unigrams]
    for i in range(len(unigrams) - 1):
        features.append(f"b:{unigrams[i]} {unigrams[i + 1]}")
    return features


def vectorize_text(text: str) -> MappingProxyType[str, float]:
    """Build an immutable L2-normalized sparse feature vector for ``text``."""
    features = tokenize_text(text)
    if not features:
        return MappingProxyType({})
    counts = Counter(features)
    norm = math.sqrt(sum(count * count for count in counts.values()))
    if norm <= 0.0:
        return MappingProxyType({})
    return MappingProxyType({term: count / norm for term, count in sorted(counts.items())})


def _freeze_str_mapping(value: Any, *, field_name: str) -> MappingProxyType[str, str]:
    if value is None:
        return MappingProxyType({})
    if not isinstance(value, Mapping):
        raise ValidationError(f"{field_name} must be a mapping, got {type(value).__name__}")
    copied: dict[str, str] = {}
    for key, val in value.items():
        if not isinstance(key, str):
            raise ValidationError(
                f"{field_name} key must be str, got {type(key).__name__}"
            )
        if not isinstance(val, str):
            raise ValidationError(
                f"{field_name} value must be str, got {type(val).__name__}"
            )
        copied[key] = val
    return MappingProxyType(copied)


def _freeze_weight_mapping(value: Any) -> MappingProxyType[str, float]:
    if value is None:
        return MappingProxyType({})
    if not isinstance(value, Mapping):
        raise ValidationError(f"weights must be a mapping, got {type(value).__name__}")
    copied: dict[str, float] = {}
    for key, val in value.items():
        if not isinstance(key, str):
            raise ValidationError(f"weights key must be str, got {type(key).__name__}")
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValidationError(f"weights value for {key!r} must be a finite float")
        copied[key] = float(val)
    return MappingProxyType(copied)


class IndexEntry(BaseModel):
    """Immutable indexed chunk entry with precomputed sparse feature weights."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk: Chunk
    provenance: str = ""
    document_metadata: Mapping[str, str] = Field(
        default_factory=lambda: MappingProxyType({})
    )
    weights: Mapping[str, float] = Field(
        default_factory=lambda: MappingProxyType({})
    )

    @field_validator("provenance", mode="before")
    @classmethod
    def _validate_provenance(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValidationError(
                f"provenance must be str, got {type(value).__name__}"
            )
        return value

    @field_validator("document_metadata", mode="before")
    @classmethod
    def _validate_document_metadata(cls, value: Any) -> MappingProxyType[str, str]:
        return _freeze_str_mapping(value, field_name="document_metadata")

    @field_validator("document_metadata", mode="after")
    @classmethod
    def _freeze_document_metadata(
        cls, value: Mapping[str, str]
    ) -> MappingProxyType[str, str]:
        return MappingProxyType(dict(value))

    @field_validator("weights", mode="before")
    @classmethod
    def _validate_weights(cls, value: Any) -> MappingProxyType[str, float]:
        return _freeze_weight_mapping(value)

    @field_validator("weights", mode="after")
    @classmethod
    def _freeze_weights(cls, value: Mapping[str, float]) -> MappingProxyType[str, float]:
        return MappingProxyType(dict(value))

    @model_validator(mode="before")
    @classmethod
    def _populate_weights_if_absent(cls, data: Any) -> Any:
        if not isinstance(data, Mapping):
            return data
        payload = dict(data)
        if "weights" not in payload or payload["weights"] is None:
            chunk = payload.get("chunk")
            if isinstance(chunk, Chunk):
                payload["weights"] = vectorize_text(chunk.text)
        return payload

    @field_serializer("document_metadata")
    def _serialize_document_metadata(self, value: Mapping[str, str]) -> dict[str, str]:
        return dict(value)

    @field_serializer("weights")
    def _serialize_weights(self, value: Mapping[str, float]) -> dict[str, float]:
        return dict(value)


class SearchHit(BaseModel):
    """Immutable ranked hit returned by an ``EvidenceIndex``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk: Chunk
    provenance: str = ""
    score: float
    document_metadata: Mapping[str, str] = Field(
        default_factory=lambda: MappingProxyType({})
    )

    @field_validator("provenance", mode="before")
    @classmethod
    def _validate_provenance(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValidationError(
                f"provenance must be str, got {type(value).__name__}"
            )
        return value

    @field_validator("score", mode="before")
    @classmethod
    def _validate_score(cls, value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(f"score must be float, got {type(value).__name__}")
        fval = float(value)
        if not math.isfinite(fval) or fval < 0.0 or fval > 1.0:
            raise ValidationError(f"score must be finite and in [0.0, 1.0], got {value!r}")
        return fval

    @field_validator("document_metadata", mode="before")
    @classmethod
    def _validate_document_metadata(cls, value: Any) -> MappingProxyType[str, str]:
        return _freeze_str_mapping(value, field_name="document_metadata")

    @field_validator("document_metadata", mode="after")
    @classmethod
    def _freeze_document_metadata(
        cls, value: Mapping[str, str]
    ) -> MappingProxyType[str, str]:
        return MappingProxyType(dict(value))

    @field_serializer("document_metadata")
    def _serialize_document_metadata(self, value: Mapping[str, str]) -> dict[str, str]:
        return dict(value)


@runtime_checkable
class EvidenceIndex(Protocol):
    """Minimal offline protocol for indexing and querying evidence chunks."""

    def add_chunks(
        self,
        chunks: Sequence[Chunk],
        *,
        provenance: str = "",
        document_metadata: Mapping[str, str] | None = None,
    ) -> int: ...

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        min_score: float = 0.0,
        allowed_privacy: frozenset[PrivacyLevel] | None = None,
        require_provenance: bool = False,
        project_id: str | None = None,
    ) -> list[SearchHit]: ...

    def count(self) -> int: ...


class InMemoryEvidenceIndex:
    """Deterministic in-memory sparse cosine index over ``Chunk`` records."""

    def __init__(self) -> None:
        self._entries: dict[str, IndexEntry] = {}

    def count(self) -> int:
        """Return the number of distinct indexed chunks."""
        return len(self._entries)

    def add_chunks(
        self,
        chunks: Sequence[Chunk],
        *,
        provenance: str = "",
        document_metadata: Mapping[str, str] | None = None,
    ) -> int:
        """Index ``chunks`` idempotently; fail closed on conflicting content hashes."""
        if isinstance(chunks, (str, bytes, Mapping)) or not isinstance(chunks, Iterable):
            raise ValidationError(
                f"chunks must be a sequence of Chunk, got {type(chunks).__name__}"
            )
        if not isinstance(provenance, str):
            raise ValidationError(
                f"provenance must be str, got {type(provenance).__name__}"
            )
        frozen_meta = _freeze_str_mapping(
            document_metadata, field_name="document_metadata"
        )

        validated: list[Chunk] = []
        seen_batch: dict[str, Chunk] = {}
        for item in chunks:
            if not isinstance(item, Chunk):
                raise ValidationError(
                    f"All items in chunks must be Chunk instances, got {type(item).__name__}"
                )
            try:
                PrivacyLevel(item.privacy)
            except ValueError as exc:
                raise ValidationError(
                    f"Chunk {item.id} has invalid privacy value: {item.privacy!r}"
                ) from exc

            existing_batch = seen_batch.get(item.id)
            if existing_batch is not None and existing_batch.content_hash != item.content_hash:
                raise ValidationError(
                    f"Conflicting content_hash in batch for chunk id {item.id}"
                )
            existing_stored = self._entries.get(item.id)
            if existing_stored is not None and existing_stored.chunk.content_hash != item.content_hash:
                raise ValidationError(
                    f"Conflicting content_hash for existing chunk id {item.id}"
                )
            seen_batch[item.id] = item
            validated.append(item)

        added = 0
        for chunk in validated:
            if chunk.id in self._entries:
                continue
            entry = IndexEntry(
                chunk=chunk,
                provenance=provenance,
                document_metadata=frozen_meta,
                weights=vectorize_text(chunk.text),
            )
            self._entries[chunk.id] = entry
            added += 1
        return added

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        min_score: float = 0.0,
        allowed_privacy: frozenset[PrivacyLevel] | None = None,
        require_provenance: bool = False,
        project_id: str | None = None,
    ) -> list[SearchHit]:
        """Return deterministically ranked ``SearchHit`` entries matching ``query``."""
        if not isinstance(query, str):
            raise ValidationError(f"query must be str, got {type(query).__name__}")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValidationError(f"top_k must be a positive int, got {top_k!r}")
        if (
            isinstance(min_score, bool)
            or not isinstance(min_score, (int, float))
            or not math.isfinite(min_score)
            or min_score < 0.0
            or min_score > 1.0
        ):
            raise ValidationError(
                f"min_score must be finite and in [0.0, 1.0], got {min_score!r}"
            )
        if allowed_privacy is not None:
            if isinstance(allowed_privacy, (str, bytes, Mapping)) or not isinstance(
                allowed_privacy, Iterable
            ):
                raise ValidationError(
                    "allowed_privacy must be a collection of PrivacyLevel values"
                )
            privacy_set = frozenset(allowed_privacy)
            if not all(isinstance(level, PrivacyLevel) for level in privacy_set):
                raise ValidationError(
                    "allowed_privacy must contain only PrivacyLevel members"
                )
        else:
            privacy_set = None

        if not isinstance(require_provenance, bool):
            raise ValidationError(
                f"require_provenance must be bool, got {type(require_provenance).__name__}"
            )
        if project_id is not None and (
            not isinstance(project_id, str) or not project_id.strip()
        ):
            raise ValidationError("project_id must be a non-blank str when provided")

        if not self._entries:
            return []

        query_weights = vectorize_text(query)
        if not query_weights:
            return []

        hits: list[SearchHit] = []
        for entry in self._entries.values():
            try:
                chunk_privacy = PrivacyLevel(entry.chunk.privacy)
            except ValueError as exc:
                raise ValidationError(
                    f"Stored chunk {entry.chunk.id} has invalid privacy: {entry.chunk.privacy!r}"
                ) from exc

            if privacy_set is not None and chunk_privacy not in privacy_set:
                continue
            if require_provenance and (
                not entry.provenance.strip() or not entry.chunk.source.strip()
            ):
                continue
            if project_id is not None:
                doc_pid = entry.document_metadata.get("project_id")
                if doc_pid is not None and doc_pid != project_id:
                    continue

            if not entry.weights:
                continue

            dot = 0.0
            for term, q_weight in query_weights.items():
                e_weight = entry.weights.get(term)
                if e_weight is not None:
                    dot += q_weight * e_weight

            score = round(min(1.0, max(0.0, dot)), 12)
            if score <= 0.0 or score < min_score:
                continue

            hits.append(
                SearchHit(
                    chunk=entry.chunk,
                    provenance=entry.provenance,
                    score=score,
                    document_metadata=entry.document_metadata,
                )
            )

        hits.sort(
            key=lambda hit: (
                -hit.score,
                hit.chunk.id,
                hit.chunk.document_id,
                hit.chunk.chunk_index,
            )
        )
        return hits[:top_k]

"""Scientific claim validation."""

from __future__ import annotations

from .claims import (
    DEFAULT_HEURISTIC_LIMITATION,
    ClaimEvidence,
    ClaimKind,
    ClaimStatus,
    ScientificClaim,
    ValidationResult,
)
from .validator import ScientificValidator
from .verifier import EvidenceSupportVerifier

__all__ = [
    "DEFAULT_HEURISTIC_LIMITATION",
    "ClaimEvidence",
    "ClaimKind",
    "ClaimStatus",
    "EvidenceSupportVerifier",
    "ScientificClaim",
    "ScientificValidator",
    "ValidationResult",
]

"""Fail-closed error hierarchy for the Scientific Brain. Errors never include secret material. ``safe_dict`` is the only representation that should be logged or returned to a caller."""

from __future__ import annotations
from typing import Any


class BrainError(Exception):
    """Base class for all brain failures."""

    code: str = "brain_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.retryable = retryable

    def safe_dict(self) -> dict[str, Any]:
        """Return a redacted-by-construction, JSON-safe error view."""
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }

    def __str__(self) -> str:
        return self.message


class ProviderError(BrainError):
    """A model or tool provider is unavailable or failed."""

    code: str = "provider_error"


class InsufficientEvidence(BrainError):
    """Retrieved evidence cannot support an answer."""

    code: str = "insufficient_evidence"


class PermissionDenied(BrainError):
    """A capability or tool is not permitted in this context (default-deny)."""

    code: str = "permission_denied"


class ValidationError(BrainError):
    """A draft claim or input failed validation."""

    code: str = "validation_error"


class CapabilityNotFound(BrainError):
    """The requested capability has no registered route."""

    code: str = "capability_not_found"

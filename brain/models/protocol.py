"""The adapter interface that keeps the brain provider-independent."""

from __future__ import annotations

from typing import Protocol, runtime_checkable, Any

from .result import ModelRequest, ModelResponse


@runtime_checkable
class ModelAdapter(Protocol):
    """Implement this to add a model provider; no brain core changes needed."""

    name: str
    is_hosted: bool
    key_env_var: str | None

    def capabilities(self) -> list[str]: ...
    def complete(self, request: ModelRequest) -> ModelResponse: ...
    def health(self) -> bool: ...

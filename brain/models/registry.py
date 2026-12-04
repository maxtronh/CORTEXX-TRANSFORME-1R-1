"""Ordered registry of model adapters."""

from __future__ import annotations

from typing import Any

from .protocol import ModelAdapter


class ModelRegistry:
    """Stores adapters in registration order; duplicates are rejected."""

    def __init__(self) -> None:
        self._adapters: dict[str, ModelAdapter] = {}
        self._order: list[str] = []

    def register(self, adapter: ModelAdapter) -> None:
        if adapter.name in self._adapters:
            raise ValueError(f"Duplicate adapter name: {adapter.name}")
        self._adapters[adapter.name] = adapter
        self._order.append(adapter.name)

    def get(self, name: str) -> ModelAdapter:
        if name not in self._adapters:
            raise KeyError(f"Adapter not found: {name}")
        return self._adapters[name]

    def names(self) -> list[str]:
        return list(self._order)

    def for_capability(self, capability: str) -> list[ModelAdapter]:
        return [self._adapters[n] for n in self._order
                if capability in self._adapters[n].capabilities()]

    def select(self, names: list[str], capability: str) -> list[ModelAdapter]:
        """Return registered adapters matching ``names`` in preference order."""
        result = []
        for name in names:
            adapter = self._adapters.get(name)
            if adapter is not None and capability in adapter.capabilities():
                result.append(adapter)
        return result

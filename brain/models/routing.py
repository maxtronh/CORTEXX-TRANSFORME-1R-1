"""Model routing: select_provider.

M1: simplified selection. Full privacy-aware, env-key-gated hosted routing is
deferred to M6 (provider security policy). The recovered specification
(brain/models/routing.pyi) defines SENSITIVE_LEVELS, privacy_allows_adapter(),
and select_provider(registry, provider_names, privacy, settings, capability)
which raises ProviderError (fail closed). M1 implements only offline adapter
selection without privacy gating or key presence checks.
"""

from __future__ import annotations

from typing import Any

from .protocol import ModelAdapter


def select_provider(registry: Any, names: list[str], capability: str) -> "ModelAdapter | None":
    """Return the first registered adapter matching names and capability, or None.

    M1 simplified selection. Full privacy-aware routing (with env-key gating
    and ProviderError on denial) is deferred to M6.
    """
    adapters = registry.select(names, capability)
    return adapters[0] if adapters else None

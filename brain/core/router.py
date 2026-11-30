"""Capability routing. Unknown capabilities fail closed."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .contracts import Capability, PrivacyLevel
from .errors import CapabilityNotFound, PermissionDenied


@dataclass(frozen=True)
class RouteSpec:
    """Static route: which adapters and tools a capability may use."""

    capability: Capability
    provider_names: tuple[str, ...] = ()
    tool_names: tuple[str, ...] = ()
    allowed_privacy: frozenset[PrivacyLevel] = frozenset(
        {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}
    )
    description: str = ""


class CapabilityRouter:
    """Maps a capability string to an explicit, privacy-aware route spec."""

    def __init__(self, routes: dict[Capability, RouteSpec] | None = None) -> None:
        self._routes: dict[Capability, RouteSpec] = dict(routes) if routes else {}

    @staticmethod
    def default_routes() -> dict[Capability, RouteSpec]:
        return {
            Capability.GENERAL_QA: RouteSpec(
                capability=Capability.GENERAL_QA,
                provider_names=("echo",),
                tool_names=(),
                allowed_privacy=frozenset({PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}),
                description="General QA via offline echo adapter",
            ),
            Capability.DOCUMENT_QA: RouteSpec(
                capability=Capability.DOCUMENT_QA,
                provider_names=("echo",),
                tool_names=(),
                allowed_privacy=frozenset(
                    {PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL, PrivacyLevel.SENSITIVE}
                ),
                description="Document QA via offline echo adapter",
            ),
            Capability.WILDFIRE_DETECT: RouteSpec(
                capability=Capability.WILDFIRE_DETECT,
                provider_names=("echo",),
                tool_names=("wildfire",),
                allowed_privacy=frozenset({PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}),
                description="Wildfire detection via synthetic tool",
            ),
        }

    def register(self, spec: RouteSpec) -> None:
        self._routes[spec.capability] = spec

    def resolve(
        self, capability: str | Capability, privacy: PrivacyLevel = PrivacyLevel.INTERNAL
    ) -> RouteSpec:
        """Resolve a route or raise ``CapabilityNotFound`` / ``PermissionDenied``."""
        # Coerce privacy input to a PrivacyLevel.
        if isinstance(privacy, PrivacyLevel):
            pass
        elif isinstance(privacy, str):
            try:
                privacy = PrivacyLevel(privacy)
            except ValueError:
                raise PermissionDenied(f"Invalid privacy level: {privacy}")
        else:
            raise PermissionDenied(f"Invalid privacy level: {privacy}")

        cap: Capability | None = None
        if isinstance(capability, Capability):
            cap = capability
        else:
            try:
                cap = Capability(capability)
            except ValueError:
                raise CapabilityNotFound(f"Unknown capability: {capability}")
        spec = self._routes.get(cap)
        if spec is None:
            raise CapabilityNotFound(f"No route registered for capability: {capability}")
        if privacy not in spec.allowed_privacy:
            raise PermissionDenied(
                f"Capability {capability} not permitted at privacy level {privacy.value}"
            )
        return spec

    def capabilities(self) -> list[str]:
        return [c.value for c in self._routes]

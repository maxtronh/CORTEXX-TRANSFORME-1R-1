"""Offline Scientific Brain facade. Wires the existing brain components into one query path. The brain only uses components constructed here or injected by the caller: it imports no project module, performs no network I/O, and cannot produce a forecast."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .contracts import (
    QueryRequest,
    QueryContext,
    PrivacyLevel,
    Capability,
    to_json_value,
)
from .errors import BrainError, CapabilityNotFound, PermissionDenied
from .router import CapabilityRouter, RouteSpec
from .clock import Clock, UTCClock, FixedClock
from .config import BrainSettings, get_settings
from ..models.registry import ModelRegistry
from ..models.adapters.echo import EchoAdapter
from ..models.result import ModelRequest
from ..models.routing import select_provider

@dataclass
class QueryResult:
    """Transport-neutral result of one brain query."""

    response: Any
    evaluation: Any = None
    evidence_ids: tuple[str, ...] = ()
    audit_event_ids: tuple[str, ...] = ()

    def abstained(self) -> bool:
        return getattr(self.response, "abstained", False)

    def answer(self) -> str:
        return getattr(self.response, "answer", "")

    def to_dict(self) -> dict[str, Any]:
        try:
            if callable(getattr(self.response, "to_dict", None)):
                resp_val = self.response.to_dict()
            else:
                resp_val = to_json_value(self.response)
        except (TypeError, ValueError):
            resp_val = str(self.response)
        try:
            if self.evaluation is None:
                eval_val = None
            elif callable(getattr(self.evaluation, "to_dict", None)):
                eval_val = self.evaluation.to_dict()
            else:
                eval_val = to_json_value(self.evaluation)
        except (TypeError, ValueError):
            eval_val = str(self.evaluation) if self.evaluation is not None else None
        return {
            "response": resp_val,
            "evaluation": eval_val,
            "evidence_ids": list(self.evidence_ids),
            "audit_event_ids": list(self.audit_event_ids),
        }

class ScientificBrain:
    """Query facade over routing, tools, retrieval, models and validation."""

    def __init__(
        self,
        router: CapabilityRouter,
        models: Any = None,
        tools: Any = None,
        executor: Any = None,
        retriever: Any = None,
        validator: Any = None,
        audit: Any = None,
        settings: BrainSettings | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.router = router
        self.models = models
        self.tools = tools
        self.executor = executor
        self.retriever = retriever
        self.validator = validator
        self.audit = audit
        self.settings = settings if settings is not None else get_settings()
        self.clock = clock if clock is not None else UTCClock()
        def _last_draft(self) -> Any | None:
        """Return the last adapter draft, if any."""
        return self._last_draft

    def capabilities(self) -> list[str]:
        return self.router.capabilities()

    def health(self) -> dict[str, Any]:
        return {"status": "ok", "offline": self.settings.offline_only}

    def _adapters(self) -> list:
        if self.models is None:
            return []
        if hasattr(self.models, "names"):
            return [self.models.get(n) for n in self.models.names()]
        return []

    def _emit(
        self,
        action: str,
        request: QueryRequest,
        fields: dict[str, Any],
        outcome: str,
        evidence_ids: tuple[str, ...],
    ) -> None:
        if self.audit is not None and hasattr(self.audit, "append"):
            try:
                self.audit.append(
                    {
                        "action": action,
                        "request": request,
                        "fields": fields,
                        "outcome": outcome,
                        "evidence_ids": evidence_ids,
                    }
                )
            except Exception as exc:
                logging.getLogger("brain.core.orchestrator").warning(
                    "Audit sink failed: %s", type(exc).__name__
                )

    def audit_event(
        self,
        action: str,
        request: QueryRequest,
        fields: dict[str, Any],
        outcome: str,
        evidence_ids: tuple[str, ...] = (),
    ) -> None:
        self._emit(action, request, fields, outcome, evidence_ids)

    def query(self, request: QueryRequest) -> QueryResult:
        """Run one bounded query. Every rejection is audited and re-raised."""
        try:
            spec = self.router.resolve(request.capability, request.context.privacy)
        except (CapabilityNotFound, PermissionDenied) as exc:
            self._emit(
                "query",
                request,
                {
                    "capability": request.capability.value
                    if hasattr(request.capability, "value")
                    else str(request.capability)
                },
                "denied",
                (),
            )
            raise
        # M1: consult adapter if available (does not claim invocation in response)
        adapter = None
        if self.models is not None and hasattr(self.models, "select") and hasattr(self.models, "names"):
            cap_str = request.capability.value if hasattr(request.capability, "value") else str(request.capability)
            adapter = select_provider(self.models, ["echo"], cap_str)
        if adapter is not None and hasattr(adapter, "complete"):
            try:
                req = ModelRequest(
                    prompt=request.question,
                    capability=request.capability.value if hasattr(request.capability, "value") else str(request.capability),
                    project_id=request.context.project_id,
                    privacy=request.context.privacy.value if hasattr(request.context.privacy, "value") else str(request.context.privacy),
                )
                self._last_draft = adapter.complete(req)
                outcome = "ok"
                limitations = ("M1: adapter consulted, validation not yet implemented.",)
            except (ValueError, TypeError, RuntimeError, OSError) as exc:
                logging.getLogger("brain.core.orchestrator").warning(
                    "Adapter execution failed: %s", type(exc).__name__
                )
                outcome = "adapter_failed"
                limitations = ("M1: adapter failed.",)
        else:
            outcome = "ok"
            limitations = ("M1: no adapter available.",)
        response = _M0Response(
            answer="M0: capability routed, full pipeline not yet implemented.",
            claims=(),
            abstained=True,
            limitations=limitations,
            contradictions=(),
            is_forecast=False,
            capability=request.capability.value
            if hasattr(request.capability, "value")
            else str(request.capability),
            project_id=request.context.project_id,
        )
        result = QueryResult(response=response, evaluation=None, evidence_ids=(), audit_event_ids=())
        self._emit(
            "query",
            request,
            {"capability": request.capability.value if hasattr(request.capability, "value") else str(request.capability)},
            outcome,
            (),
        )
        return result

    def _run_tools(self, tool_names: list[str], context: Any) -> list:
        return []

def _offline_corpus() -> list:
    """Small built-in SYNTHETIC corpus for the default offline brain."""
    return []

class _M0Response:
    """Minimal response for M0 (no model inference)."""

    def __init__(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)

    abstained: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if not k.startswith("_")}

def build_offline_brain(clock=None, settings=None, include_corpus=True):
    """Construct the fully offline M0 brain with deterministic components."""
    if clock is None:
        clock = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    if settings is None:
        from .config import get_settings

        settings = get_settings()
    router = CapabilityRouter(CapabilityRouter.default_routes())
    registry = ModelRegistry()
    registry.register(EchoAdapter())
    return ScientificBrain(
        router=router,
        models=registry,
        tools=None,
        executor=None,
        retriever=None,
        validator=None,
        audit=None,
        settings=settings,
        clock=clock,
    )

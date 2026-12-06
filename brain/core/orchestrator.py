"""Offline Scientific Brain facade. Wires the existing brain components into one query path. The brain only uses components constructed here or injected by the caller: it imports no project module, performs no network I/O, and cannot produce a forecast."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from ..knowledge.retriever import RetrievalResult
from ..models.adapters.echo import EchoAdapter
from ..models.registry import ModelRegistry
from ..models.result import DraftClaim, EvidenceDescriptor, ModelRequest, ModelResponse
from ..models.routing import select_provider
from ..science.claims import ClaimStatus, ValidationResult
from .clock import Clock, FixedClock, UTCClock
from .config import BrainSettings, get_settings
from .contracts import QueryContext, QueryRequest, to_json_value
from .errors import CapabilityNotFound, PermissionDenied
from .router import CapabilityRouter


@runtime_checkable
class RetrieverProtocol(Protocol):
    """Minimal retrieval dependency contract for ``ScientificBrain``."""

    def retrieve(
        self,
        query: str,
        context: QueryContext,
        *,
        top_k: int = 5,
        min_score: float | None = None,
    ) -> RetrievalResult: ...


@runtime_checkable
class ValidatorProtocol(Protocol):
    """Minimal scientific claim validation contract for ``ScientificBrain``."""

    def validate(
        self,
        drafts: Sequence[DraftClaim],
        evidence: Sequence[EvidenceDescriptor],
        *,
        is_forecast: bool = False,
        extra_limitations: Sequence[str] = (),
    ) -> ValidationResult: ...


def _format_validated_answer(validation: ValidationResult) -> str:
    """Format a safe answer strictly from supported or partially supported claims."""
    grounded = [
        claim
        for claim in validation.claims
        if claim.status in (ClaimStatus.SUPPORTED, ClaimStatus.PARTIALLY_SUPPORTED)
    ]
    segments = [f"[{claim.kind.value}] {claim.text}" for claim in grounded]
    summary = " ".join(segments)
    if validation.is_forecast:
        summary = f"[Forecast] {summary}"
    omitted = validation.unsupported_count + validation.insufficient_count
    if omitted > 0:
        summary = (
            f"{summary} ({omitted} unverified claim(s) omitted from supported summary.)"
        )
    return summary


@dataclass
class QueryResult:
    """Transport-neutral result of one brain query."""

    response: Any
    evaluation: ValidationResult | None = None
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
        eval_val: Any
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
        retriever: RetrieverProtocol | None = None,
        validator: ValidatorProtocol | None = None,
        audit: Any = None,
        settings: BrainSettings | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.router = router
        self.models = models
        self.tools = tools
        self.executor = executor
        self.retriever: RetrieverProtocol | None = retriever
        self.validator: ValidatorProtocol | None = validator
        self.audit = audit
        self.settings = settings if settings is not None else get_settings()
        self.clock = clock if clock is not None else UTCClock()
        self._last_draft: ModelResponse | None = None

    def last_draft(self) -> ModelResponse | None:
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
        except (CapabilityNotFound, PermissionDenied):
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
        self._last_draft = None
        cap_str = (
            request.capability.value
            if hasattr(request.capability, "value")
            else str(request.capability)
        )
        privacy_str = (
            request.context.privacy.value
            if hasattr(request.context.privacy, "value")
            else str(request.context.privacy)
        )

        # M2.3: retrieve grounded evidence if a retriever is configured
        retrieval: RetrievalResult | None = None
        evidence: tuple[EvidenceDescriptor, ...] = ()
        evidence_ids: tuple[str, ...] = ()
        if self.retriever is not None:
            effective_top_k = min(
                request.top_k,
                request.context.max_evidence,
                self.settings.max_top_k,
            )
            retrieval = self.retriever.retrieve(
                request.question,
                request.context,
                top_k=effective_top_k,
                min_score=self.settings.min_evidence_score,
            )
            evidence = retrieval.evidence
            evidence_ids = tuple(item.id for item in evidence)

        # M1: consult the route's configured adapter if available (unvalidated draft stays internal)
        adapter = None
        limitations: tuple[str, ...] = ()
        if self.models is not None and hasattr(self.models, "select"):
            adapter = select_provider(self.models, list(spec.provider_names), cap_str)

        if adapter is not None and hasattr(adapter, "complete"):
            if getattr(adapter, "is_hosted", False) and not self.settings.hosted_allowed_for(
                request.context.privacy
            ):
                outcome = "denied"
                limitations = ("M1: hosted adapter disallowed by offline/privacy policy.",)
            else:
                try:
                    req = ModelRequest(
                        prompt=request.question,
                        evidence=evidence,
                        seed=self.settings.echo_seed,
                        capability=cap_str,
                        project_id=request.context.project_id,
                        privacy=privacy_str,
                    )
                    self._last_draft = adapter.complete(req)
                    outcome = "ok"
                    if retrieval is None:
                        limitations = (
                            "M1: adapter consulted, validation not yet implemented.",
                        )
                    elif not evidence_ids:
                        limitations = (
                            "M2: no supporting evidence found; abstained.",
                        )
                    else:
                        limitations = (
                            "M2: evidence retrieved and passed to adapter; scientific validation not yet implemented.",
                        )
                except (ValueError, TypeError, RuntimeError, OSError) as exc:
                    logging.getLogger("brain.core.orchestrator").warning(
                        "Adapter execution failed: %s", type(exc).__name__
                    )
                    outcome = "adapter_failed"
                    limitations = ("M1: adapter failed.",)
        else:
            outcome = "ok"
            if retrieval is not None and not evidence_ids:
                limitations = ("M2: no supporting evidence found; abstained.",)
            else:
                limitations = ("M1: no adapter available.",)

        # M2.4: invoke scientific validator only when configured and a draft exists
        validation: ValidationResult | None = None
        if self.validator is not None and self._last_draft is not None:
            validation = self.validator.validate(self._last_draft.claims, evidence)

        if validation is not None:
            claims = validation.claims
            abstained = validation.abstained
            limitations = validation.limitations
            contradictions = validation.contradictions
            is_forecast = validation.is_forecast
            if validation.abstained:
                outcome = "abstained"
                answer = (
                    validation.abstention_reason
                    or "Abstaining: scientific validation could not ground an unqualified answer."
                )
            else:
                outcome = "ok"
                answer = _format_validated_answer(validation)
        else:
            claims = ()
            abstained = True
            contradictions = ()
            is_forecast = False
            if retrieval is not None and not evidence_ids:
                answer = "M0: capability routed; no matching evidence found, abstained."
            elif retrieval is not None and evidence_ids and self._last_draft is not None:
                answer = (
                    "M0: capability routed; M2 evidence retrieved and draft recorded, validation not yet implemented."
                )
            elif self._last_draft is not None:
                answer = (
                    "M0: capability routed; M1 adapter draft recorded, validation not yet implemented."
                )
            else:
                answer = "M0: capability routed, full pipeline not yet implemented."

        response = _M0Response(
            answer=answer,
            claims=claims,
            abstained=abstained,
            limitations=limitations,
            contradictions=contradictions,
            is_forecast=is_forecast,
            capability=cap_str,
            project_id=request.context.project_id,
        )
        result = QueryResult(
            response=response,
            evaluation=validation,
            evidence_ids=evidence_ids,
            audit_event_ids=(),
        )
        audit_fields: dict[str, Any] = {"capability": cap_str}
        if retrieval is not None:
            audit_fields["evidence_count"] = len(evidence_ids)
            audit_fields["filtered_by_privacy"] = retrieval.diagnostics.filtered_by_privacy
            audit_fields["filtered_by_provenance"] = retrieval.diagnostics.filtered_by_provenance
            audit_fields["filtered_by_project"] = retrieval.diagnostics.filtered_by_project
            audit_fields["duplicates_suppressed"] = retrieval.diagnostics.duplicates_suppressed
        if validation is not None:
            audit_fields["validated"] = True
            audit_fields["abstained"] = validation.abstained
            audit_fields["is_forecast"] = validation.is_forecast
            audit_fields["verified_evidence_ids"] = validation.verified_evidence_ids
            audit_fields["contradiction_refs"] = validation.contradictions
            audit_fields["claim_counts"] = {
                "supported": validation.supported_count,
                "partial": validation.partial_count,
                "contradicted": validation.contradicted_count,
                "unsupported": validation.unsupported_count,
                "insufficient": validation.insufficient_count,
            }
        self._emit(
            "query",
            request,
            audit_fields,
            outcome,
            evidence_ids,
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
        return {
            k: to_json_value(v)
            for k, v in self.__dict__.items()
            if not k.startswith("_")
        }

def build_offline_brain(
    clock=None,
    settings=None,
    include_corpus=True,
    validator=None,
):
    """Construct the fully offline M0 brain with deterministic components."""
    if clock is None:
        clock = FixedClock(datetime(2026, 1, 1, tzinfo=UTC))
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
        validator=validator,
        audit=None,
        settings=settings,
        clock=clock,
    )

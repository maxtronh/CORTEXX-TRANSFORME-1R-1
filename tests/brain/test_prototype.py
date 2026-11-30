"""Offline tests for the M0 Scientific Brain core."""

from __future__ import annotations

import socket
from unittest.mock import patch

import httpx
import pytest

from brain.core.clock import Clock, FixedClock, UTCClock
from brain.core.config import BrainSettings, get_settings
from brain.core.contracts import (
    Capability,
    MAX_QUESTION_LENGTH,
    MAX_TOP_K,
    PROJECT_ID_PATTERN,
    PrivacyLevel,
    QueryContext,
    QueryRequest,
    to_json_value,
)
from brain.core.errors import (
    BrainError,
    CapabilityNotFound,
    InsufficientEvidence,
    PermissionDenied,
    ProviderError,
    ValidationError,
)
from brain.core.orchestrator import ScientificBrain, build_offline_brain, QueryResult, _M0Response
from brain.core.router import CapabilityRouter, RouteSpec


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------


class TestContracts:
    @pytest.mark.offline
    def test_query_request_validates_boundaries_and_defaults(self):
        ctx = QueryContext(project_id="07-neo")
        req = QueryRequest(question="What is X?", capability=Capability.GENERAL_QA, context=ctx)
        assert req.top_k == 5
        assert req.question == "What is X?"

        # max length
        with pytest.raises(Exception):
            QueryRequest(
                question="a" * (MAX_QUESTION_LENGTH + 1),
                capability=Capability.GENERAL_QA,
                context=ctx,
            )
        # blank question
        with pytest.raises(Exception):
            QueryRequest(question="   ", capability=Capability.GENERAL_QA, context=ctx)
        # top_k bounds
        with pytest.raises(Exception):
            QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx, top_k=0)
        with pytest.raises(Exception):
            QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx, top_k=MAX_TOP_K + 1)

    @pytest.mark.offline
    def test_query_context_validates_tool_names(self):
        with pytest.raises(Exception):
            QueryContext(project_id="07-neo", allow_tools=["a" * 65])
        with pytest.raises(Exception):
            QueryContext(project_id="07-neo", allow_tools=[""])
        ctx = QueryContext(project_id="07-neo", allow_tools=["wildfire"])
        assert ctx.allow_tools == ["wildfire"]

    @pytest.mark.offline
    def test_query_context_project_id_pattern(self):
        with pytest.raises(Exception):
            QueryContext(project_id="bad")
        with pytest.raises(Exception):
            QueryContext(project_id="0-neo")
        ctx = QueryContext(project_id="07-neo")
        assert ctx.project_id == "07-neo"

    @pytest.mark.offline
    def test_privacy_level_ordering(self):
        assert PrivacyLevel.PUBLIC.value == "public"
        assert PrivacyLevel.RESTRICTED.value == "restricted"
        assert list(PrivacyLevel) == [PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL, PrivacyLevel.SENSITIVE, PrivacyLevel.RESTRICTED]

    @pytest.mark.offline
    def test_capability_enum_values(self):
        assert Capability.GENERAL_QA.value == "general_qa"
        assert Capability.DOCUMENT_QA.value == "document_qa"
        assert Capability.WILDFIRE_DETECT.value == "wildfire_detect"

    @pytest.mark.offline
    def test_to_json_value_primitives(self):
        assert to_json_value(None) is None
        assert to_json_value("x") == "x"
        assert to_json_value(42) == 42
        assert to_json_value(True) is True
        assert to_json_value(PrivacyLevel.PUBLIC) == "public"

    @pytest.mark.offline
    def test_to_json_value_containers(self):
        assert to_json_value([1, 2]) == [1, 2]
        assert to_json_value({"a": 1}) == {"a": 1}


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------


class TestRouter:
    @pytest.mark.offline
    def test_router_resolves_known_unknown_and_privacy_restricted_routes(self):
        router = CapabilityRouter(CapabilityRouter.default_routes())

        # known capability resolves
        spec = router.resolve(Capability.GENERAL_QA, PrivacyLevel.INTERNAL)
        assert spec.capability == Capability.GENERAL_QA

        # unknown capability raises
        with pytest.raises(CapabilityNotFound):
            router.resolve("nonexistent_capability", PrivacyLevel.INTERNAL)

        # restricted privacy on a route that doesn't allow it
        with pytest.raises(PermissionDenied):
            router.resolve(Capability.GENERAL_QA, PrivacyLevel.RESTRICTED)

        # capabilities list
        caps = router.capabilities()
        assert "general_qa" in caps
        assert "document_qa" in caps
        assert "wildfire_detect" in caps

    @pytest.mark.offline
    def test_router_register_and_resolve(self):
        router = CapabilityRouter()
        spec = RouteSpec(capability=Capability.GENERAL_QA, provider_names=("echo",))
        router.register(spec)
        resolved = router.resolve(Capability.GENERAL_QA)
        assert resolved is spec

    @pytest.mark.offline
    def test_router_unknown_capability_string(self):
        router = CapabilityRouter(CapabilityRouter.default_routes())
        with pytest.raises(CapabilityNotFound):
            router.resolve("totally_unknown", PrivacyLevel.PUBLIC)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class TestErrors:
    @pytest.mark.offline
    def test_error_safe_dict_redacts(self):
        err = BrainError("secret message", details={"key": "value"}, retryable=True)
        sd = err.safe_dict()
        assert sd["code"] == "brain_error"
        assert sd["message"] == "secret message"
        assert sd["retryable"] is True
        assert "details" not in sd

    @pytest.mark.offline
    def test_error_subclasses(self):
        assert issubclass(CapabilityNotFound, BrainError)
        assert issubclass(PermissionDenied, BrainError)
        assert issubclass(ValidationError, BrainError)
        assert issubclass(InsufficientEvidence, BrainError)
        assert issubclass(ProviderError, BrainError)

    @pytest.mark.offline
    def test_error_codes(self):
        assert BrainError("x").code == "brain_error"
        assert CapabilityNotFound("x").code == "capability_not_found"
        assert PermissionDenied("x").code == "permission_denied"
        assert ValidationError("x").code == "validation_error"
        assert ProviderError("x").code == "provider_error"
        assert InsufficientEvidence("x").code == "insufficient_evidence"


# ---------------------------------------------------------------------------
# Clock
# ---------------------------------------------------------------------------


class TestClock:
    @pytest.mark.offline
    def test_clock_determinism(self):
        from datetime import datetime, timezone

        fixed = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
        assert fixed.now() == fixed.now()
        assert fixed.now().tzinfo is not None

        utc = UTCClock()
        t1 = utc.now()
        t2 = utc.now()
        assert t1.tzinfo is not None
        assert t2.tzinfo is not None


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


class TestConfig:
    @pytest.mark.offline
    def test_brain_settings_secret_str(self):
        from pydantic import SecretStr

        settings = BrainSettings()
        assert settings.offline_only is True
        assert settings.environment == "offline"
        assert settings.openai_api_key is None
        assert settings.anthropic_api_key is None
        # SecretStr type check
        s2 = BrainSettings(openai_api_key="test-key")
        assert isinstance(s2.openai_api_key, SecretStr)
        assert s2.openai_api_key.get_secret_value() == "test-key"
        # has_key checks env without revealing value
        import os

        os.environ["BRAIN_TEST_KEY"] = "secret123"
        assert settings.has_key("BRAIN_TEST_KEY") is True
        del os.environ["BRAIN_TEST_KEY"]
        assert settings.has_key("BRAIN_TEST_KEY") is False

    @pytest.mark.offline
    def test_hosted_allowed_for(self):
        settings = BrainSettings()
        assert settings.hosted_allowed_for(PrivacyLevel.PUBLIC) is False  # offline_only=True
        settings2 = BrainSettings(offline_only=False)
        assert settings2.hosted_allowed_for(PrivacyLevel.PUBLIC) is True
        assert settings2.hosted_allowed_for(PrivacyLevel.INTERNAL) is True
        assert settings2.hosted_allowed_for(PrivacyLevel.SENSITIVE) is False
        assert settings2.hosted_allowed_for(PrivacyLevel.RESTRICTED) is False
        settings3 = BrainSettings(offline_only=False, allow_hosted_for_sensitive=True)
        assert settings3.hosted_allowed_for(PrivacyLevel.SENSITIVE) is True


# ---------------------------------------------------------------------------
# Orchestrator / offline brain
# ---------------------------------------------------------------------------


class TestOrchestrator:
    @pytest.mark.offline
    def test_build_offline_brain_constructs_without_network(self):
        brain = build_offline_brain()
        assert brain is not None
        assert brain.capabilities() is not None
        assert isinstance(brain.capabilities(), list)
        assert brain.health()["status"] == "ok"
        assert brain.health()["offline"] is True

    @pytest.mark.offline
    def test_unknown_capability_raises_capability_not_found(self):
        brain = build_offline_brain()
        ctx = QueryContext(project_id="07-neo")
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        # Register a router with no routes to force CapabilityNotFound
        from brain.core.router import CapabilityRouter

        empty_router = CapabilityRouter({})
        brain.router = empty_router
        with pytest.raises(CapabilityNotFound):
            brain.query(req)

    @pytest.mark.offline
    def test_restricted_privacy_raises_permission_denied(self):
        brain = build_offline_brain()
        ctx = QueryContext(project_id="07-neo", privacy=PrivacyLevel.RESTRICTED)
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        with pytest.raises(PermissionDenied):
            brain.query(req)

    @pytest.mark.offline
    def test_query_returns_result(self):
        brain = build_offline_brain()
        ctx = QueryContext(project_id="07-neo")
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        result = brain.query(req)
        assert isinstance(result, QueryResult)
        assert result.abstained() is True
        assert "M0" in result.answer()

    @pytest.mark.offline
    def test_fixed_clock_injection(self):
        from datetime import datetime, timezone

        fixed = FixedClock(datetime(2026, 6, 15, tzinfo=timezone.utc))
        brain = build_offline_brain(clock=fixed)
        assert brain.clock.now() == datetime(2026, 6, 15, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Dependency boundary
# ---------------------------------------------------------------------------


class TestDependencyBoundary:
    @pytest.mark.offline
    def test_dependency_direction_has_no_project_or_brain_couplings(self):
        import os
        import re

        brain_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "brain")
        # Actually, brain is at repo root
        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        brain_dir = os.path.join(repo_root, "brain")
        project_imports = []
        for root, _dirs, files in os.walk(brain_dir):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8") as f:
                    for i, line in enumerate(f, 1):
                        stripped = line.strip()
                        if stripped.startswith("import ") or stripped.startswith("from "):
                            if "projects." in stripped or "projects/" in stripped:
                                project_imports.append(f"{fpath}:{i}: {stripped}")
        assert project_imports == [], f"brain imports project modules: {project_imports}"

    @pytest.mark.offline
    def test_no_network_guard_blocks_http_and_socket_during_offline_queries(self):
        import socket

        original_socket = socket.socket
        original_httpx_client = None
        try:
            import httpx

            original_httpx_client = httpx.Client
        except Exception:
            pass

        def blocked_socket(*args, **kwargs):
            raise RuntimeError("network access blocked")

        def blocked_client(*args, **kwargs):
            raise RuntimeError("httpx client blocked")

        with patch("socket.socket", blocked_socket):
            if original_httpx_client is not None:
                with patch("httpx.Client", blocked_client):
                    brain = build_offline_brain()
                    ctx = QueryContext(project_id="07-neo")
                    req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
                    result = brain.query(req)
                    assert result is not None
            else:
                brain = build_offline_brain()
                ctx = QueryContext(project_id="07-neo")
                req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
                result = brain.query(req)
                assert result is not None


# ---------------------------------------------------------------------------
# Regression fixes (M0 Brain core)
# ---------------------------------------------------------------------------


class TestRouterPrivacyCoercion:
    @pytest.mark.offline
    def test_router_string_privacy_denied(self):
        from brain.core.router import CapabilityRouter

        router = CapabilityRouter(CapabilityRouter.default_routes())
        with pytest.raises(PermissionDenied):
            router.resolve(Capability.GENERAL_QA, "restricted")

    @pytest.mark.offline
    def test_router_invalid_privacy_string(self):
        from brain.core.router import CapabilityRouter

        router = CapabilityRouter(CapabilityRouter.default_routes())
        with pytest.raises(PermissionDenied):
            router.resolve(Capability.GENERAL_QA, "bogus")


class TestToJsonValueEnum:
    @pytest.mark.offline
    def test_to_json_value_str_enum(self):
        assert to_json_value(PrivacyLevel.PUBLIC) == "public"
        assert isinstance(to_json_value(PrivacyLevel.PUBLIC), str)

    @pytest.mark.offline
    def test_to_json_value_nested(self):
        assert to_json_value({"a": [PrivacyLevel.PUBLIC, 42]}) == {"a": ["public", 42]}


class TestQueryResultToDict:
    @pytest.mark.offline
    def test_query_result_to_dict(self):
        result = QueryResult(response=_M0Response(answer="hi", abstained=False))
        d = result.to_dict()
        assert isinstance(d["response"], dict)
        assert d["response"]["answer"] == "hi"
        assert d["response"]["abstained"] is False


class TestQueryRejectionAudited:
    @pytest.mark.offline
    def test_query_rejection_audited(self):
        brain = build_offline_brain()
        events = []

        class Sink:
            def append(self, event):
                events.append(event)

        brain.audit = Sink()
        ctx = QueryContext(project_id="07-neo", privacy=PrivacyLevel.RESTRICTED)
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        with pytest.raises(PermissionDenied):
            brain.query(req)
        assert any(e.get("outcome") == "denied" for e in events)


class TestFixedClockNormalization:
    @pytest.mark.offline
    def test_fixed_clock_naive_normalized(self):
        from datetime import datetime, timezone

        clock = FixedClock(datetime(2026, 1, 1))
        assert clock.now().tzinfo is not None
        assert clock.now().tzinfo == timezone.utc

    @pytest.mark.offline
    def test_fixed_clock_aware_preserved(self):
        from datetime import datetime, timezone

        tz = timezone.utc
        clock = FixedClock(datetime(2026, 1, 1, tzinfo=tz))
        assert clock.now().tzinfo == tz


class TestEmitFailureLogged:
    @pytest.mark.offline
    def test_emit_failure_logged(self, caplog):
        import logging

        brain = build_offline_brain()

        class BadSink:
            def append(self, event):
                raise RuntimeError("boom")

        brain.audit = BadSink()
        ctx = QueryContext(project_id="07-neo")
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        with caplog.at_level(logging.WARNING, logger="brain.core.orchestrator"):
            brain._emit("query", req, {"capability": "general_qa"}, "ok", ())
        assert any("Audit sink failed" in r.message for r in caplog.records)
        assert any("RuntimeError" in r.message for r in caplog.records)

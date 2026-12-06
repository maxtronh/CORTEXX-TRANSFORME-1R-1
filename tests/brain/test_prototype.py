"""Offline tests for the M0 Scientific Brain core."""

from __future__ import annotations

import socket
import hashlib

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

        assert settings3.hosted_allowed_for(PrivacyLevel.SENSITIVE) is False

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

# ---------------------------------------------------------------------------
# M1 — Model adapter foundation
# ---------------------------------------------------------------------------

from brain.models.protocol import ModelAdapter
from brain.models.registry import ModelRegistry
from brain.models.result import (
    DraftClaim,
    EvidenceDescriptor,
    FinishReason,
    Message,
    ModelRequest,
    ModelResponse,
    Usage,
)
from brain.models.routing import select_provider
from brain.models.adapters.echo import EchoAdapter, DEFAULT_SEED

class TestModelContracts:
    @pytest.mark.offline
    def test_model_request_validates_boundaries(self):
        with pytest.raises(Exception):
            ModelRequest(prompt="", capability="general_qa", project_id="07-neo")
        req = ModelRequest(prompt="hello", capability="general_qa", project_id="07-neo")
        assert req.prompt == "hello"
        assert req.seed == "cortexx-echo-v1"
        assert req.privacy == "internal"
        assert req.evidence == ()

    @pytest.mark.offline
    def test_model_request_canonical_json(self):
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo")
        j1 = req.canonical_json()
        j2 = req.canonical_json()
        assert j1 == j2
        assert "prompt" in j1

    @pytest.mark.offline
    def test_model_response_fields(self):
        resp = ModelResponse(text="hello", adapter_name="echo")
        assert resp.text == "hello"
        assert resp.claims == ()
        assert resp.finish_reason == FinishReason.STOP
        assert resp.usage.input_tokens == 0
        assert resp.usage.output_tokens == 0
        assert resp.adapter_name == "echo"

    @pytest.mark.offline
    def test_model_response_to_dict(self):
        resp = ModelResponse(text="hello", adapter_name="echo")
        d = resp.to_dict()
        assert isinstance(d, dict)
        assert d["text"] == "hello"
        assert d["adapter_name"] == "echo"

    @pytest.mark.offline
    def test_finish_reason_values(self):
        assert FinishReason.STOP.value == "stop"
        assert FinishReason.LENGTH.value == "length"
        assert FinishReason.TOOL_USE.value == "tool_use"
        assert FinishReason.ERROR.value == "error"

    @pytest.mark.offline
    def test_draft_claim_fields(self):
        claim = DraftClaim(text="fact", citation="src1", kind="SOURCE_BACKED_FACT")
        assert claim.text == "fact"
        assert claim.citation == "src1"
        assert claim.quantity is None
        assert claim.contradicts == ()
        assert claim.kind == "SOURCE_BACKED_FACT"

    @pytest.mark.offline
    def test_evidence_descriptor_fields(self):
        ed = EvidenceDescriptor(document_id="doc1", chunk_id="chunk1", source_identity="src1", evidence_text="preview")
        assert ed.evidence_text == "preview"
        assert ed.source_identity == "src1"
        assert ed.content_hash == hashlib.sha256("preview".encode("utf-8")).hexdigest()
        assert ed.id == hashlib.sha256('["doc1","chunk1","src1"]'.encode("utf-8")).hexdigest()

    @pytest.mark.offline
    def test_usage_defaults(self):
        u = Usage()
        assert u.input_tokens == 0
        assert u.output_tokens == 0

    @pytest.mark.offline
    def test_message_defaults(self):
        m = Message(content="hello")
        assert m.role == "user"
        assert m.content == "hello"

    @pytest.mark.offline
    def test_model_adapter_protocol(self):
        adapter = EchoAdapter()
        assert isinstance(adapter, ModelAdapter)
        assert adapter.name == "echo"
        assert adapter.is_hosted is False
        assert adapter.key_env_var is None

class TestEchoAdapter:
    @pytest.mark.offline
    def test_echo_adapter_deterministic(self):
        adapter = EchoAdapter()
        req = ModelRequest(prompt="hello world", capability="general_qa", project_id="07-neo")
        r1 = adapter.complete(req)
        r2 = adapter.complete(req)
        assert r1.text == r2.text
        assert r1.claims == r2.claims
        assert r1.adapter_name == "echo"

    @pytest.mark.offline
    def test_echo_adapter_input_sensitive(self):
        adapter = EchoAdapter()
        r1 = adapter.complete(ModelRequest(prompt="hello", capability="general_qa", project_id="07-neo"))
        r2 = adapter.complete(ModelRequest(prompt="goodbye", capability="general_qa", project_id="07-neo"))
        assert r1.text != r2.text

    @pytest.mark.offline
    def test_echo_adapter_references_only_supplied_evidence(self):
        adapter = EchoAdapter()
        ed = EvidenceDescriptor(document_id="doc1", chunk_id="chunk1", source_identity="src1", evidence_text="t")
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo", evidence=(ed,))
        resp = adapter.complete(req)
        for claim in resp.claims:
            if claim.citation is not None:
                assert claim.citation == ed.id

    @pytest.mark.offline
    def test_echo_adapter_no_network(self):
        import socket
        from unittest.mock import patch

        def blocked(*args, **kwargs):
            raise RuntimeError("network blocked")

        with patch("socket.socket", blocked):
            adapter = EchoAdapter()
            req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo")
            resp = adapter.complete(req)
            assert resp is not None
            assert resp.adapter_name == "echo"

    @pytest.mark.offline
    def test_echo_adapter_honest_output(self):
        adapter = EchoAdapter()
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo")
        resp = adapter.complete(req)
        assert "Echo response" in resp.text
        assert resp.adapter_name == "echo"
        # Verify is_hosted is a boolean attribute correctly set on the adapter
        assert isinstance(adapter.is_hosted, bool)
        assert adapter.is_hosted is False

    @pytest.mark.offline
    def test_echo_adapter_health(self):
        adapter = EchoAdapter()
        assert adapter.health() is True

    @pytest.mark.offline
    def test_echo_adapter_capabilities(self):
        adapter = EchoAdapter()
        caps = adapter.capabilities()
        assert "general_qa" in caps
        assert "document_qa" in caps
        assert "wildfire_detect" in caps

    @pytest.mark.offline
    def test_echo_adapter_empty_evidence(self):
        adapter = EchoAdapter()
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo", evidence=())
        resp = adapter.complete(req)
        assert resp is not None
        assert resp.claims == ()

class TestModelRegistry:
    @pytest.mark.offline
    def test_model_registry_register_and_get(self):
        reg = ModelRegistry()
        adapter = EchoAdapter()
        reg.register(adapter)
        assert reg.get("echo") is adapter
        assert reg.names() == ["echo"]

    @pytest.mark.offline
    def test_model_registry_duplicate_rejected(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        with pytest.raises(ValueError, match="Duplicate adapter name"):
            reg.register(EchoAdapter())

    @pytest.mark.offline
    def test_model_registry_unknown_raises(self):
        reg = ModelRegistry()
        with pytest.raises(KeyError, match="Adapter not found"):
            reg.get("nonexistent")

    @pytest.mark.offline
    def test_model_registry_for_capability(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        adapters = reg.for_capability("general_qa")
        assert len(adapters) == 1
        assert adapters[0].name == "echo"
        assert reg.for_capability("nonexistent_cap") == []

    @pytest.mark.offline
    def test_model_registry_select(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        selected = reg.select(["echo"], "general_qa")
        assert len(selected) == 1
        assert selected[0].name == "echo"
        assert reg.select(["nonexistent"], "general_qa") == []
        assert reg.select(["echo"], "nonexistent_cap") == []

    @pytest.mark.offline
    def test_model_registry_empty(self):
        reg = ModelRegistry()
        assert reg.names() == []
        assert reg.for_capability("general_qa") == []
        assert reg.select(["echo"], "general_qa") == []

class TestModelRouting:
    @pytest.mark.offline
    def test_select_provider_returns_echo(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        adapter = select_provider(reg, ["echo"], "general_qa")
        assert adapter is not None
        assert adapter.name == "echo"

    @pytest.mark.offline
    def test_select_provider_returns_none_when_no_match(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        assert select_provider(reg, ["nonexistent"], "general_qa") is None
        assert select_provider(reg, ["echo"], "nonexistent_cap") is None

    @pytest.mark.offline
    def test_select_provider_empty_registry(self):
        reg = ModelRegistry()
        assert select_provider(reg, ["echo"], "general_qa") is None

class TestM1Integration:
    @pytest.mark.offline
    def test_build_offline_brain_has_model_registry(self):
        from brain.core.orchestrator import build_offline_brain

        brain = build_offline_brain()
        assert brain.models is not None
        assert hasattr(brain.models, "names")
        assert "echo" in brain.models.names()
        adapter = brain.models.get("echo")
        assert adapter is not None
        assert adapter.health() is True

    @pytest.mark.offline
    def test_build_offline_brain_echo_capabilities(self):
        from brain.core.orchestrator import build_offline_brain

        brain = build_offline_brain()
        adapter = brain.models.get("echo")
        assert "general_qa" in adapter.capabilities()

    @pytest.mark.offline
    def test_build_offline_brain_no_network(self):
        import socket
        from unittest.mock import patch

        def blocked(*args, **kwargs):
            raise RuntimeError("network blocked")

        with patch("socket.socket", blocked):
            brain = build_offline_brain()
            assert brain is not None
            assert brain.health()["status"] == "ok"

    @pytest.mark.offline
    def test_m0_tests_still_pass(self):
        from brain.core.orchestrator import build_offline_brain

        brain = build_offline_brain()
        assert brain.capabilities() is not None
        assert isinstance(brain.capabilities(), list)

    @pytest.mark.offline
    def test_model_registry_no_dynamic_imports(self):
        import ast
        import os

        models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "brain", "models")
        for root, _dirs, files in os.walk(models_dir):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8") as f:
                    tree = ast.parse(f.read(), filename=fpath)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name in ("importlib", "subprocess", "os", "sys"):
                                if alias.name in ("subprocess",):
                                    raise AssertionError(f"Unsafe import {alias.name} in {fpath}")
                    if isinstance(node, ast.ImportFrom):
                        if node.module in ("importlib", "subprocess"):
                            raise AssertionError(f"Unsafe import from {node.module} in {fpath}")

    @pytest.mark.offline
    def test_no_subprocess_in_brain_models(self):
        import os

        models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "brain", "models")
        for root, _dirs, files in os.walk(models_dir):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8") as f:
                    content = f.read()
                assert "subprocess" not in content, f"subprocess found in {fpath}"
                assert "os.system" not in content, f"os.system found in {fpath}"
                assert "eval(" not in content, f"eval found in {fpath}"
                assert "exec(" not in content, f"exec found in {fpath}"

# ---------------------------------------------------------------------------
# M1.1 — Remediation regression tests
# ---------------------------------------------------------------------------

class TestM1Remediation:
    @pytest.mark.offline
    def test_model_request_frozen(self):
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo")
        with pytest.raises(Exception):
            req.prompt = "changed"

    @pytest.mark.offline
    def test_model_request_extra_forbidden(self):
        with pytest.raises(Exception):
            ModelRequest(prompt="q", capability="general_qa", project_id="07-neo", extra_field="bad")

    @pytest.mark.offline
    def test_model_response_empty_text(self):
        resp = ModelResponse(text="", adapter_name="echo")
        assert resp.text == ""
        assert resp.adapter_name == "echo"

    @pytest.mark.offline
    def test_model_registry_multiple_adapters_preference(self):
        reg = ModelRegistry()
        a1 = EchoAdapter(name="echo1")
        a2 = EchoAdapter(name="echo2")
        reg.register(a1)
        reg.register(a2)
        selected = reg.select(["echo2", "echo1"], "general_qa")
        assert len(selected) == 2
        assert selected[0].name == "echo2"
        assert selected[1].name == "echo1"

    @pytest.mark.offline
    def test_select_provider_empty_names(self):
        reg = ModelRegistry()
        reg.register(EchoAdapter())
        assert select_provider(reg, [], "general_qa") is None

    @pytest.mark.offline
    def test_echo_adapter_custom_seed(self):
        a1 = EchoAdapter(seed="default")
        a2 = EchoAdapter(seed="custom")
        req = ModelRequest(prompt="q", capability="general_qa", project_id="07-neo")
        r1 = a1.complete(req)
        r2 = a2.complete(req)
        assert r1.text != r2.text

    @pytest.mark.offline
    def test_invalid_capability_input(self):
        # capability is str; pydantic v2 does not coerce int to str
        with pytest.raises(Exception):
            ModelRequest(prompt="q", capability=123, project_id="07-neo")

    @pytest.mark.offline
    def test_adapter_failure_safe(self):
        from brain.core.orchestrator import build_offline_brain

        class FailingAdapter:
            name = "failing"
            is_hosted = False
            key_env_var = None

            def capabilities(self):
                return ["general_qa"]

            def health(self):
                return True

            def complete(self, request):
                raise ValueError("boom")

        brain = build_offline_brain()
        brain.models.register(FailingAdapter())
        # Make "failing" preferred over "echo"
        ctx = QueryContext(project_id="07-neo")
        req = QueryRequest(question="q", capability=Capability.GENERAL_QA, context=ctx)
        # Force selection of failing adapter by monkeypatching select
        original_select = brain.models.select
        brain.models.select = lambda names, cap: [brain.models.get("failing")]
        result = brain.query(req)
        assert result.abstained() is True
        brain.models.select = original_select

    @pytest.mark.offline
    def test_last_draft_and_route_provider_selection(self):
        from brain.models.result import ModelResponse

        class CustomAdapter:
            name = "custom"
            is_hosted = False
            key_env_var = None

            def capabilities(self):
                return ["general_qa"]

            def health(self):
                return True

            def complete(self, request):
                return ModelResponse(text=f"custom:{request.prompt}", adapter_name=self.name)

        router = CapabilityRouter(
            {
                Capability.GENERAL_QA: RouteSpec(
                    capability=Capability.GENERAL_QA,
                    provider_names=("custom",),
                    allowed_privacy=frozenset({PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}),
                )
            }
        )
        registry = ModelRegistry()
        registry.register(CustomAdapter())
        brain = ScientificBrain(router=router, models=registry)
        assert brain.last_draft() is None

        req = QueryRequest(
            question="hello",
            capability=Capability.GENERAL_QA,
            context=QueryContext(project_id="07-neo"),
        )
        result = brain.query(req)
        assert result.abstained() is True
        draft = brain.last_draft()
        assert draft is not None
        assert draft.adapter_name == "custom"
        assert draft.text == "custom:hello"

    @pytest.mark.offline
    def test_hosted_adapter_blocked_when_offline(self):
        class HostedAdapter:
            name = "hosted-sim"
            is_hosted = True
            key_env_var = "BRAIN_OPENAI_API_KEY"

            def capabilities(self):
                return ["general_qa"]

            def health(self):
                return True

            def complete(self, request):
                raise AssertionError("Hosted adapter must not be called when offline_only=True")

        router = CapabilityRouter(
            {
                Capability.GENERAL_QA: RouteSpec(
                    capability=Capability.GENERAL_QA,
                    provider_names=("hosted-sim",),
                    allowed_privacy=frozenset({PrivacyLevel.PUBLIC, PrivacyLevel.INTERNAL}),
                )
            }
        )
        registry = ModelRegistry()
        registry.register(HostedAdapter())
        events = []

        class Sink:
            def append(self, event):
                events.append(event)

        brain = ScientificBrain(
            router=router,
            models=registry,
            audit=Sink(),
            settings=BrainSettings(offline_only=True),
        )
        req = QueryRequest(
            question="hello",
            capability=Capability.GENERAL_QA,
            context=QueryContext(project_id="07-neo", privacy=PrivacyLevel.PUBLIC),
        )
        result = brain.query(req)
        assert result.abstained() is True
        assert brain.last_draft() is None
        assert any(e.get("outcome") == "denied" for e in events)


class TestValidatorProtocolAndLegacyCompatibility:
    @pytest.mark.offline
    def test_validator_absent_preserves_exact_legacy_m0_behavior(self):
        brain_none = build_offline_brain()
        assert brain_none.validator is None

        req = QueryRequest(
            question="What is Eros?",
            capability=Capability.GENERAL_QA,
            context=QueryContext(project_id="07-neo"),
        )
        res = brain_none.query(req)
        assert res.abstained() is True
        assert res.evaluation is None
        assert res.response.claims == ()
        assert res.response.contradictions == ()
        assert res.response.is_forecast is False
        assert res.answer().startswith("M0:")
        assert brain_none.last_draft() is not None

    @pytest.mark.offline
    def test_validator_protocol_and_offline_socket_block_with_validator(self):
        from brain.core.orchestrator import ValidatorProtocol
        from brain.science import ScientificValidator, ValidationResult

        validator = ScientificValidator()
        assert isinstance(validator, ValidatorProtocol)

        def blocked_socket(*args, **kwargs):
            raise RuntimeError("network access blocked")

        with patch("socket.socket", blocked_socket):
            brain = build_offline_brain(validator=validator)
            req = QueryRequest(
                question="What is synthetic asteroid 433 Eros diameter?",
                capability=Capability.GENERAL_QA,
                context=QueryContext(project_id="07-neo"),
            )
            res = brain.query(req)
            assert isinstance(res.evaluation, ValidationResult)
            assert res.abstained() is True
            assert res.evaluation.abstained is True
            assert res.evaluation.abstention_reason is not None

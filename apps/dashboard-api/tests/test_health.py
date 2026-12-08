from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app, create_app
from app.schemas.health import HealthResponse

client = TestClient(app)

LOCAL_ORIGIN = "http://localhost:5173"


def test_health_returns_ok_offline() -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "offline": True}


def test_health_offline_contract() -> None:
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["offline"] is True
    assert isinstance(body["offline"], bool)
    assert set(body.keys()) == {"status", "offline"}


def test_health_response_schema_is_explicit() -> None:
    schema = app.openapi()["components"]["schemas"]["HealthResponse"]
    assert schema["type"] == "object"
    assert set(schema["properties"].keys()) == {"status", "offline"}
    assert schema["properties"]["offline"]["type"] == "boolean"
    assert schema["properties"]["offline"]["default"] is True
    # response_model is explicit
    assert app.openapi()["paths"]["/api/v1/health"]["get"]["responses"]["200"]
    assert HealthResponse(status="ok", offline=True).model_dump() == {"status": "ok", "offline": True}


def test_health_content_type_is_json() -> None:
    resp = client.get("/api/v1/health")
    assert resp.headers["content-type"].startswith("application/json")


def test_openapi_schema_available() -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert schema["info"]["title"] == "CORTEXX Dashboard API"
    assert "/api/v1/health" in schema["paths"]


def test_docs_available() -> None:
    assert client.get("/docs").status_code == 200


def test_safe_error_envelope_for_unknown_route() -> None:
    resp = client.get("/api/v1/__nope__")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert set(body["error"].keys()) == {"code", "message", "retryable"}


def test_cors_allows_local_origin() -> None:
    resp = client.get("/api/v1/health", headers={"Origin": LOCAL_ORIGIN})
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == LOCAL_ORIGIN
    # credentials disabled (no actual M1 requirement)
    assert resp.headers.get("access-control-allow-credentials") != "true"


def test_cors_rejects_non_local_origin() -> None:
    resp = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert resp.status_code == 200  # endpoint still serves; CORS header withheld
    assert resp.headers.get("access-control-allow-origin") is None


def test_cors_no_wildcard_methods_or_origin() -> None:
    pre = client.options(
        "/api/v1/health",
        headers={"Origin": LOCAL_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    allow_methods = pre.headers.get("access-control-allow-methods", "")
    assert "*" not in allow_methods
    assert allow_methods.upper().find("GET") >= 0 or pre.status_code in (200, 204, 405)
    assert pre.headers.get("access-control-allow-origin") != "*"


def test_safe_generic_500_response() -> None:
    probe = create_app()

    @probe.get("/_boom")
    def _boom() -> dict[str, str]:
        raise RuntimeError("secret-internal-detail-XYZ")

    c = TestClient(probe, raise_server_exceptions=False)
    resp = c.get("/_boom")
    assert resp.status_code == 500
    assert resp.json() == {"error": {"code": "internal_error", "message": "Internal server error", "retryable": False}}
    assert "secret-internal-detail-XYZ" not in resp.text
    assert "Traceback" not in resp.text

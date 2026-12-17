"""Offline tests for the FastAPI backend surface."""

from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from neo_api.backend.app import app  # noqa: E402
from neo_api.models.cad import CADResponse  # noqa: E402
from neo_api.models.sbdb import SBDBResponse  # noqa: E402

client = TestClient(app)


@pytest.mark.offline
class TestBackend:
    def test_health_does_not_claim_upstream_is_live(self):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json()["upstream"] == "not_checked"

    def test_sources_lists_jpl_documentation(self):
        response = client.get("/api/v1/sources")
        assert response.status_code == 200
        assert {item["id"] for item in response.json()} == {"jpl-sbdb", "jpl-cad"}

    def test_object_endpoint_uses_sbdb_client(self):
        parsed = SBDBResponse(signature={"version": "test"})
        with patch("neo_api.backend.app.SBDBClient") as mock_client:
            instance = MagicMock()
            instance.__enter__.return_value = instance
            instance.query.return_value = parsed
            mock_client.return_value = instance
            response = client.get("/api/v1/objects/433")
        assert response.status_code == 200
        request = instance.query.call_args.args[0]
        assert request.sstr == "433" and request.phys_par and request.ca

    def test_approaches_endpoint_forwards_pagination(self):
        parsed = CADResponse(count=0)
        with patch("neo_api.backend.app.CADClient") as mock_client:
            instance = MagicMock()
            instance.__enter__.return_value = instance
            instance.query.return_value = parsed
            mock_client.return_value = instance
            response = client.get("/api/v1/approaches?limit=20&limit-from=21")
        assert response.status_code == 200
        request = instance.query.call_args.args[0]
        assert request.body == "Earth"
        assert request.limit == 20 and request.limit_from == 21

    def test_approaches_rejects_invalid_pagination(self):
        response = client.get("/api/v1/approaches?limit=20&limit-from=0")
        assert response.status_code == 422

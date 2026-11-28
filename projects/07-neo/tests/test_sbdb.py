"""Unit tests for SBDB client."""

import pytest
from unittest.mock import patch, MagicMock
import httpx

from neo_api.client.sbdb_client import SBDBClient
from neo_api.client.exceptions import NEOAPIHTTPError, NEOAPIError
from neo_api.models.sbdb import SBDBResponse, SBDBRequest


@pytest.mark.offline
class TestSBDBClient:
    """Test SBDB client operations."""

    def test_query_success(self, sbdb_sample_response):
        client = SBDBClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = sbdb_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response):
            res = client.query("433")
            assert isinstance(res, SBDBResponse)
            assert res.object is not None
            assert res.object.name == "Eros"
            assert res.request_params == {"sstr": "433"}

    def test_get_with_physical(self, sbdb_sample_response):
        client = SBDBClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = sbdb_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            res = client.get_with_physical("433")
            assert res.object.phys_par is not None
            assert res.object.phys_par.diam == 16.8
            mock_req.assert_called_once()
            _, kwargs = mock_req.call_args
            assert kwargs["params"]["phys-par"] == "1"

    def test_query_by_name(self, sbdb_sample_response):
        client = SBDBClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = sbdb_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response):
            res = client.query_by_name("Eros")
            assert res.object.fullname == "433 Eros"

    def test_sbdb_400_error(self, sbdb_error_response):
        client = SBDBClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 400
        mock_response.json.return_value = sbdb_error_response
        mock_response.text = "Object not found"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIHTTPError) as exc_info:
                client.query("nonexistent")
            assert exc_info.value.status_code == 400

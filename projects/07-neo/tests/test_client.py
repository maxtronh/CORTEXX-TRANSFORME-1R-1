"""Tests for BaseClient retries, errors, and provenance."""

import json
import pytest
from pydantic import ValidationError
from unittest.mock import patch, MagicMock
import httpx

from neo_api.client.base_client import BaseClient
from neo_api.client.cad_client import CADClient
from neo_api.client.sbdb_client import SBDBClient
from neo_api.client.exceptions import (
    NEOAPIError,
    NEOAPIHTTPError,
    NEOAPIParseError,
    NEOAPIRateLimitError,
    NEOAPITimeoutError,
)
from neo_api.models.sbdb import SBDBResponse


@pytest.mark.offline
class TestBaseClient:
    """Test BaseClient core mechanisms."""

    def test_client_context_manager(self):
        with BaseClient("https://ssd-api.jpl.nasa.gov/") as client:
            assert client.base_url == "https://ssd-api.jpl.nasa.gov/"
        assert client._client.is_closed

    def test_timeout_retry(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=1, backoff_factor=0.01)
        with patch.object(client._client, "request", side_effect=httpx.TimeoutException("Connection timed out")):
            with pytest.raises(NEOAPITimeoutError) as exc_info:
                client.get("sbdb.api")
            assert "timeout" in str(exc_info.value).lower()

    def test_rate_limit_429(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "10"}
        mock_response.text = "Too many requests"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIRateLimitError) as exc_info:
                client.get("sbdb.api")
            assert exc_info.value.retry_after == 10.0

    def test_server_error_500(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 503
        mock_response.text = "Service Unavailable"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIHTTPError) as exc_info:
                client.get("sbdb.api")
            assert exc_info.value.status_code == 503


@pytest.mark.offline
class TestClientResponseHandling:
    """Regression tests for response gating, parse failures, and exception chaining."""

    def test_sbdb_300_multiple_choices_preserved(self):
        client = SBDBClient()
        assert client.ALLOW_300_MULTIPLE_CHOICES is True
        choices = [{"sstr": "Eros", "des": "433"}]
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 300
        mock_response.json.return_value = choices
        mock_response.text = json.dumps(choices)

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            result = client.get("sbdb.api")
        assert result == choices
        assert mock_req.call_count == 1

    def test_non_sbdb_300_rejected(self):
        client = CADClient()
        assert client.ALLOW_300_MULTIPLE_CHOICES is False
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 300
        mock_response.json.return_value = [{"des": "433"}]
        mock_response.text = "Multiple choices"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            with pytest.raises(NEOAPIHTTPError) as exc_info:
                client.get("cad.api")
        assert exc_info.value.status_code == 300
        assert mock_req.call_count == 1

    def test_parse_error_not_retried_or_rewrapped(self):
        client = SBDBClient(max_retries=2, backoff_factor=0.01)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "signature": {"version": "1.3"},
            "object": {"spkid": ["not", "a", "string"]},
        }
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            with pytest.raises(NEOAPIParseError) as exc_info:
                client.get("sbdb.api", response_model=SBDBResponse)
            assert mock_req.call_count == 1
        assert isinstance(exc_info.value.__cause__, ValidationError)

    def test_invalid_success_json_is_reported_without_retry(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=2)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("invalid JSON")
        mock_response.text = "{invalid"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            with pytest.raises(NEOAPIParseError, match="not valid JSON") as exc_info:
                client.get_model("sbdb.api", response_model=SBDBResponse)

        assert exc_info.value.raw_data == "{invalid"
        assert isinstance(exc_info.value.__cause__, ValueError)
        mock_req.assert_called_once()

    def test_request_error_is_retried_then_raises(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=1, backoff_factor=0.01)

        with patch.object(
            client._client, "request", side_effect=httpx.TooManyRedirects("too many redirects")
        ) as mock_req:
            with pytest.raises(NEOAPIError, match="Request error") as exc_info:
                client.get("sbdb.api")

        assert mock_req.call_count == 2
        assert exc_info.value.details["attempt"] == 2

    def test_unexpected_error_preserves_cause(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        root_cause = ValueError("root cause")
        unexpected = RuntimeError("unexpected transport failure")
        unexpected.__cause__ = root_cause

        with patch.object(client._client, "request", side_effect=unexpected):
            with pytest.raises(RuntimeError) as exc_info:
                client.get("sbdb.api")
        assert exc_info.value is unexpected
        assert exc_info.value.__cause__ is root_cause

    def test_non_200_2xx_success_with_malformed_json(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 204
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
        mock_response.text = ""

        with patch.object(client._client, "request", return_value=mock_response):
            assert client.get("sbdb.api") is None

    @pytest.mark.parametrize("header", [None, "not-a-number"])
    def test_malformed_retry_after_is_ignored(self, header):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": header}
        mock_response.text = "Too many requests"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIRateLimitError) as exc_info:
                client.get("sbdb.api")
        assert exc_info.value.retry_after is None

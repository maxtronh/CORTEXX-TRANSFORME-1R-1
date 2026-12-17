"""Tests for BaseClient retries, errors, and provenance."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from neo_api.client.base_client import BaseClient
from neo_api.client.exceptions import (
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

    def test_rate_limit_retries_after_server_delay(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=1)
        rate_limited = MagicMock(spec=httpx.Response)
        rate_limited.status_code = 429
        rate_limited.headers = {"Retry-After": "2"}
        rate_limited.text = "Too many requests"
        success = MagicMock(spec=httpx.Response)
        success.status_code = 200
        success.json.return_value = {"ok": True}
        success.text = '{"ok": true}'

        with patch.object(client._client, "request", side_effect=[rate_limited, success]) as mock_req:
            with patch("neo_api.client.base_client.time.sleep") as mock_sleep:
                assert client.get("sbdb.api") == {"ok": True}

        assert mock_req.call_count == 2
        mock_sleep.assert_called_once_with(2.0)

    def test_rate_limit_does_not_retry_beyond_wait_policy(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=2)
        response = MagicMock(spec=httpx.Response)
        response.status_code = 429
        response.headers = {"Retry-After": "120"}
        response.text = "Too many requests"

        with patch.object(client._client, "request", return_value=response) as mock_req:
            with patch("neo_api.client.base_client.time.sleep") as mock_sleep:
                with pytest.raises(NEOAPIRateLimitError) as exc_info:
                    client.get("sbdb.api")

        assert exc_info.value.retry_after == 120.0
        mock_req.assert_called_once()
        mock_sleep.assert_not_called()

    def test_server_error_500(self):
        client = BaseClient("https://ssd-api.jpl.nasa.gov/", max_retries=0)
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 503
        mock_response.text = "Service Unavailable"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIHTTPError) as exc_info:
                client.get("sbdb.api")
            assert exc_info.value.status_code == 503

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
        mock_req.assert_called_once()

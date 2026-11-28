"""Tests for BaseClient retries, errors, and provenance."""

import pytest
from unittest.mock import patch, MagicMock
import httpx

from neo_api.client.base_client import BaseClient
from neo_api.client.exceptions import (
    NEOAPIError,
    NEOAPIHTTPError,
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

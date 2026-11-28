"""HTTP connector for fetching data from REST APIs.

Uses httpx with bounded retries, timeouts, and proper error handling.
Designed for offline testing - network calls can be mocked via respx or
unittest.mock.
"""

from typing import Any, Callable
import httpx
import time
from urllib.parse import urljoin

from ..exceptions import (
    DataIngestionError,
    DataFetchError,
    DataTimeoutError,
    DataRateLimitError,
)
from .base_connector import BaseConnector


class HTTPConnector(BaseConnector):
    """HTTP connector for fetching data from REST APIs."""

    DEFAULT_TIMEOUT = 30.0
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_BACKOFF_FACTOR = 1.5

    def __init__(
        self,
        source_name: str,
        base_url: str,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
        user_agent: str = "CORTEXX-TRANSFORMERS/1.0",
        config: dict | None = None,
    ):
        super().__init__(
            source_name=source_name,
            source_type="http",
            config=config,
        )
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.user_agent = user_agent
        self._client: httpx.Client | None = None

    @property
    def client(self) -> httpx.Client:
        """Lazy-create the httpx client."""
        if self._client is None:
            self._client = httpx.Client(
                timeout=httpx.Timeout(self.timeout),
                headers={"User-Agent": self.user_agent, "Accept": "application/json"},
                follow_redirects=True,
            )
        return self._client

    def fetch(
        self,
        params: dict[str, Any] | None = None,
        endpoint: str | None = None,
    ) -> dict[str, Any]:
        """Fetch data from the HTTP API.

        Args:
            params: Query parameters for the request.
            endpoint: Optional API endpoint path. If not provided, uses base URL.

        Returns:
            Parsed JSON response as a dictionary.
        """
        url = self._build_url(endpoint) if endpoint else self.base_url
        return self._fetch_with_retry(url, params, self._handle_response)

    def fetch_text(
        self,
        params: dict[str, Any] | None = None,
        endpoint: str | None = None,
        accept: str = "text/csv",
    ) -> str:
        """Fetch a text response from the HTTP API.

        Uses the same timeout, retry, backoff, and status-code handling as
        :meth:`fetch`, but returns the raw response body and sends the given
        ``Accept`` header. This is the retrieval path for CSV endpoints such
        as NASA FIRMS.

        Args:
            params: Query parameters for the request.
            endpoint: Optional API endpoint path. If not provided, uses base URL.
            accept: Value for the ``Accept`` request header.

        Returns:
            Raw response body as text.
        """
        url = self._build_url(endpoint) if endpoint else self.base_url
        return self._fetch_with_retry(
            url,
            params,
            self._handle_text_response,
            headers={"Accept": accept},
        )

    def _fetch_with_retry(
        self,
        url: str,
        params: dict[str, Any] | None,
        handler: Callable[[httpx.Response], Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Run a request with the connector's retry and error policy."""
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.get(url, params=params, headers=headers)
                return handler(response)
            except httpx.TimeoutException as e:
                self.record_fetch(success=False, error=f"Timeout: {e}")
                raise DataTimeoutError(
                    f"Request timeout after {self.timeout}s",
                    timeout=self.timeout,
                    details={"attempt": attempt + 1, "url": url},
                )
            except httpx.NetworkError as e:
                self.record_fetch(success=False, error=f"Network error: {e}")
                raise DataFetchError(
                    f"Network error: {e}",
                    details={"attempt": attempt + 1, "url": url, "error_type": type(e).__name__},
                )
            except DataRateLimitError:
                self.record_fetch(success=False, error="Rate limit exceeded")
                raise
            except DataFetchError as e:
                if e.status_code and e.status_code >= 500 and attempt < self.max_retries:
                    pass
                else:
                    self.record_fetch(success=False, error=str(e))
                    raise
            except Exception as e:
                self.record_fetch(success=False, error=f"Unexpected error: {e}")
                raise DataIngestionError(
                    f"Unexpected error: {e}",
                    details={"attempt": attempt + 1, "url": url, "error_type": type(e).__name__},
                )

            if attempt < self.max_retries:
                wait_time = self.backoff_factor ** attempt
                time.sleep(wait_time)

        self.record_fetch(success=False, error="Max retries exceeded")
        raise DataIngestionError(
            "Max retries exceeded",
            details={"max_retries": self.max_retries, "url": url},
        )

    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        return urljoin(self.base_url, endpoint.lstrip("/"))

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        """Handle HTTP response and parse JSON."""
        try:
            data = response.json()
        except Exception as e:
            self.record_fetch(success=False, error=f"Parse error: {e}")
            raise DataFetchError(
                f"Failed to parse JSON response: {e}",
                status_code=response.status_code,
                response_text=response.text,
                details={"status_code": response.status_code},
            )

        if response.status_code == 200:
            self.record_fetch(success=True)
            return data if isinstance(data, dict) else {"data": data}

        elif response.status_code == 429:
            retry_after = None
            try:
                retry_after = float(response.headers.get("Retry-After", "0"))
            except Exception:
                pass
            self.record_fetch(success=False, error="Rate limit exceeded")
            raise DataRateLimitError(
                "Rate limit exceeded",
                retry_after=retry_after,
                details={"status_code": 429},
            )

        elif response.status_code >= 500:
            self.record_fetch(success=False, error=f"Server error {response.status_code}")
            raise DataFetchError(
                f"Server error ({response.status_code})",
                status_code=response.status_code,
                response_text=response.text,
                details={"status_code": response.status_code},
            )

        elif response.status_code == 400:
            error_msg = "Bad request"
            try:
                err_data = response.json()
                if isinstance(err_data, dict) and "error" in err_data:
                    error_msg = err_data["error"]
            except Exception:
                error_msg = response.text or "Bad request"
            self.record_fetch(success=False, error=error_msg)
            raise DataFetchError(
                f"API error (400): {error_msg}",
                status_code=400,
                response_text=response.text,
                details={"status_code": 400},
            )

        else:
            self.record_fetch(success=False, error=f"HTTP error {response.status_code}")
            raise DataFetchError(
                f"HTTP error ({response.status_code})",
                status_code=response.status_code,
                response_text=response.text,
                details={"status_code": response.status_code},
            )

    def _handle_text_response(self, response: httpx.Response) -> str:
        """Handle an HTTP response that is expected to contain text."""
        if response.status_code == 200:
            self.record_fetch(success=True)
            return response.text

        if response.status_code == 429:
            retry_after = None
            try:
                retry_after = float(response.headers.get("Retry-After", "0"))
            except (TypeError, ValueError):
                pass
            self.record_fetch(success=False, error="Rate limit exceeded")
            raise DataRateLimitError(
                "Rate limit exceeded",
                retry_after=retry_after,
                details={"status_code": 429},
            )

        if response.status_code >= 500:
            self.record_fetch(success=False, error=f"Server error {response.status_code}")
            raise DataFetchError(
                f"Server error ({response.status_code})",
                status_code=response.status_code,
                response_text=response.text,
                details={"status_code": response.status_code},
            )

        if response.status_code == 400:
            error_msg = response.text.strip() or "Bad request"
            self.record_fetch(success=False, error=error_msg)
            raise DataFetchError(
                f"API error (400): {error_msg}",
                status_code=400,
                response_text=response.text,
                details={"status_code": 400},
            )

        self.record_fetch(success=False, error=f"HTTP error {response.status_code}")
        raise DataFetchError(
            f"HTTP error ({response.status_code})",
            status_code=response.status_code,
            response_text=response.text,
            details={"status_code": response.status_code},
        )

    def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            self._client.close()
            self._client = None
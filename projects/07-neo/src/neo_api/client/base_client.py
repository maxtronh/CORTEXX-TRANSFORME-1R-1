"""Base HTTP client for NEO Analytics API with timeouts, retries, and provenance tracking."""

import time
from typing import Any, Generic, Optional, TypeVar
from urllib.parse import urljoin

import httpx
from pydantic import BaseModel, ValidationError

from .exceptions import (
    NEOAPIError,
    NEOAPIHTTPError,
    NEOAPIParseError,
    NEOAPIRateLimitError,
    NEOAPITimeoutError,
)

T = TypeVar("T", bound=BaseModel)


class BaseClient(Generic[T]):
    """Base client for JPL SSD/CNEOS APIs with bounded retries and provenance."""

    DEFAULT_TIMEOUT = 30.0
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_BACKOFF_FACTOR = 1.5
    ALLOW_300_MULTIPLE_CHOICES = False

    def __init__(
        self,
        base_url: str,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
        user_agent: str = "NEO-Analytics/1.0 (CORTEXX-TRANSFORMERS)",
    ):
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.user_agent = user_agent

        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout),
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            follow_redirects=True,
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        """Close the HTTP client."""
        self._client.close()

    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        return urljoin(self.base_url, endpoint.lstrip("/"))

    def _handle_response(
        self,
        response: httpx.Response,
        response_model: Optional[type[T]] = None,
    ) -> Any:
        """Handle HTTP response and parse into model or dict."""
        api_version = "unknown"
        data = None
        try:
            data = response.json()
            if isinstance(data, dict) and "signature" in data:
                sig = data.get("signature", {})
                if isinstance(sig, dict):
                    api_version = sig.get("version", "unknown")
        except ValueError as e:
            if response.status_code in (200, 300):
                raise NEOAPIParseError(
                    f"API response is not valid JSON: {e}",
                    raw_data=response.text,
                    details={"status_code": response.status_code},
                ) from e
            data = None

        if 200 <= response.status_code < 300:
            if response_model:
                try:
                    return response_model.model_validate(data)
                except ValidationError as e:
                    raise NEOAPIParseError(
                        f"Failed to parse API response: {e}",
                        raw_data=response.text,
                        details={"status_code": response.status_code, "api_version": api_version},
                    ) from e
            return data
        elif response.status_code == 300:
            if not self.ALLOW_300_MULTIPLE_CHOICES:
                raise NEOAPIHTTPError(
                    f"HTTP error ({response.status_code})",
                    status_code=response.status_code,
                    response_text=response.text,
                    details={"api_version": api_version},
                )
            if response_model:
                try:
                    return response_model.model_validate(data)
                except ValidationError as e:
                    raise NEOAPIParseError(
                        f"Failed to parse multiple choices response: {e}",
                        raw_data=response.text,
                        details={"status_code": response.status_code, "api_version": api_version},
                    ) from e
            return data
        elif response.status_code == 400:
            error_msg = "Bad request"
            if isinstance(data, dict) and "error" in data:
                error_msg = str(data["error"])
            elif response.text:
                error_msg = str(response.text)
            raise NEOAPIHTTPError(
                f"API error (400): {error_msg}",
                status_code=400,
                response_text=response.text,
                details={"api_version": api_version},
            )
        elif response.status_code == 429:
            retry_after = None
            try:
                retry_after = float(response.headers.get("Retry-After", "0"))
            except (TypeError, ValueError):
                pass
            raise NEOAPIRateLimitError(
                "Rate limit exceeded",
                retry_after=retry_after,
                details={"api_version": api_version},
            )
        elif response.status_code >= 500:
            raise NEOAPIHTTPError(
                f"Server error ({response.status_code})",
                status_code=response.status_code,
                response_text=response.text,
                details={"api_version": api_version},
            )
        else:
            raise NEOAPIHTTPError(
                f"HTTP error ({response.status_code})",
                status_code=response.status_code,
                response_text=response.text,
                details={"api_version": api_version},
            )

    def _request_with_retry(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        response_model: type[T] | None = None,
    ) -> Any:
        """Execute HTTP request with bounded retries."""
        url = self._build_url(endpoint)
        last_exception: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.request(
                    method=method,
                    url=url,
                    params=params,
                )
                return self._handle_response(response, response_model)
            except httpx.TimeoutException as e:
                last_exception = NEOAPITimeoutError(
                    f"Request timeout after {self.timeout}s",
                    timeout=self.timeout,
                    details={"attempt": attempt + 1, "url": url},
                )
            except httpx.NetworkError as e:
                last_exception = NEOAPIError(
                    f"Network error: {e}",
                    details={"attempt": attempt + 1, "url": url, "error_type": type(e).__name__},
                )
            except httpx.RequestError as e:
                last_exception = NEOAPIError(
                    f"Request error: {e}",
                    details={"attempt": attempt + 1, "url": url, "error_type": type(e).__name__},
                )
            except NEOAPIParseError:
                raise
            except NEOAPIRateLimitError:
                raise
            except NEOAPIHTTPError as e:
                if e.status_code >= 500 and attempt < self.max_retries:
                    last_exception = e
                else:
                    raise

            if attempt < self.max_retries:
                wait_time = self.backoff_factor ** attempt
                time.sleep(wait_time)

        if last_exception:
            raise last_exception
        raise NEOAPIError("Max retries exceeded", details={"max_retries": self.max_retries})

    def get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        response_model: type[T] | None = None,
    ) -> Any:
        """GET request with retries."""
        return self._request_with_retry("GET", endpoint, params, response_model)

    def get_model(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        response_model: type[T] | None = None,
    ) -> T:
        """GET request returning typed model."""
        result = self.get(endpoint, params, response_model)
        if isinstance(result, BaseModel):
            return result  # type: ignore[return-value]
        raise NEOAPIParseError("Expected model response but got dict")

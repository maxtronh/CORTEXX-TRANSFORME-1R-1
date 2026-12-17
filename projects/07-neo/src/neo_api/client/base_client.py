"""Base HTTP client for NEO Analytics API with timeouts, retries, and provenance tracking."""

import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from types import TracebackType
from typing import Any, Generic, Self, TypeVar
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
    MAX_RETRY_AFTER = 60.0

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

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        return urljoin(self.base_url, endpoint.lstrip("/"))

    def _handle_response(
        self,
        response: httpx.Response,
        response_model: type[T] | None = None,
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

        if response.status_code == 200:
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
                error_msg = data["error"]
            elif response.text:
                error_msg = response.text
            raise NEOAPIHTTPError(
                f"API error (400): {error_msg}",
                status_code=400,
                response_text=response.text,
                details={"api_version": api_version},
            )
        elif response.status_code == 429:
            retry_after = None
            retry_after_header = response.headers.get("Retry-After")
            if retry_after_header:
                try:
                    retry_after = max(0.0, float(retry_after_header))
                except (TypeError, ValueError):
                    try:
                        retry_at = parsedate_to_datetime(retry_after_header)
                        if retry_at.tzinfo is None:
                            retry_at = retry_at.replace(tzinfo=UTC)
                        retry_after = max(0.0, (retry_at - datetime.now(UTC)).total_seconds())
                    except (TypeError, ValueError, OverflowError):
                        retry_after = None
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
            except httpx.TimeoutException:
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
            except NEOAPIRateLimitError as e:
                if attempt >= self.max_retries:
                    raise
                if e.retry_after is not None and e.retry_after > self.MAX_RETRY_AFTER:
                    raise
                last_exception = e
            except NEOAPIParseError:
                raise
            except NEOAPIHTTPError as e:
                if e.status_code >= 500 and attempt < self.max_retries:
                    last_exception = e
                else:
                    raise
            except httpx.RequestError as e:
                last_exception = NEOAPIError(
                    f"Request error: {e}",
                    details={"attempt": attempt + 1, "url": url, "error_type": type(e).__name__},
                )

            if attempt < self.max_retries:
                if isinstance(last_exception, NEOAPIRateLimitError) and last_exception.retry_after is not None:
                    wait_time = last_exception.retry_after
                else:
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

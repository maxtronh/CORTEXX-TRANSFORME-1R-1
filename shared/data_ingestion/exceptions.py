"""Custom exceptions for the shared data ingestion package."""

from typing import Any, Optional


class DataIngestionError(Exception):
    """Base exception for all data ingestion errors."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DataSourceError(DataIngestionError):
    """Raised when a data source cannot be reached or is misconfigured."""

    def __init__(self, message: str, source: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.source = source


class DataFetchError(DataIngestionError):
    """Raised when an HTTP request or file read fails."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        response_text: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)
        self.status_code = status_code
        self.response_text = response_text


class DataValidationError(DataIngestionError):
    """Raised when validation of retrieved data fails."""

    def __init__(self, message: str, field: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.field = field


class DataParseError(DataIngestionError):
    """Raised when parsing retrieved data fails."""

    def __init__(
        self,
        message: str,
        raw_data: str | bytes | None = None,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)
        self.raw_data = raw_data


class DataTimeoutError(DataIngestionError):
    """Raised when a request times out."""

    def __init__(self, message: str, timeout: float | None = None, details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.timeout = timeout


class DataRateLimitError(DataIngestionError):
    """Raised when a rate limit is exceeded (HTTP 429)."""

    def __init__(self, message: str, retry_after: float | None = None, details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.retry_after = retry_after


class DataConfigError(DataIngestionError):
    """Raised when configuration is invalid or missing."""

    def __init__(self, message: str, key: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.key = key
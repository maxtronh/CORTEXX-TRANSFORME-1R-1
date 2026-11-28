"""Base connector class for data source adapters.

Defines the interface that all data source connectors must implement.
Connectors are responsible for fetching raw data from a source and returning
it as a dictionary. They do not perform validation or parsing - that is the
responsibility of the validation engine.
"""

from abc import ABC, abstractmethod
from typing import Any
from datetime import datetime, timezone


class BaseConnector(ABC):
    """Abstract base class for data source connectors.

    Each connector is responsible for fetching raw data from a specific source
    type. Connectors must not perform validation or transformation - they only
    fetch raw data and return it as-is.
    """

    def __init__(self, source_name: str, source_type: str, config: dict | None = None):
        self.source_name = source_name
        self.source_type = source_type
        self.config = config or {}
        self.last_fetch_time: datetime | None = None
        self.last_fetch_error: str | None = None

    @abstractmethod
    def fetch(self, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Fetch data from the source.

        Args:
            params: Optional query parameters for the source.

        Returns:
            Raw data as a dictionary.

        Raises:
            DataSourceError: If the source cannot be reached.
            DataFetchError: If the request fails.
            DataTimeoutError: If the request times out.
        """
        raise NotImplementedError

    def record_fetch(self, success: bool = True, error: str | None = None) -> None:
        """Record fetch metadata."""
        self.last_fetch_time = datetime.now(timezone.utc)
        self.last_fetch_error = error if not success else None

    def is_healthy(self) -> bool:
        """Return True if the last fetch was successful."""
        return self.last_fetch_error is None
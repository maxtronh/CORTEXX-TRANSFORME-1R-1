"""SBDB API Client for JPL Small-Body Database."""

from typing import Any, Optional

from .base_client import BaseClient
from ..models.sbdb import SBDBObject, SBDBRequest, SBDBResponse


class SBDBClient(BaseClient[SBDBResponse]):
    """Client for JPL Small-Body Database (SBDB) API."""

    ALLOW_300_MULTIPLE_CHOICES = True
    DEFAULT_BASE_URL = "https://ssd-api.jpl.nasa.gov/"
    ENDPOINT = "sbdb.api"

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = BaseClient.DEFAULT_TIMEOUT,
        max_retries: int = BaseClient.DEFAULT_MAX_RETRIES,
        backoff_factor: float = BaseClient.DEFAULT_BACKOFF_FACTOR,
        user_agent: str = "NEO-Analytics/1.0 (CORTEXX-TRANSFORMERS)",
    ):
        super().__init__(
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            backoff_factor=backoff_factor,
            user_agent=user_agent,
        )

    def query(self, request: SBDBRequest | dict[str, Any] | str) -> SBDBResponse:
        """Query SBDB with request parameters or object search string."""
        if isinstance(request, str):
            req = SBDBRequest(sstr=request)
            params = req.to_query_params()
        elif isinstance(request, dict):
            params = request
        else:
            params = request.to_query_params()

        response = self.get_model(self.ENDPOINT, params=params, response_model=SBDBResponse)
        response.request_params = params
        return response

    def get_object(self, sstr: str, **kwargs: Any) -> Optional[SBDBObject]:
        """Get object by designation, SPK-ID, or name."""
        req = SBDBRequest(sstr=sstr, **kwargs)
        res = self.query(req)
        return res.object

    def get_with_physical(self, sstr: str) -> SBDBResponse:
        """Query SBDB including physical parameters."""
        req = SBDBRequest(sstr=sstr, phys_par=True)
        return self.query(req)

    def query_by_name(self, name: str) -> SBDBResponse:
        """Query SBDB by name."""
        req = SBDBRequest(sstr=name)
        return self.query(req)

    def get_with_sentry(self, sstr: str) -> SBDBResponse:
        """Query SBDB including Sentry impact risk data."""
        req = SBDBRequest(sstr=sstr, sentry=True, phys_par=True)
        return self.query(req)

    def get_with_close_approaches(self, sstr: str) -> SBDBResponse:
        """Query SBDB including close approach data."""
        req = SBDBRequest(sstr=sstr, ca=True, phys_par=True)
        return self.query(req)

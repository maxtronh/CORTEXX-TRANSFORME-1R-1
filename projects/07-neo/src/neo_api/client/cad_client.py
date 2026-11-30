"""CAD API Client for JPL Close Approach Data."""

from typing import Any, Optional

from .base_client import BaseClient
from ..models.cad import CADRequest, CADResponse


class CADClient(BaseClient[CADResponse]):
    """Client for JPL Close Approach Data (CAD) API."""

    DEFAULT_BASE_URL = "https://ssd-api.jpl.nasa.gov/"
    ENDPOINT = "cad.api"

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

    def query(self, request: CADRequest | dict[str, Any]) -> CADResponse:
        """Query CAD with request parameters."""
        if isinstance(request, dict):
            params = CADRequest.model_validate(request).to_query_params()
        else:
            params = request.to_query_params()

        response = self.get_model(self.ENDPOINT, params=params, response_model=CADResponse)
        response.request_params = params
        return response

    def get_earth_approaches(
        self,
        date_min: Optional[str] = None,
        date_max: Optional[str] = None,
        dist_max: Optional[str] = None,
        **kwargs: Any,
    ) -> CADResponse:
        """Query close approaches to Earth."""
        req = CADRequest(
            body="Earth",
            date_min=date_min,
            date_max=date_max,
            dist_max=dist_max,
            **kwargs,
        )
        return self.query(req)

    def get_object_approaches(
        self,
        des: str,
        date_min: Optional[str] = None,
        date_max: Optional[str] = None,
        dist_max: Optional[str] = None,
        **kwargs: Any,
    ) -> CADResponse:
        """Query close approaches for a specific object."""
        req = CADRequest(
            des=des,
            date_min=date_min,
            date_max=date_max,
            dist_max=dist_max,
            **kwargs,
        )
        return self.query(req)

    def get_neo_approaches(
        self,
        date_min: Optional[str] = None,
        date_max: Optional[str] = None,
        dist_max: Optional[str] = None,
        **kwargs: Any,
    ) -> CADResponse:
        """Query close approaches for Near-Earth Objects."""
        req = CADRequest(
            neo=True,
            date_min=date_min,
            date_max=date_max,
            dist_max=dist_max,
            **kwargs,
        )
        return self.query(req)

    def get_pha_approaches(
        self,
        date_min: Optional[str] = None,
        date_max: Optional[str] = None,
        dist_max: Optional[str] = None,
        **kwargs: Any,
    ) -> CADResponse:
        """Query close approaches for Potentially Hazardous Asteroids (PHAs)."""
        req = CADRequest(
            pha=True,
            date_min=date_min,
            date_max=date_max,
            dist_max=dist_max,
            **kwargs,
        )
        return self.query(req)

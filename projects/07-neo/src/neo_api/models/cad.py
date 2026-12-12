"""Pydantic v2 models for JPL Close Approach Data API request and response."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CADRequest(BaseModel):
    """Request parameters for JPL CAD API."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date_min: str | None = Field(default=None, alias="date-min", description="Filter: exclude data earlier than this date")
    date_max: str | None = Field(default=None, alias="date-max", description="Filter: exclude data later than this date")
    dist_min: str | None = Field(default=None, alias="dist-min", description="Filter: exclude data with approach distance less than this")
    dist_max: str | None = Field(default=None, alias="dist-max", description="Filter: exclude data with approach distance greater than this")
    min_dist_min: str | None = Field(default=None, alias="min-dist-min", description="Filter: exclude data with minimum distance less than this")
    min_dist_max: str | None = Field(default=None, alias="min-dist-max", description="Filter: exclude data with minimum distance greater than this")
    h_min: float | None = Field(default=None, alias="h-min", description="Filter: exclude objects with H-values less than this")
    h_max: float | None = Field(default=None, alias="h-max", description="Filter: exclude objects with H-value greater than this")
    v_inf_min: float | None = Field(default=None, alias="v-inf-min", description="Filter: exclude data with V-infinity less than this (km/s)")
    v_inf_max: float | None = Field(default=None, alias="v-inf-max", description="Filter: exclude data with V-infinity greater than this (km/s)")
    v_rel_min: float | None = Field(default=None, alias="v-rel-min", description="Filter: exclude data with V-relative less than this (km/s)")
    v_rel_max: float | None = Field(default=None, alias="v-rel-max", description="Filter: exclude data with V-relative greater than this (km/s)")
    class_: str | None = Field(default=None, alias="class", description="Filter: limit to objects with specified orbit class")
    pha: bool = Field(default=False, description="Filter: limit data to PHAs")
    nea: bool = Field(default=False, description="Filter: limit data to NEAs")
    comet: bool = Field(default=False, description="Filter: limit data to comets")
    nea_comet: bool = Field(default=False, alias="nea-comet", description="Filter: limit data to NEAs and comets")
    neo: bool = Field(default=True, description="Filter: limit data to NEOs (default: true)")
    kind: str | None = Field(default=None, description="Filter: limit data to objects of specified kind")
    spk: int | None = Field(default=None, description="Selector: only data for object matching this SPK-ID")
    des: str | None = Field(default=None, description="Selector: only data for object matching this designation")
    body: str | None = Field(default=None, description="Selector: close approach body")
    diameter: bool = Field(default=False, description="Include diameter and diameter_sigma in output")
    limit_from: int | None = Field(default=None, alias="limit-from", ge=1, description="Pagination: first result index (1-based)")
    limit: int | None = Field(default=None, ge=1, description="Maximum number of records to return")
    total_only: bool = Field(default=False, alias="total-only", description="Return only total count without data")
    sort: str | None = Field(default=None, description="Sort key; prepend '-' for descending order")

    @field_validator("date_min", "date_max", "des", mode="before")
    @classmethod
    def strip_strings(cls, v: str | None) -> str | None:
        if v is not None:
            return v.strip()
        return v

    @field_validator("sort", mode="before")
    @classmethod
    def validate_sort(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("CAD sort key must be a string")
        normalized: str = value.strip()
        sort_key = normalized[1:] if normalized.startswith("-") else normalized
        if sort_key not in {"date", "dist", "dist-min", "v-inf", "v-rel", "h", "object"}:
            raise ValueError(f"Unsupported CAD sort key: {normalized}")
        return normalized

    @model_validator(mode="after")
    def validate_pagination(self) -> "CADRequest":
        if self.limit_from is not None and self.limit is None:
            raise ValueError("'limit' is required when 'limit-from' is specified")
        return self

    def to_query_params(self) -> dict[str, Any]:
        """Convert to query parameters for HTTP request."""
        params: dict[str, Any] = {}
        if self.date_min is not None:
            params["date-min"] = self.date_min
        if self.date_max is not None:
            params["date-max"] = self.date_max
        if self.dist_min is not None:
            params["dist-min"] = self.dist_min
        if self.dist_max is not None:
            params["dist-max"] = self.dist_max
        if self.min_dist_min is not None:
            params["min-dist-min"] = self.min_dist_min
        if self.min_dist_max is not None:
            params["min-dist-max"] = self.min_dist_max
        if self.h_min is not None:
            params["h-min"] = str(self.h_min)
        if self.h_max is not None:
            params["h-max"] = str(self.h_max)
        if self.v_inf_min is not None:
            params["v-inf-min"] = str(self.v_inf_min)
        if self.v_inf_max is not None:
            params["v-inf-max"] = str(self.v_inf_max)
        if self.v_rel_min is not None:
            params["v-rel-min"] = str(self.v_rel_min)
        if self.v_rel_max is not None:
            params["v-rel-max"] = str(self.v_rel_max)
        if self.class_ is not None:
            params["class"] = self.class_
        if self.pha:
            params["pha"] = "1"
        if self.nea:
            params["nea"] = "1"
        if self.comet:
            params["comet"] = "1"
        if self.nea_comet:
            params["nea-comet"] = "1"
        if not self.neo:
            params["neo"] = "0"
        if self.kind is not None:
            params["kind"] = self.kind
        if self.spk is not None:
            params["spk"] = str(self.spk)
        if self.des is not None:
            params["des"] = self.des
        if self.body is not None:
            params["body"] = self.body
        if self.diameter:
            params["diameter"] = "1"
        if self.limit_from is not None:
            params["limit-from"] = str(self.limit_from)
        if self.limit is not None:
            params["limit"] = str(self.limit)
        if self.total_only:
            params["total-only"] = "1"
        if self.sort is not None:
            params["sort"] = self.sort
        return params


class CloseApproach(BaseModel):
    """Single close approach record from CAD API."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    des: str | None = Field(default=None, description="Primary designation")
    cd: str | None = Field(default=None, description="Close-approach date (calendar)")
    dist: float | None = Field(default=None, description="Nominal distance (au)")
    dist_min: float | None = Field(default=None, description="Minimum distance (au)")
    dist_max: float | None = Field(default=None, description="Maximum distance (au)")
    v_rel: float | None = Field(default=None, description="Relative velocity (km/s)")
    v_inf: float | None = Field(default=None, description="V-infinity (km/s)")
    t_sigma_f: str | None = Field(default=None, description="3-sigma time uncertainty as a formatted duration")
    body: str | None = Field(default=None, description="Close-approach body")
    h: float | None = Field(default=None, description="Absolute magnitude H")
    diameter: float | None = Field(default=None, description="Diameter (km)")
    diameter_sigma: float | None = Field(default=None, description="Diameter uncertainty (km)")
    orbit_id: str | None = Field(default=None, description="Orbit ID")
    class_: str | None = Field(default=None, alias="class", description="Orbit class")
    pha: str | None = Field(default=None, description="PHA flag (Y/N)")
    nea: str | None = Field(default=None, description="NEA flag (Y/N)")
    comet: str | None = Field(default=None, description="Comet flag (Y/N)")
    moid: float | None = Field(default=None, description="Earth MOID (au)")
    orbit_class: str | None = Field(default=None, description="Orbit class type")

    @field_validator("t_sigma_f", mode="before")
    @classmethod
    def parse_time_uncertainty(cls, value: Any) -> str | None:
        if value is None or value == "" or value == "_":
            return None
        return str(value)

    @field_validator("dist", "dist_min", "dist_max", "v_rel", "v_inf", "h", "diameter", "diameter_sigma", "moid", mode="before")
    @classmethod
    def parse_float_fields(cls, v: Any) -> float | None:
        if v is None or v == "" or v == "_":
            return None
        try:
            return float(v)
        except (ValueError, TypeError):
            return None

    @property
    def distance_au(self) -> float | None:
        return self.dist

    @property
    def distance_ld(self) -> float | None:
        if self.dist is not None:
            return self.dist * 149597870.7 / 384400.0
        return None


class CADResponse(BaseModel):
    """Response from JPL CAD API."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    signature: dict[str, Any] = Field(default_factory=dict, description="API signature with version and source")
    count: int = Field(default=0, description="Number of close approaches returned")
    fields: list[str] = Field(default_factory=list, description="List of fields returned")
    data: list[Any] = Field(default_factory=list, description="Raw data array")
    close_approaches: list[CloseApproach] = Field(default_factory=list, description="Parsed close approach records")

    total: int | None = Field(default=None, description="Total number of matching records (if total-only or pagination)")
    limit_from: int | None = Field(default=None, description="Pagination start index")

    api_version: str = Field(default="unknown", description="API version from response")
    request_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="When the request was made",
    )
    request_params: dict[str, Any] = Field(default_factory=dict, description="Parameters used in the request")

    def model_post_init(self, __context: Any) -> None:
        if self.signature and (not self.api_version or self.api_version == "unknown"):
            self.api_version = str(self.signature.get("version", "unknown"))

        if self.total is None:
            self.total = self.count

        if self.data and not self.close_approaches:
            approaches = []
            for record in self.data:
                if isinstance(record, dict):
                    approaches.append(CloseApproach.model_validate(record))
                elif isinstance(record, (list, tuple)) and self.fields:
                    rec_dict = dict(zip(self.fields, record, strict=True))
                    approaches.append(CloseApproach.model_validate(rec_dict))
            self.close_approaches = approaches


class CADErrorResponse(BaseModel):
    """Error response from JPL CAD API."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    signature: dict[str, Any] = Field(default_factory=dict)
    error: str = Field(default="", description="Error message")
    code: int = Field(default=0, description="HTTP status code")

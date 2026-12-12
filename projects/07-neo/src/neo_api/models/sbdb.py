"""Pydantic v2 models for JPL SBDB API request and response."""

import builtins
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SBDBRequest(BaseModel):
    """Request parameters for JPL SBDB API."""

    model_config = ConfigDict(populate_by_name=True)

    sstr: str | None = Field(
        default=None,
        description="Object search string: designation in various forms or case-insensitive name",
    )
    spk: int | None = Field(
        default=None,
        description="Object SPK-ID (e.g., 2000433)",
    )
    des: str | None = Field(
        default=None,
        description="Object designation (e.g., '2015 AB', '141P', '73P-C', '1995 O1') or IAU number",
    )
    neo: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="Limit to NEOs only: 0=all, 1=NEOs only, 2=NEOs or return list if no NEO match",
    )
    alt_des: bool = Field(default=False, alias="alt-des", description="Include alternate designations")
    alt_spk: bool = Field(default=False, alias="alt-spk", description="Include alternate SPK-IDs")
    full_prec: bool = Field(default=False, alias="full-prec", description="Output data in full precision")
    soln_epoch: bool = Field(default=False, alias="soln-epoch", description="Output orbit data at JPL orbit-solution epoch")
    cd_epoch: bool = Field(default=False, alias="cd-epoch", description="Add calendar date/time formatted epoch")
    cd_tp: bool = Field(default=False, alias="cd-tp", description="Add calendar date/time perihelion passage")
    cov: Literal["mat", "vec", "src"] | None = Field(default=None, description="Output orbital covariance")
    nv_fmt: str | None = Field(default=None, alias="nv-fmt", description="Output format for validity dates")
    phys_par: bool = Field(default=False, alias="phys-par", description="Include physical parameters in output")
    ca: bool = Field(default=False, description="Include close-approach data in output")
    sentry: bool = Field(default=False, description="Include Sentry impact risk data in output")
    discovery: bool = Field(default=False, description="Include discovery data in output")
    sat: bool = Field(default=False, description="Include satellite data in output")
    raw_citation: bool = Field(default=False, alias="raw-citation", description="Return original citation markup")

    @field_validator("sstr", "des", mode="before")
    @classmethod
    def strip_strings(cls, v: str | None) -> str | None:
        if v is not None:
            return v.strip()
        return v

    def to_query_params(self) -> dict[str, Any]:
        """Convert to query parameters for HTTP request."""
        params: dict[str, Any] = {}
        if self.sstr is not None:
            params["sstr"] = self.sstr
        if self.spk is not None:
            params["spk"] = str(self.spk)
        if self.des is not None:
            params["des"] = self.des
        if self.neo is not None:
            params["neo"] = str(self.neo)
        if self.alt_des:
            params["alt-des"] = "1"
        if self.alt_spk:
            params["alt-spk"] = "1"
        if self.full_prec:
            params["full-prec"] = "1"
        if self.soln_epoch:
            params["soln-epoch"] = "1"
        if self.cd_epoch:
            params["cd-epoch"] = "1"
        if self.cd_tp:
            params["cd-tp"] = "1"
        if self.cov is not None:
            params["cov"] = self.cov
        if self.nv_fmt is not None:
            params["nv-fmt"] = self.nv_fmt
        if self.phys_par:
            params["phys-par"] = "1"
        if self.ca:
            params["ca-data"] = "1"
        if self.sentry:
            params["vi-data"] = "1"
        if self.discovery:
            params["discovery"] = "1"
        if self.sat:
            params["sat"] = "1"
        if self.raw_citation:
            params["raw-citation"] = "1"
        return params


class SBDBOrbit(BaseModel):
    """Orbital parameters and elements."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    epoch: float | None = None
    epoch_cal: str | None = None
    e: float | None = None
    a: float | None = None
    q: float | None = None
    i: float | None = None
    om: float | None = None
    w: float | None = None
    ma: float | None = None
    n: float | None = None
    tp: float | None = None
    tp_cal: str | None = None
    per: float | None = None
    per_y: float | None = None
    moid: float | None = None
    moid_ld: float | None = None
    class_: str | None = Field(default=None, alias="class")
    not_valid_before: float | None = None
    not_valid_after: float | None = None

    @field_validator("class_", mode="before")
    @classmethod
    def parse_class(cls, v: object) -> str | None:
        candidate: object = v
        if isinstance(v, dict):
            candidate = v.get("code") or v.get("name")

        if candidate is None:
            return None

        if isinstance(candidate, str):
            return candidate

        raise ValueError("SBDB orbit class must be a string")


class SBDBPhysical(BaseModel):
    """Physical parameters of a small body."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    h: float | None = None
    g: float | None = None
    albedo: float | None = None
    diam: float | None = Field(default=None, alias="diameter")
    diam_sigma: float | None = None
    rot_per: float | None = None
    gm: float | None = None
    bv: float | None = None
    spec_b: str | None = None
    spec_t: str | None = None
    mass: float | None = None
    density: float | None = None


class SBDBCloseApproach(BaseModel):
    """Close approach record within SBDB."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    des: str | None = None
    cd: str | None = None
    dist: float | None = None
    dist_min: float | None = None
    dist_max: float | None = None
    v_rel: float | None = None
    v_inf: float | None = None
    sigma_t: float | None = None
    sigma_tf: str | None = None
    t_sigma_f: float | None = None
    body: str | None = None

    @field_validator("sigma_t", mode="before")
    @classmethod
    def parse_sigma_t(cls, value: Any) -> float | None:
        if value is None or value in ("", "_"):
            return None
        return float(value)

    @field_validator("sigma_tf", mode="before")
    @classmethod
    def parse_sigma_tf(cls, value: Any) -> str | None:
        if value is None or value in ("", "_"):
            return None
        return str(value)


class SBDBSentry(BaseModel):
    """Sentry impact risk entry."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date: str | None = None
    ip: float | None = None
    ts: int | None = None
    ps: float | None = None
    sigma: float | None = None


class SBDBDiscovery(BaseModel):
    """Discovery metadata."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date: str | None = None
    location: str | None = None
    site: str | None = None
    who: str | None = None
    ref: str | None = None


class SBDBObject(BaseModel):
    """Full small body object record."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    spkid: str | None = None
    fullname: str | None = Field(default=None, alias="full_name")
    pdes: str | None = None
    name: str | None = None
    neo: bool | None = None
    pha: bool | None = None
    dtype: str | None = None
    sats: int | None = None
    orbit: SBDBOrbit | None = None
    phys_par: SBDBPhysical | None = None
    close_approach: list[SBDBCloseApproach] = Field(default_factory=list)
    sentry: list[SBDBSentry] = Field(default_factory=list)
    discovery: SBDBDiscovery | None = None

    @property
    def full_name(self) -> str | None:
        return self.fullname


class SBDBResponse(BaseModel):
    """Response model for JPL SBDB API."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    signature: dict[str, Any] = Field(default_factory=dict)
    count: int | None = None
    fields: builtins.list[str] = Field(default_factory=list)
    data: builtins.list[Any] = Field(default_factory=list)
    object: SBDBObject | None = None
    list_: builtins.list[dict[str, Any]] = Field(default_factory=list, alias="list")

    api_version: str = Field(default="unknown")
    request_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    request_params: dict[str, Any] = Field(default_factory=dict)

    @property
    def list(self) -> list[dict[str, Any]]:
        return self.list_

    def model_post_init(self, __context: Any) -> None:
        if self.signature and (not self.api_version or self.api_version == "unknown"):
            self.api_version = str(self.signature.get("version", "unknown"))

        # Parse from test fixture / data array format
        if self.data and not self.object:
            first_entry = self.data[0]
            if isinstance(first_entry, dict):
                self.object = SBDBObject.model_validate(first_entry)
            elif isinstance(first_entry, (list, tuple)) and self.fields:
                entry_dict = dict(zip(self.fields, first_entry, strict=True))
                self.object = SBDBObject.model_validate(entry_dict)

        # In live JPL API, 'orbit', 'phys_par', 'vi_data', 'ca_data' are top-level keys
        extra = self.__pydantic_extra__ or {}
        if self.object is not None:
            # Parse top-level phys_par if object doesn't already have it
            if self.object.phys_par is None and "phys_par" in extra:
                raw_phys = extra["phys_par"]
                if isinstance(raw_phys, list):
                    phys_dict: dict[str, Any] = {}
                    for item in raw_phys:
                        if isinstance(item, dict):
                            pname = str(item.get("name", "")).lower()
                            pval = item.get("value")
                            try:
                                pval_float = float(pval) if pval is not None else None
                            except (ValueError, TypeError):
                                pval_float = None

                            if pname in ("diameter", "diam"):
                                phys_dict["diam"] = pval_float
                            elif pname == "h":
                                phys_dict["h"] = pval_float
                            elif pname == "albedo":
                                phys_dict["albedo"] = pval_float
                            elif pname in ("rot_per", "rotper"):
                                phys_dict["rot_per"] = pval_float
                            elif pname == "g":
                                phys_dict["g"] = pval_float
                    self.object.phys_par = SBDBPhysical.model_validate(phys_dict)
                elif isinstance(raw_phys, dict):
                    self.object.phys_par = SBDBPhysical.model_validate(raw_phys)

            # Parse top-level orbit if object doesn't already have elements
            if (self.object.orbit is None or self.object.orbit.a is None) and "orbit" in extra:
                raw_orbit = extra["orbit"]
                if isinstance(raw_orbit, dict):
                    orbit_dict: dict[str, Any] = {}
                    for k in ("epoch", "moid", "moid_ld"):
                        if k in raw_orbit:
                            try:
                                orbit_dict[k] = float(raw_orbit[k])
                            except (ValueError, TypeError):
                                pass
                    if "class" in raw_orbit:
                        orbit_dict["class"] = raw_orbit["class"]

                    elem_list = raw_orbit.get("data") or raw_orbit.get("elements")
                    if isinstance(elem_list, list):
                        for el in elem_list:
                            if isinstance(el, dict):
                                ename = str(el.get("name", "")).lower()
                                eval_ = el.get("value")
                                try:
                                    orbit_dict[ename] = float(eval_) if eval_ is not None else None
                                except (ValueError, TypeError):
                                    pass
                    self.object.orbit = SBDBOrbit.model_validate(orbit_dict)

            # Parse virtual impactor / sentry data
            if not self.object.sentry and "vi_data" in extra:
                raw_vi = extra["vi_data"]
                if isinstance(raw_vi, dict) and "data" in raw_vi:
                    raw_vi = raw_vi["data"]
                if isinstance(raw_vi, list):
                    sentry_list: list[SBDBSentry] = []
                    for vi in raw_vi:
                        if isinstance(vi, dict):
                            sentry_list.append(SBDBSentry.model_validate(vi))
                    self.object.sentry = sentry_list

            # Parse close approach data
            if not self.object.close_approach and "ca_data" in extra:
                raw_ca = extra["ca_data"]
                ca_fields: list[str] = []
                if isinstance(raw_ca, dict):
                    ca_fields = raw_ca.get("fields", [])
                    raw_ca = raw_ca.get("data", [])
                if isinstance(raw_ca, list):
                    ca_list: list[SBDBCloseApproach] = []
                    for item in raw_ca:
                        if isinstance(item, dict):
                            ca_list.append(SBDBCloseApproach.model_validate(item))
                        elif isinstance(item, (list, tuple)) and ca_fields:
                            ca_list.append(
                                SBDBCloseApproach.model_validate(
                                    dict(zip(ca_fields, item, strict=False))
                                )
                            )
                    self.object.close_approach = ca_list


class SBDBErrorResponse(BaseModel):
    """Error response from JPL SBDB API."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    signature: dict[str, Any] = Field(default_factory=dict)
    error: str = Field(default="")
    code: int = Field(default=0)

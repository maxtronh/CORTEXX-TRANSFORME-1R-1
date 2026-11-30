"""Pydantic v2 models for JPL SBDB API request and response."""

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SBDBRequest(BaseModel):
    """Request parameters for JPL SBDB API."""

    model_config = ConfigDict(populate_by_name=True)

    sstr: Optional[str] = Field(
        default=None,
        description="Object search string: designation in various forms or case-insensitive name",
    )
    spk: Optional[int] = Field(
        default=None,
        description="Object SPK-ID (e.g., 2000433)",
    )
    des: Optional[str] = Field(
        default=None,
        description="Object designation (e.g., '2015 AB', '141P', '73P-C', '1995 O1') or IAU number",
    )
    neo: Optional[int] = Field(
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
    cov: Optional[Literal["mat", "vec", "src"]] = Field(default=None, description="Output orbital covariance")
    nv_fmt: Optional[str] = Field(default=None, alias="nv-fmt", description="Output format for validity dates")
    phys_par: bool = Field(default=False, alias="phys-par", description="Include physical parameters in output")
    ca: bool = Field(default=False, description="Include close-approach data in output")
    sentry: bool = Field(default=False, description="Include Sentry impact risk data in output")
    discovery: bool = Field(default=False, description="Include discovery data in output")
    sat: bool = Field(default=False, description="Include satellite data in output")
    raw_citation: bool = Field(default=False, alias="raw-citation", description="Return original citation markup")
    ca_tunc: Optional[Literal["num", "fmt", "both"]] = Field(
        default=None,
        alias="ca-tunc",
        description="Close-approach time uncertainty output: num=numeric minutes, fmt=formatted, both=both (default: num)",
    )

    @field_validator("sstr", "des", mode="before")
    @classmethod
    def strip_strings(cls, v: Optional[str]) -> Optional[str]:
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
        if self.ca_tunc is not None:
            params["ca-tunc"] = self.ca_tunc
        return params


class SBDBOrbit(BaseModel):
    """Orbital parameters and elements."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    epoch: Optional[float] = None
    epoch_cal: Optional[str] = None
    e: Optional[float] = None
    a: Optional[float] = None
    q: Optional[float] = None
    i: Optional[float] = None
    om: Optional[float] = None
    w: Optional[float] = None
    ma: Optional[float] = None
    n: Optional[float] = None
    tp: Optional[float] = None
    tp_cal: Optional[str] = None
    per: Optional[float] = None
    per_y: Optional[float] = None
    moid: Optional[float] = None
    moid_ld: Optional[float] = None
    class_: Optional[str] = Field(default=None, alias="class")
    not_valid_before: Optional[float] = None
    not_valid_after: Optional[float] = None

    @field_validator("class_", mode="before")
    @classmethod
    def parse_class(cls, v: Any) -> Optional[str]:
        if isinstance(v, dict):
            return v.get("code") or v.get("name")
        return v


class SBDBPhysical(BaseModel):
    """Physical parameters of a small body."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    h: Optional[float] = None
    g: Optional[float] = None
    albedo: Optional[float] = None
    diam: Optional[float] = Field(default=None, alias="diameter")
    diam_sigma: Optional[float] = None
    rot_per: Optional[float] = None
    gm: Optional[float] = None
    bv: Optional[float] = None
    spec_b: Optional[str] = None
    spec_t: Optional[str] = None
    mass: Optional[float] = None
    density: Optional[float] = None


class SBDBCloseApproach(BaseModel):
    """Close approach record within SBDB."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    des: Optional[str] = None
    cd: Optional[str] = None
    dist: Optional[float] = None
    dist_min: Optional[float] = None
    dist_max: Optional[float] = None
    v_rel: Optional[float] = None
    v_inf: Optional[float] = None
    t_sigma_f: Optional[str | float] = Field(
        default=None,
        description="Legacy CAD-style field; SBDB uses sigma_t/sigma_tf",
    )
    sigma_t: Optional[float] = Field(
        default=None,
        description="3-sigma time uncertainty (minutes)",
    )
    sigma_tf: Optional[str] = Field(
        default=None,
        description="Formatted 3-sigma time uncertainty (d_hh:mm)",
    )
    body: Optional[str] = None

    @field_validator("t_sigma_f", mode="before")
    @classmethod
    def parse_t_sigma_f(cls, v: Any) -> Optional[str | float]:
        if v is None or v == "" or v == "_":
            return None
        if isinstance(v, bool):
            raise ValueError("t_sigma_f must be a finite number or uncertainty string, not bool")
        if isinstance(v, (int, float)):
            if not math.isfinite(v):
                raise ValueError("t_sigma_f must be finite")
            return float(v)
        if isinstance(v, str):
            return v
        raise ValueError("t_sigma_f must be a finite number or uncertainty string")

    @field_validator("sigma_t", mode="before")
    @classmethod
    def parse_sigma_t(cls, v: Any) -> Optional[float]:
        if v is None or v == "" or v == "_":
            return None
        if isinstance(v, bool):
            raise ValueError("sigma_t must be a finite number, not bool")
        try:
            value = float(v)
        except (TypeError, ValueError) as e:
            raise ValueError("sigma_t must be a number") from e
        if not math.isfinite(value):
            raise ValueError("sigma_t must be finite")
        return value

    @field_validator("sigma_tf", mode="before")
    @classmethod
    def parse_sigma_tf(cls, v: Any) -> Optional[str]:
        if v is None or v == "" or v == "_":
            return None
        if not isinstance(v, str):
            raise ValueError("sigma_tf must be a formatted string")
        return v


class SBDBSentry(BaseModel):
    """Sentry impact risk entry."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date: Optional[str] = None
    ip: Optional[float] = None
    ts: Optional[int] = None
    ps: Optional[float] = None
    sigma: Optional[float] = None


class SBDBDiscovery(BaseModel):
    """Discovery metadata."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date: Optional[str] = None
    location: Optional[str] = None
    site: Optional[str] = None
    who: Optional[str] = None
    ref: Optional[str] = None


class SBDBObject(BaseModel):
    """Full small body object record."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    spkid: Optional[str] = None
    fullname: Optional[str] = Field(default=None, alias="full_name")
    pdes: Optional[str] = None
    name: Optional[str] = None
    neo: Optional[bool] = None
    pha: Optional[bool] = None
    dtype: Optional[str] = None
    sats: Optional[int] = None
    orbit: Optional[SBDBOrbit] = None
    phys_par: Optional[SBDBPhysical] = None
    close_approach: List[SBDBCloseApproach] = Field(default_factory=list)
    sentry: List[SBDBSentry] = Field(default_factory=list)
    discovery: Optional[SBDBDiscovery] = None

    @property
    def full_name(self) -> Optional[str]:
        return self.fullname


class SBDBResponse(BaseModel):
    """Response model for JPL SBDB API."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    signature: Dict[str, Any] = Field(default_factory=dict)
    count: Optional[int] = None
    fields: List[str] = Field(default_factory=list)
    data: List[Any] = Field(default_factory=list)
    object: Optional[SBDBObject] = None
    list_: List[Dict[str, Any]] = Field(default_factory=list, alias="list")

    api_version: str = Field(default="unknown")
    request_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_params: Dict[str, Any] = Field(default_factory=dict)

    @property
    def list(self) -> List[Dict[str, Any]]:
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
                entry_dict = dict(zip(self.fields, first_entry))
                self.object = SBDBObject.model_validate(entry_dict)

        # In live JPL API, 'orbit', 'phys_par', 'vi_data', 'ca_data' are top-level keys
        extra = self.__pydantic_extra__ or {}
        if self.object is not None:
            # Parse top-level phys_par if object doesn't already have it
            if self.object.phys_par is None and "phys_par" in extra:
                raw_phys = extra["phys_par"]
                if isinstance(raw_phys, list):
                    phys_dict: Dict[str, Any] = {}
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
                    orbit_dict: Dict[str, Any] = {}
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
                    sentry_list: List[SBDBSentry] = []
                    for vi in raw_vi:
                        if isinstance(vi, dict):
                            sentry_list.append(SBDBSentry.model_validate(vi))
                    self.object.sentry = sentry_list

            # Parse close approach data
            if not self.object.close_approach and "ca_data" in extra:
                raw_ca = extra["ca_data"]
                ca_fields: List[str] = []
                if isinstance(raw_ca, dict):
                    raw_fields = raw_ca.get("fields", [])
                    if isinstance(raw_fields, list):
                        ca_fields = [str(f) for f in raw_fields]
                    raw_ca = raw_ca.get("data", [])
                if isinstance(raw_ca, list):
                    ca_list: List[SBDBCloseApproach] = []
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

    signature: Dict[str, Any] = Field(default_factory=dict)
    error: str = Field(default="")
    code: int = Field(default=0)

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

ZoneType = Literal["urban_core", "suburban", "rural_buffer", "water"]


class BoundingBox(BaseModel):
    west: float = Field(..., ge=-180.0, le=180.0)
    south: float = Field(..., ge=-90.0, le=90.0)
    east: float = Field(..., ge=-180.0, le=180.0)
    north: float = Field(..., ge=-90.0, le=90.0)


class PixelObservation(BaseModel):
    cell_id: str
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    lat: float
    lon: float
    zone: ZoneType
    neighborhood: str = "Unspecified"
    st_b10_k: float | None = Field(default=None, description="Landsat 8/9 C2 L2 surface temperature in Kelvin")
    sr_b4_red: float | None = Field(default=None, description="Surface reflectance Band 4 (Red, unitless)")
    sr_b5_nir: float | None = Field(default=None, description="Surface reflectance Band 5 (NIR, unitless)")
    sr_b6_swir1: float | None = Field(default=None, description="Surface reflectance Band 6 (SWIR1, unitless)")
    qa_pixel: int = Field(default=0, description="Landsat Collection 2 QA_PIXEL 16-bit bitmask")
    modis_lst_k: float | None = Field(default=None, description="Coarse 1 km MODIS MOD11A1/MYD11A1 LST in Kelvin")


class SceneAcquisition(BaseModel):
    scene_id: str
    acquisition_date: str = Field(..., description="YYYY-MM-DD")
    overpass_time_utc: str = Field(default="05:00:00Z")
    sensor: str = Field(default="Landsat-8/9 C2 L2 + MODIS MOD11A1")
    is_synthetic_fixture: bool = Field(default=False)
    pixels: list[PixelObservation]


class StationAirTempRecord(BaseModel):
    station_id: str
    station_name: str
    lat: float
    lon: float
    zone: ZoneType
    acquisition_date: str
    observation_time_utc: str
    air_temp_2m_c: float = Field(..., description="In-situ 2 m screen-level air temperature in deg C")
    source: str = Field(default="Local Meteorological Station")


class ScreenedPixelMetrics(BaseModel):
    scene_id: str
    acquisition_date: str
    cell_id: str
    row: int
    col: int
    lat: float
    lon: float
    zone: ZoneType
    neighborhood: str
    lst_c: float = Field(..., description="Skin land surface temperature in deg C (NOT 2 m air temperature)")
    modis_lst_c: float | None = Field(default=None, description="Coarse 1 km MODIS skin LST in deg C")
    ndvi: float = Field(..., description="Normalized Difference Vegetation Index [-1, 1]")
    ndbi: float = Field(..., description="Normalized Difference Built-up Index [-1, 1]")
    uhi_delta_c: float = Field(..., description="Surface UHI anomaly relative to clear-sky rural buffer mean (deg C)")


class CellHotspotSummary(BaseModel):
    cell_id: str
    row: int
    col: int
    lat: float
    lon: float
    zone: ZoneType
    neighborhood: str
    valid_scenes: int
    hotspot_scenes: int
    persistence_ratio: float
    mean_lst_c: float
    max_lst_c: float
    mean_uhi_delta_c: float
    mean_ndvi: float
    mean_ndbi: float
    hotspot_score: float
    cluster_id: int | None = None
    is_persistent_hotspot: bool = False


class HotspotClusterSummary(BaseModel):
    """Connected-component cluster of persistent urban heat island cells."""

    cluster_id: int
    cell_count: int
    primary_neighborhood: str
    centroid_lat: float
    centroid_lon: float
    mean_lst_c: float
    mean_uhi_delta_c: float
    mean_persistence_ratio: float
    mean_ndvi: float
    mean_ndbi: float
    priority_rank: int


class DownscalingDiagnostics(BaseModel):
    """Spatial-block holdout evaluation of 1 km MODIS -> 30 m Landsat LST Ridge downscaling."""

    model_type: str = "RidgeRegression(alpha=1.0)"
    predictors: list[str] = Field(default_factory=lambda: ["modis_lst_c", "ndvi", "ndbi"])
    coefficients: dict[str, float]
    intercept: float
    train_samples: int
    holdout_samples: int
    holdout_split_rule: str
    holdout_rmse_c: float
    holdout_mae_c: float
    baseline_coarse_rmse_c: float
    skill_improvement_pct: float


class CoolingScenarioRequest(BaseModel):
    """Counterfactual intervention parameters for urban cooling estimation."""

    ndvi_increase: float = Field(default=0.15, ge=0.0, le=0.60, description="Target increase in tree-canopy NDVI")
    ndbi_decrease: float = Field(default=0.10, ge=0.0, le=0.60, description="Target reduction in built-up NDBI / cool-roof index")
    target_zones: list[ZoneType] = Field(default_factory=lambda: ["urban_core", "suburban"])


class CoolingCounterfactualSummary(BaseModel):
    """Model-estimated surface cooling under greening and cool-roof counterfactuals."""

    scenario: CoolingScenarioRequest
    affected_cells: int
    baseline_mean_lst_c: float
    counterfactual_mean_lst_c: float
    mean_cooling_delta_c: float
    max_cell_cooling_c: float
    uncertainty_plus_minus_c: float
    scientific_caveat: str


class StationComparisonRow(BaseModel):
    station_id: str
    station_name: str
    acquisition_date: str
    zone: ZoneType
    matched_cell_id: str
    distance_km: float
    satellite_skin_lst_c: float
    station_air_temp_2m_c: float
    skin_minus_air_diff_c: float


class ValidationReport(BaseModel):
    """Mandatory separation and quantitative comparison between skin LST and 2 m air temperature."""

    matched_pairs: int
    mean_skin_lst_c: float | None
    mean_air_temp_2m_c: float | None
    mean_skin_minus_air_bias_c: float | None
    mae_c: float | None
    rmse_c: float | None
    quality_gate_passed: bool
    gate_notes: list[str]
    comparisons: list[StationComparisonRow]


class ProvenanceMetadata(BaseModel):
    project_id: str = "05"
    project_name: str = "Urban Heat Intelligence AI"
    code_version: str = "0.1.0"
    retrieved_at_utc: str
    data_mode: Literal["synthetic_fixture", "user_uploaded_scenes", "live_power_plus_scenes"]
    datasets_used: list[dict[str, str]]
    qa_summary: dict[str, int]
    caveats: list[str]


class UrbanHeatAnalysisRequest(BaseModel):
    study_area_name: str = Field(default="Nagpur Pilot Urban Agglomeration")
    bbox: BoundingBox = Field(
        default_factory=lambda: BoundingBox(west=78.95, south=21.02, east=79.22, north=21.26)
    )
    uhi_threshold_c: float = Field(default=2.5, ge=0.0, le=15.0)
    cooling_scenario: CoolingScenarioRequest = Field(default_factory=CoolingScenarioRequest)
    scenes: list[SceneAcquisition] | None = None
    stations: list[StationAirTempRecord] | None = None


class UrbanHeatAnalysisResponse(BaseModel):
    run_id: str
    study_area_name: str
    bbox: BoundingBox
    provenance: ProvenanceMetadata
    summary_metrics: dict[str, float | int | str | None]
    cell_summaries: list[CellHotspotSummary]
    hotspot_clusters: list[HotspotClusterSummary]
    downscaling: DownscalingDiagnostics
    cooling_counterfactual: CoolingCounterfactualSummary
    validation: ValidationReport

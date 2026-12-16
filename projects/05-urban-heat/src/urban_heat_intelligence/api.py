from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import statistics
import uuid

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .connectors import NASAPowerClient, UrbanHeatConnectorError, load_nagpur_pilot_fixture
from .models import (
    estimate_cooling_counterfactual,
    fit_and_evaluate_downscaler,
    rank_persistent_hotspots,
)
from .preprocessing import preprocess_scenes
from .schemas import (
    CoolingScenarioRequest,
    ProvenanceMetadata,
    UrbanHeatAnalysisRequest,
    UrbanHeatAnalysisResponse,
)
from .storage import VersionedRunStore, serialize_cells_csv, serialize_cells_geojson
from .validation import validate_lst_against_stations


STATIC_DIR = Path(__file__).resolve().parent / "static"


def run_urban_heat_pipeline(
    request: UrbanHeatAnalysisRequest,
    store: VersionedRunStore | None = None,
) -> UrbanHeatAnalysisResponse:
    """Execute the end-to-end Urban Heat Intelligence pipeline with full provenance."""
    if request.scenes is None:
        study_name, bbox, scenes, default_stations = load_nagpur_pilot_fixture()
        stations = request.stations if request.stations is not None else default_stations
        data_mode = "synthetic_fixture"
        study_area_name = request.study_area_name or study_name
    else:
        scenes = request.scenes
        stations = request.stations
        bbox = request.bbox
        study_area_name = request.study_area_name
        data_mode = "user_uploaded_scenes"

    screened_pixels, qa_stats = preprocess_scenes(scenes)
    cell_summaries, hotspot_clusters = rank_persistent_hotspots(
        screened_pixels,
        uhi_threshold_c=request.uhi_threshold_c,
    )
    downscaling = fit_and_evaluate_downscaler(screened_pixels)
    cooling_cf = estimate_cooling_counterfactual(
        cell_summaries,
        downscaling,
        request.cooling_scenario,
    )
    validation = validate_lst_against_stations(screened_pixels, stations)

    urban_cells = [c for c in cell_summaries if c.zone == "urban_core"]
    rural_cells = [c for c in cell_summaries if c.zone == "rural_buffer"]

    mean_urban_lst = round(statistics.mean(c.mean_lst_c for c in urban_cells), 3) if urban_cells else None
    mean_rural_lst = round(statistics.mean(c.mean_lst_c for c in rural_cells), 3) if rural_cells else None
    mean_uhi_intensity = (
        round(mean_urban_lst - mean_rural_lst, 3)
        if mean_urban_lst is not None and mean_rural_lst is not None
        else None
    )

    provenance = ProvenanceMetadata(
        code_version=__version__,
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        data_mode=data_mode,  # type: ignore[arg-type]
        datasets_used=[
            {
                "dataset": "Landsat 8/9 Collection 2 Level-2 (ST_B10, SR_B4, SR_B5, SR_B6, QA_PIXEL)",
                "resolution": "30 m optical / 100 m thermal resampled to 30 m",
                "status": "Synthetic Nagpur pilot fixture" if data_mode == "synthetic_fixture" else "User scene payload",
            },
            {
                "dataset": "MODIS MOD11A1/MYD11A1 V061 Daily 1 km LST",
                "resolution": "1 km",
                "status": "Synthetic Nagpur pilot fixture" if data_mode == "synthetic_fixture" else "User scene payload",
            },
        ],
        qa_summary=qa_stats,
        caveats=[
            "Satellite Land Surface Temperature (LST) measures radiative skin temperature, NOT 2 m ambient air temperature.",
            "Daytime (~10:30 local) overpasses do not capture nighttime urban heat retention.",
            "Counterfactual cooling estimates are statistical sensitivity projections, not coupled 3D microclimate simulations.",
        ],
    )

    result = UrbanHeatAnalysisResponse(
        run_id=f"uhi-{uuid.uuid4().hex[:10]}",
        study_area_name=study_area_name,
        bbox=bbox,
        provenance=provenance,
        summary_metrics={
            "total_cells": len(cell_summaries),
            "persistent_hotspot_cells": sum(1 for c in cell_summaries if c.is_persistent_hotspot),
            "hotspot_clusters": len(hotspot_clusters),
            "mean_urban_core_lst_c": mean_urban_lst,
            "mean_rural_buffer_lst_c": mean_rural_lst,
            "mean_suhi_intensity_c": mean_uhi_intensity,
            "downscaling_holdout_rmse_c": downscaling.holdout_rmse_c,
        },
        cell_summaries=cell_summaries,
        hotspot_clusters=hotspot_clusters,
        downscaling=downscaling,
        cooling_counterfactual=cooling_cf,
        validation=validation,
    )

    if store is not None:
        store.save(result)
    return result
def create_app(power_client: NASAPowerClient | None = None) -> FastAPI:
    app = FastAPI(
        title="NASA 20X — Project 05: Urban Heat Intelligence AI",
        version=__version__,
        description="QA-screened LST anomaly mapping, persistent hotspot clustering, thermal downscaling, and cooling counterfactuals.",
    )
    run_store = VersionedRunStore()
    power = power_client or NASAPowerClient()

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "project_id": "05",
            "service": "urban-heat-intelligence",
            "version": __version__,
        }

    @app.get("/api/demo/nagpur", response_model=UrbanHeatAnalysisResponse)
    def run_nagpur_demo(
        uhi_threshold_c: float = Query(default=2.5, ge=0.0, le=15.0),
        ndvi_increase: float = Query(default=0.15, ge=0.0, le=0.6),
        ndbi_decrease: float = Query(default=0.10, ge=0.0, le=0.6),
    ) -> UrbanHeatAnalysisResponse:
        req = UrbanHeatAnalysisRequest(
            uhi_threshold_c=uhi_threshold_c,
            cooling_scenario=CoolingScenarioRequest(
                ndvi_increase=ndvi_increase,
                ndbi_decrease=ndbi_decrease,
            ),
        )
        return run_urban_heat_pipeline(req, store=run_store)

    @app.post("/api/analyze", response_model=UrbanHeatAnalysisResponse)
    def analyze(request: UrbanHeatAnalysisRequest) -> UrbanHeatAnalysisResponse:
        try:
            return run_urban_heat_pipeline(request, store=run_store)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/power/daily")
    def get_power_daily(
        lat: float = Query(default=21.1458, ge=-90.0, le=90.0),
        lon: float = Query(default=79.0882, ge=-180.0, le=180.0),
        start_date: str = Query(default="2025-05-01"),
        end_date: str = Query(default="2025-05-05"),
    ) -> dict:
        try:
            return power.fetch_daily_meteorology(
                lat=lat,
                lon=lon,
                start_date=start_date,
                end_date=end_date,
            )
        except UrbanHeatConnectorError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.get("/api/runs/{run_id}/export.csv")
    def export_csv(run_id: str) -> Response:
        result = run_store.get(run_id)
        if result is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        return Response(
            content=serialize_cells_csv(result),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{run_id}_urban_heat.csv"'},
        )

    @app.get("/api/runs/{run_id}/export.geojson")
    def export_geojson(run_id: str) -> Response:
        result = run_store.get(run_id)
        if result is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        return Response(
            content=serialize_cells_geojson(result),
            media_type="application/geo+json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}_urban_heat.geojson"'},
        )

    return app


app = create_app()

# 05 — Urban Heat Intelligence AI

- **Owner:** Yugwardhan
- **Wave:** 2 / 3
- **Primary sources:** USGS/NASA Landsat 8/9 Collection 2 Level-2 (`ST_B10`, `SR_B4`, `SR_B5`, `SR_B6`, `QA_PIXEL`), NASA MODIS (`MOD11A1` / `MYD11A1` V061), and NASA POWER Daily Meteorology (`T2M`, `T2M_MAX`, `RH2M`)
- **Status:** Prototype implemented with offline synthetic Nagpur pilot fixture, live NASA POWER client, FastAPI service, interactive dashboard, and unit/API tests (`../../submissions/yugwardhan-urban-heat/DATA_AUDIT.md`; no live Landsat/MODIS granule ingestion claimed yet)

## What this prototype does

- **QA-Screened Thermal & Spectral Preprocessing:** Applies Landsat `QA_PIXEL` bitmask filtering (excluding clouds, cirrus, cloud shadows, and water bodies), converts scaled thermal/reflectance values to physical units (`°C` and unitless reflectance), and computes `NDVI` and `NDBI`.
- **Urban-Rural Thermal Anomaly ($\Delta T_{\text{UHI}}$):** Segments pixels into `urban_core`, `suburban`, and `rural_buffer` zones and computes each cell's surface urban heat island intensity relative to the clear-sky rural vegetated baseline.
- **Multi-Summer Hotspot Persistence Ranking:** Tracks recurring high-anomaly cells across multiple summer composites, ranks persistent heat hotspots, and groups adjacent persistent cells into spatial hotspot clusters.
- **1 km-to-30 m Thermal Downscaling:** Trains and evaluates a spatial-block-validated Ridge regression downscaler fusing coarse 1 km MODIS LST with 30 m `NDVI` and `NDBI` predictors.
- **Cooling Intervention Counterfactual Estimator:** Estimates potential surface cooling ($\Delta \text{LST}$) under urban greening ($+\Delta \text{NDVI}$) and cool-roof ($-\Delta \text{NDBI}$) interventions, clearly labeled as model estimates with uncertainty intervals.
- **Mandatory Skin LST vs. 2 m Air Temperature Validation:** Compares satellite skin LST against matched 2 m weather-station air temperature (`T_air_2m`) and NASA POWER regional context, reporting bias, MAE, RMSE, and overpass-time caveats.
- **Local FastAPI Service & Interactive Dashboard:** Serves a local web UI (`http://127.0.0.1:8005`) with interactive thermal/UHI maps, hotspot tables, validation diagnostics, counterfactual sliders, and CSV/GeoJSON exports.

## What this prototype does not do

- Does **not** treat satellite skin land surface temperature (LST) as equivalent to 2 m ambient air temperature or human heat-stress index.
- Does **not** claim clinical heat-health forecasts or operational emergency alerts.
- Does **not** present synthetic test fixtures as live NASA satellite observations.

## Local setup & verification

```powershell
cd projects/05-urban-heat
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pytest
uvicorn urban_heat_intelligence.api:app --reload --port 8005
```

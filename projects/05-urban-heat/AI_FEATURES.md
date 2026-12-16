# AI Features — 05 Urban Heat Intelligence AI

## 1. QA-Screened Thermal & Spectral Mapping
- Applies Landsat Collection 2 `QA_PIXEL` bitmask filtering (clouds, cirrus, cloud shadows, water bodies).
- Converts scaled `ST_B10` and `SR_B4/B5/B6` digital numbers into physical `LST_C` (°C), `NDVI`, and `NDBI`.
- Computes pixel-level Urban Heat Island anomaly (`UHI_delta_C = LST_C - mean_rural_buffer_LST_C`).

## 2. Multi-Summer Hotspot Persistence Ranking
- Evaluates each grid cell across multi-date summer scenes to compute persistence frequency (fraction of clear-sky scenes exceeding the urban anomaly threshold), mean anomaly, and peak anomaly.
- Groups contiguous persistent hotspot cells into numbered spatial hotspot clusters.

## 3. 1 km-to-30 m Thermal Downscaling
- Trains a regularized linear (Ridge) spatial downscaling model predicting 30 m surface temperature from 1 km MODIS background LST, 30 m `NDVI`, and 30 m `NDBI`.
- Evaluates generalization using an independent spatial-block holdout split.

## 4. Cooling Intervention Counterfactual Estimator
- Uses empirically fitted local thermal sensitivity coefficients ($\partial \text{LST}/\partial \text{NDVI}$ and $\partial \text{LST}/\partial \text{NDBI}$) to estimate expected $\Delta \text{LST}$ (°C) and uncertainty intervals under user-specified greening and cool-roof scenarios.

## 5. Skin LST vs. 2 m Air Temperature Validation Gate
- Pairs satellite skin LST against matched weather-station `T_air_2m` observations and NASA POWER regional `T2M` context, surfacing mean bias, MAE, RMSE, and quality-gate status.

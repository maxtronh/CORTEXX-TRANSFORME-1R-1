# Problem Statement — 05 Urban Heat Intelligence AI

## Background
Rapidly growing cities experience elevated surface temperatures relative to surrounding vegetated rural landscapes—a phenomenon known as the Surface Urban Heat Island (SUHI) effect. High impervious surface fractions (asphalt, concrete, dark roofs) and low tree canopy cover drive localized heat retention that disproportionately affects dense neighborhoods.

## Technical Challenge
- **Resolution vs. Revisit Trade-off:** Landsat 8/9 provides fine 30 m / 100 m thermal imagery every 8–16 days, whereas MODIS (`MOD11A1`/`MYD11A1`) provides daily observations at coarse 1 km resolution.
- **Proxy vs. Exposure Gap:** Satellite thermal infrared sensors measure surface skin temperature at ~10:30 AM overpass, which can differ substantially from 2 m air temperature (`T_air_2m`) felt by residents.
- **Decision Support Need:** Urban planners need persistent multi-summer hotspot rankings and quantitative sensitivity estimates for tree-canopy greening (`+NDVI`) and reflective cool-roof (`-NDBI`) interventions.

## Scope Boundaries
This system delivers descriptive thermal mapping, spatial downscaling, and sensitivity-based counterfactual estimates with explicit uncertainty bounds. It does not issue clinical heat-stroke forecasts or replace local meteorological station networks.

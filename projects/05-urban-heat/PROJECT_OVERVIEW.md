# Project Overview — 05 Urban Heat Intelligence AI

## Mission
Provide a transparent, scientifically grounded geospatial analytics service that maps intra-urban Land Surface Temperature (LST) anomalies, identifies persistent multi-summer heat hotspots, downscales coarse 1 km thermal observations to 30 m neighborhood resolution, and evaluates greening and cool-roof counterfactual scenarios.

## Core Architectural Principles
1. **Strict Physical Separation:** Satellite radiative skin temperature (`LST_C`) is always stored, displayed, and validated separately from 2 m ambient air temperature (`T_air_2m`).
2. **QA-First Ingestion:** Every Landsat/MODIS pixel passes bitmask quality screening (`QA_PIXEL`) before entering urban-rural anomaly calculations or regression models.
3. **Spatial Leakage Prevention:** Thermal downscaling models are evaluated using contiguous spatial block holdouts rather than random pixel splits.
4. **Full Provenance:** Every output payload, saved artifact, and CSV/GeoJSON export carries dataset identifiers, collection versions, overpass times, QA drop counts, and explicit scientific limitations.

# PROJECT_OVERVIEW.md — Agricultural Intelligence

## Project Mission

To monitor vegetation and soil-moisture conditions for the Central Valley, California, 2023 corn growing season using NASA POWER, SMAP, and MODIS data, supporting agricultural analysts and policymakers in assessing growing conditions and environmental stress.

## Project Owner

**Manthan**

## Real-World Problem

Agricultural analysts need reliable monitoring of vegetation health and soil-moisture conditions to assess crop health and environmental stress. Satellite data provides broad coverage but requires proper interpretation and validation against ground reference data. The problem exists because no single NASA data source provides all needed agricultural indicators, and crop-yield labels require independent ground reference data.

## Input and Output

### Input

- NASA POWER agro-meteorological variables (API access, no account for many endpoints)
- NASA SMAP soil moisture products (Earthdata Login commonly required)
- NASA MODIS vegetation indices (Earthdata Login commonly required)
- Geographic coordinates for pilot area: Central Valley, California (approx. 36.5°-38.5° N, 119°-124° W)
- Time window: May 1 - August 31, 2023 (corn growing season)

### Output

- Temporal profiles of vegetation indices (NDVI/EVI)
- Soil moisture measurements and anomalies
- Weather variables (temperature, precipitation, solar radiation)
- Condition indices with documented limitations

## Scope and Boundaries

### Scope

- Regional vegetation and soil-moisture condition monitoring
- Integration of multiple NASA data sources (POWER, SMAP, MODIS)
- Documentation of variable measurement capabilities and limitations
- Identification of independent ground reference datasets

### Boundaries

- NASA data alone does not provide crop-yield labels
- Cannot support field-scale analysis without ground reference data
- Spatial resolution limitations (0.5° POWER grid, ~36 km SMAP, 250 m MODIS)
- Must explicitly separate satellite indicators from ground truth

## Current Implementation Status

- **Dataset Audit**: Conditional desk review completed (see `../../submissions/sumit-agriculture/DATA_AUDIT.md`); live samples and product-level validation remain pending
- **Feasibility Verdict**: CONDITIONAL — candidate data may support regional vegetation/soil-moisture monitoring; crop-yield labels and field-level claims require independent, aligned ground reference data
- **API Client**: Not yet implemented
- **Baseline Prototype**: Not yet implemented
- **Status**: Conditional desk audit documented; no live sample or independent reference has been acquired; baseline prototype not implemented

## Scientific Problem

To monitor vegetation and soil-moisture conditions for agricultural analysis using multiple NASA satellite data sources, with full documentation of what each product can and cannot measure, and identification of independent ground reference data needed for validation.

## Problem Statement

To monitor vegetation and soil-moisture conditions for the Central Valley, California, 2023 corn growing season using NASA POWER, SMAP, and MODIS data, with full documentation of:
- What each satellite product measures (and does not measure)
- Spatial and temporal resolution of each product
- Independent ground reference data needed for validation
- Limitations of satellite-derived indicators for agricultural analysis

## Intended Output

To be finalized; clearly distinguish observation, indicator, model estimate and forecast.

*Currently*: Temporal profiles of vegetation indices (NDVI/EVI), soil moisture values, and weather variables for the pilot area, with explicit documentation of limitations and required ground truth.

## First Task (Desk Review Complete; Evidence Pending)

Complete the dataset audit in `../../submissions/sumit-agriculture/DATA_AUDIT.md` and update `../../data_registry/DATASET_REGISTER.csv`.

*Desk review completed with a CONDITIONAL verdict. Live product samples, exact product metadata, owner confirmation of the pilot, and aligned independent reference evidence remain outstanding.*

## Validation (Planning Requirement)

Identify and obtain independent reference data before training any predictive model.

*Pending: A suitable corn/field reference has not been selected or aligned to the candidate 2023 pilot.*

## Key Datasets

| Provider | Dataset/Product | Spatial Resolution | Temporal Resolution |
|----------|----------------|-------------------|---------------------|
| NASA POWER | Agro-meteorological variables | 0.5° grid | Daily/monthly |
| NASA NSIDC/SMAP | Soil moisture products | Product-specific (~36 km) | Product-specific |
| NASA MODIS | Vegetation indices (NDVI/EVI) | 250 m (product-level) | 16-day composite |

## Risks and Limitations (Existing)

- MODIS vegetation index is a proxy for actual vegetation condition, not crop-yield labels
- SMAP soil moisture at coarse resolution (~36 km) cannot resolve field-scale variations
- NASA POWER at 0.5° grid cannot resolve field-scale variations
- Cloud cover affects MODIS optical data
- NASA POWER has no account for many endpoints; SMAP and MODIS require Earthdata Login

## References (Existing)

- NASA POWER: https://power.larc.nasa.gov/
- NASA SMAP: https://nsidc.org/data/smap
- NASA MODIS: https://lpdaac.usgs.gov/products/mod13q1v061/
- Citation format: "NASA POWER agro-meteorological variables, accessed YYYY-MM-DD, https://power.larc.nasa.gov/"
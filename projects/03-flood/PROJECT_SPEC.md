# PROJECT 3 — FLOOD INTELLIGENCE SPECIFICATION

## 1. Project Overview

- **Project ID:** 03
- **Project Name:** Flood Intelligence
- **Scientific Domain:** hazard
- **Owner:** Yugwardhan
- **Wave:** 2
- **Execution Mode:** owner-led
- **Status:** NOT_STARTED (as of 2026-12-09)

## 2. Project Objective

Map observed flood extent and change over a selected event or region using satellite observations, without claiming forecast capability or flood depth. Distinguish observations, indicators, model estimates, and forecasts clearly.

The system must:
- Accept a selected geographic bounding box and date range representing a flood event
- Retrieve and process satellite observations (MODIS, Landsat, GPM)
- Produce mapped flood extent polygons with confidence levels
- Provide affected-area summaries and event comparisons
- Document all data sources, preprocessing steps, model choices, evaluation metrics, and limitations
- Never present flood extent data as flood forecast or prediction

## 3. Scope and Boundaries

### Scope
- Flood extent mapping using multiple satellite sensors (MODIS, Landsat, GPM)
- Flood duration analysis for selected events
- Precipitation analysis using GPM data
- Comparison with independent flood perimeter records

### Boundaries
- Flood extent observations are observations of flooded areas at a point in time — not forecasts
- Do not present flood extent data as flood forecast or prediction
- Do not infer flood duration or recurrence intervals without independent statistical analysis
- Data limited to available satellite overpasses and sensor capabilities
- No flood depth inference from extent data alone

## 4. Required Data Sources

| # | Provider | Dataset/Product | Temporal Coverage | Spatial Resolution | Format | Key Variables |
|---|----------|----------------|-------------------|-------------------|--------|--------------|
| 1 | NASA MODIS | Flood extent product | Collection-dependent | Product-specific | HDF/GeoTIFF | Flood mask, QA flags |
| 2 | NASA Landsat | Collection 2 Level-2 | Per scene | 30 m | GeoTIFF/HDF | RGB, NIR, SWIR bands |
| 3 | NASA GPM | IMERG precipitation | Overpass-specific | ~10 km | JSON/NetCDF | Rainfall accumulation, intensity |
| 4 | NASA NSIDC | NASADEM elevation | — | 30 m | GeoTIFF | Elevation, terrain |

## 5. Input/Output Specification

### Input
- Geographic bounding box (west, east, south, north coordinates)
- Date range (start, end) for flood event selection
- Sensor selection (MODIS, Landsat, GPM, or combination)
- Optional: independent flood perimeter reference data path

### Output
- Mapped flood extent polygons (GeoJSON format) with confidence levels
- Affected-area summary statistics (area, perimeter, confidence stats)
- Temporal flood duration analysis (if multiple overpasses available)
- Precipitation accumulation summary (from GPM data, where available)
- Comparison with independent flood perimeter records (if provided)
- Full provenance metadata (source, version, retrieval date, preprocessing config, code/model version, evaluation split, metrics, limitations)

## 6. API Contract (FastAPI + Pydantic v2)

### Request Models
- `FloodEventRequest`: bounding_box, date_range, sensor_selection, reference_data_path (optional)
- `DatasetQuery`: provider, product, version, bbox, date_range
- `PreprocessingConfig`: CRS, resampling, quality_flag_filtering

### Response Models
- `FloodExtentPolygon`: geometry, confidence, provenance
- `FloodEventSummary`: area, perimeter, duration, precipitation
- `DatasetProvenance`: source, version, retrieval_date, access_method
- `EvaluationMetrics`: IoU, F1, precision, recall (if validation data available)

### Error Handling
- 400: Invalid input (bad bbox, invalid date range, unsupported sensor)
- 404: No data available for selected region/temporal range
- 422: Validation error (Pydantic schema validation failures)
- 500: Internal processing error (with trace ID for debugging)

## 7. Evaluation and Metrics

Required metrics (computed on independent validation data):
- **IoU** (Intersection over Union) - primary metric
- **F1 score** - harmonic mean of precision and recall
- **Precision** - proportion of predicted flood pixels that are truly flooded
- **Recall** - proportion of truly flooded pixels that are predicted
- **Accuracy** - overall pixel-wise accuracy (with class imbalance warning)

Additional analysis:
- Per-class metrics (flood vs. non-flood)
- Confusion matrix
- Error analysis by cloud cover, sensor type, terrain type
- Uncertainty quantification

## 8. Quality Gates

A result must not be exposed via API unless all following gates pass:
1. Dataset audit completed for all selected data sources
2. Small sample retrieval reproduced by team member
3. Data checks and preprocessing tests pass
4. Baseline and candidate approach compared on independent data
5. Scientific claims and uncertainty reviewed
6. API and visualization contract tested
7. Documentation updated to match actual code

## 9. Provenance Metadata (Every Result)

Every exposed result must retain:
- Dataset source and product version
- Retrieval date and access method
- Preprocessing configuration (CRS, resampling, quality filters)
- Code version and model version (if applicable)
- Evaluation split information (train/val/test)
- Computed metrics and their confidence intervals
- Documented limitations and known failure modes

## 10. Security Considerations

- Input validation on all API endpoints
- Bounded request sizes and timeouts
- No API keys committed to client code
- Environment-based configuration (development/production)
- CORS restricted to approved origins
- Structured logging without sensitive information
- Rate limiting on data ingestion endpoints
- Safe file handling for uploaded reference data
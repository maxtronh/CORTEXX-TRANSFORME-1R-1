# Wildfire Intelligence

- **Owner:** Yugwardhan
- **Wave:** 1
- **Initial candidate sources:** FIRMS MODIS/VIIRS active-fire observations
- **Status:** Sprint 2.1.3 — offline pipeline and synthetic-fixture verification complete. Live FIRMS retrieval is implemented but **UNVERIFIED**; it requires a `FIRMS_MAP_KEY`.

## Problem statement
To be finalized after scientific and user-need research.

## Intended output
To be finalized; clearly distinguish observation, indicator, model estimate and forecast.

## First task
Complete the dataset audit in ../../submissions/DATA_AUDIT_TEMPLATE.md and update ../../data_registry/DATASET_REGISTER.csv.

## Validation
Identify independent reference data before training any predictive model.

## Sprint 2.1.3 — offline verification

This sprint implements and verifies the offline path only:

- FIRMS-format CSV parsing that is header-driven. MODIS exports use
  `brightness` / `bright_t31`; VIIRS exports use `bright_ti4` / `bright_ti5`.
- Validation of coordinates, `acq_date`, non-padded integer `acq_time`,
  instrument-specific confidence, and the `daynight` flag.
- Normalization of valid records to timezone-aware UTC detections.
- JSON/CSV outputs plus a pipeline report with provenance, stage status, and
  limitations.

### Run the pipeline

```powershell
py projects\01-wildfire\pipeline.py --input tests\offline\fixtures\wildfire\synthetic_firms.csv --synthetic --source-label "synthetic FIRMS fixture"
```

Outputs are written to `data/outputs/01-wildfire/` by default (override with
`--output-dir`):

- `detections.json`
- `detections.csv`
- `validation_report.json`
- `pipeline_report.json`

The command exits `0` when at least one valid detection is produced and `1`
when zero valid detections remain (for example, the empty fixture).

### Run the tests

```powershell
py -m pytest tests/offline -v
```

The suite is offline-only. It parses synthetic fixtures, asserts that no HTTP
request is made during a pipeline run, and covers the `HTTPConnector` text path
without contacting the network.

### Live retrieval status

The real FIRMS area CSV endpoint requires a MAP_KEY and uses path segments:

```text
https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{AREA}/{DAY_RANGE}[/{DATE}]
```

Set `FIRMS_MAP_KEY` to enable `fetch()`. Without it, `fetch()` raises
`DataConfigError` and points callers to `fetch_from_file()`. Live retrieval has
**not** been verified in this environment: no MAP_KEY is configured and no
network call was made. Treat it as UNVERIFIED until a real key is exercised.

## Data provenance and limitations

- All fixtures in `tests/offline/fixtures/wildfire/` are synthetic and are not
  NASA observations. See `tests/offline/fixtures/wildfire/synthetic_firms.README.md`.
- `acq_time` is an integer HHMM and is not zero-padded (`1` = 00:01 UTC,
  `631` = 06:31 UTC). The pipeline normalizes it to `HH:MM:SS` UTC.
- Confidence encoding is instrument-specific: MODIS uses integer 0-100; VIIRS
  uses `l`/`n`/`h`. Unrecognized confidence values are warnings, not errors.
- The pipeline reports **active fire detections only**. It does not produce
  predictions, forecasts, spread estimates, or risk assessments.

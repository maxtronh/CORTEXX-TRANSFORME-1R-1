# Coastal offline fixtures

These files are **generated for offline integration tests**. They are **not
real shoreline or tide observations**, are not a sample of Landsat, MODIS, or
NOAA data, and must not be used for scientific inference, model training,
calibration, or operational decisions.

## Schema

Shoreline observations (`synthetic_shoreline*.csv`, `malformed_shoreline.csv`
excepted):

```
transect_id,observed_at,latitude,longitude,sensor,product,product_version,cross_shore_distance_m,scene_id,cloud_cover_pct,confidence,quality_flag,uncertainty_m,station_id
```

Tide observations (`synthetic_tide.csv`):

```
station_id,observed_at,tide_height_m,tide_datum,product_version
```

## Field notes

- `transect_id` identifies the alongshore transect. The same transect
  observed at multiple epochs produces one change indicator; a transect
  with a single valid epoch produces none.
- `observed_at` must be a timezone-aware ISO-8601 timestamp. The pipeline
  normalizes it to UTC, so `2020-01-15T10:30:00-05:00` becomes
  `2020-01-15T15:30:00+00:00`. Naive timestamps are validation errors.
- `latitude` must be finite and within [-90, 90]; `longitude` finite within
  [-180, 180].
- `sensor` is preserved verbatim (fixtures use the labels `Landsat8` and
  `Landsat9`). These labels assert nothing about any real product, which
  remains unpinned and TO VERIFY (see `submissions/sumit-coastal/DATA_AUDIT.md`).
- `product` and `product_version` columns are required in the header.
  Blank, `VERIFY`, or `unknown` values are validation *warnings* (product
  identity unverified), not errors.
- `cross_shore_distance_m` must be finite. **Sign convention: positive =
  seaward of the transect origin**, negative = landward. Endpoint
  displacement is last minus first along this axis.
- `scene_id` is optional. With `transect_id`, `observed_at`, and `sensor`
  it forms the duplicate-record key; a repeated key is an error.
- `cloud_cover_pct` is optional; outside [0, 100] is an error, above 50 is
  a warning only, and the observation is retained either way.
- `confidence` and `quality_flag` are preserved verbatim. The pipeline
  invents no numeric confidence.
- `uncertainty_m` is optional; when present it must be finite and >= 0.
- `station_id` on a shoreline row is optional context only. In Phase 1
  the tide join is by nearest tide record in time (within
  `--max-tide-delta-minutes`, default 60), regardless of station.
- Tide rows: `station_id`, `observed_at`, `tide_height_m` (finite), and
  `tide_datum` are required; `product_version` is optional. `tide_datum`
  is carried verbatim (fixtures use `MLLW (synthetic fixture)`) and is
  **never converted** between datums. No tide correction is applied.
- `tide_delta_minutes` is signed: tide time minus observation time.
- Leading `#` banner lines mark the data SYNTHETIC. The connector forces
  the synthetic origin from the banner; undeclared origin fails closed.

## Files

| File | Purpose |
| --- | --- |
| `synthetic_shoreline.csv` | 7 valid synthetic observations: OBX-T1 and OBX-T2 with 3 epochs each, OBX-T3 with 1 epoch (excluded from change). Two sensor labels. |
| `synthetic_shoreline_invalid.csv` | 6 rows: 1 valid, plus duplicate key, out-of-range latitude, naive timestamp, negative `uncertainty_m`, and `cloud_cover_pct` > 100. |
| `synthetic_shoreline_empty.csv` | Banner plus header, zero data rows. |
| `malformed_shoreline.csv` | Free text with no recognizable shoreline header; must raise `DataParseError`. |
| `synthetic_tide.csv` | 6 synthetic tide rows for station `DUCK_SYNTH`; deliberately leaves some observations unmatched within 60 minutes. |

## Provenance and limitations

- Coordinates are plausible Outer Banks, NC positions (roughly
  35.2-36.0N, -75.5W area) invented for the fixtures. They are synthetic
  values, labeled synthetic by the banner, and are not measurements.
- `cross_shore_distance_m`, cloud cover, confidence, and uncertainty
  values are invented and are not physically consistent with any real
  shoreline event. Rates in test outputs are arithmetic on these
  invented values (endpoint displacement over the observed span).
- The fixtures do not exercise live USGS EarthExplorer, MODIS, or NOAA
  retrieval, product pinning, datum extraction, or reference-data
  alignment. Real acquisition remains blocked per the data audit.
- Beach nourishment (reported at Duck in 2017/2023, TO VERIFY), inlet
  migration, and storms are known confounders that this pipeline does
  not model.

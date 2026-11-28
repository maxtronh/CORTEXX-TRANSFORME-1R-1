# Wildfire offline fixtures

These files are **generated for offline integration tests**. They are **not real
NASA observations**, are not a sample of FIRMS data, and must not be used for
scientific inference, model training, calibration, or operational decisions.

## Schema source

The column names follow the NASA FIRMS area CSV export documented in the FIRMS
API tutorial:

<https://firms.modaps.eosdis.nasa.gov/content/academy/data_api/firms_api_use.html>

FIRMS uses sensor-specific brightness columns:

- **MODIS** (`synthetic_firms*.csv` here):
  `latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_t31,frp,daynight`
- **VIIRS** (supported by the parser, not used by these fixtures):
  `latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight`

The parser is header-driven: it accepts either brightness family and does not
hard-code the MODIS column list. The pipeline validates the brightness value
from whichever of `brightness` or `bright_ti4` is present, and emits a warning
(not an error) when neither column exists.

## Field notes

- `acq_time` is an integer HHMM and is **not zero-padded**: `1` means 00:01 UTC,
  `631` means 06:31 UTC, `1425` means 14:25 UTC. The pipeline validates 1-4
  digits and normalizes the value to `HH:MM:SS` UTC.
- `acq_date` is the UTC acquisition date in `YYYY-MM-DD` format.
- MODIS `confidence` is an integer 0-100. VIIRS `confidence` is `l`/`n`/`h`.
  Unrecognized confidence values are validation warnings, not hard errors.
- `daynight` is `D` or `N`. The valid fixture uses a spatially coherent
  Iberian cluster (CEST, UTC+2 in June) so the flag is consistent with both
  local solar time and the UTC hour. For example, `acq_time` `1` is 00:01 UTC,
  which is 02:01 CEST, so the flag is `N`; `acq_time` `631` is 06:31 UTC and
  08:31 CEST, so the flag is `D`.
- All five rows in `synthetic_firms.csv` form a spatially coherent eastern
  Spain cluster with plausible MODIS brightness (K), brightness temperature
  (`bright_t31`, K), and positive FRP (MW). An Iberian cluster keeps the
  `daynight` flag consistent with both local solar time (CEST) and the UTC hour
  for a non-padded `00:0x` UTC acquisition.

## Files

| File | Purpose |
| --- | --- |
| `synthetic_firms.csv` | 5 valid synthetic MODIS detections; leading `#` banners identify the data as synthetic. |
| `synthetic_firms_invalid.csv` | 5 rows: out-of-range latitude, out-of-range longitude, missing required confidence, unparseable `acq_date`, and 1 valid row. |
| `synthetic_firms_empty.csv` | Banner plus header, zero data rows. |
| `malformed_firms.csv` | Free text with no recognizable FIRMS header; must raise `DataParseError`. |

## Known limitations

- Coordinates, brightness, confidence, and FRP values are invented and are not
  physically consistent with any real fire event.
- The files do not exercise FIRMS pagination, compression, encoding edge cases,
  or the live API's MAP_KEY authentication.
- VIIRS fixtures are not included; VIIRS support is exercised with inline test
  data in `tests/offline/test_wildfire_pipeline.py`.
- Live FIRMS retrieval remains unverified because no MAP_KEY is configured in
  this environment.

# FIRMS CSV Schema Reference

**Purpose:** define the data contract the Project 01 Wildfire offline pipeline is built
against, so fixtures and validators are not invented.
**Source:** NASA FIRMS "How to use FIRMS API in Python" tutorial,
<https://firms.modaps.eosdis.nasa.gov/content/academy/data_api/firms_api_use.html>
**Retrieved:** 2026-11-28
**Status of this reference:** VERIFIED against the official tutorial's printed DataFrame
output. Live API calls were **not** made (no MAP_KEY, offline sprint).

---

## 1. Endpoint contract

The FIRMS `area` endpoint path is:

```
/api/area/csv/{MAP_KEY}/{SOURCE}/{AREA_COORDINATES}/{DAY_RANGE}[/{DATE}]
```

- `MAP_KEY` is required. It is free but must be requested from
  <https://firms.modaps.eosdis.nasa.gov/api/map_key>.
- `SOURCE` examples: `MODIS_NRT`, `MODIS_SP`, `VIIRS_NOAA20_NRT`, `VIIRS_SNPP_NRT`,
  `VIIRS_SNPP_SP`, `LANDSAT_NRT`, `GOES_NRT`.
- `AREA_COORDINATES` is `west,south,east,north` (the tutorial uses
  `54,5.5,102,40` for South Asia) or the literal `world`.
- `DAY_RANGE` is a number of days; optional `DATE` pins a historical start date.
- `DAY_RANGE` is bounded to the documented maximum of 5 days per request; the connector enforces this upper bound (values above 5 are rejected).

The tutorial shows transaction accounting against a 10-minute window and warns that a
world query for VIIRS can return 30,000–100,000+ records per day.

**Consequence for this repo:** the connector cannot make a live call without a MAP_KEY.
`fetch()` must fail loudly with a configuration error rather than issue a malformed
request. `fetch_from_file()` is the supported offline path.

## 2. CSV columns

### MODIS products (`MODIS_NRT`, `MODIS_SP`)

```
latitude, longitude, brightness, scan, track, acq_date, acq_time, satellite,
instrument, confidence, version, bright_t31, frp, daynight
```

### VIIRS products (`VIIRS_*`)

```
latitude, longitude, bright_ti4, scan, track, acq_date, acq_time, satellite,
instrument, confidence, version, bright_ti5, frp, daynight
```

The `country` endpoint additionally prefixes a `country_id` column; the `area` endpoint
does not. A header-driven parser is therefore required, not a positional one.

## 3. Field semantics

| Field | Meaning | Format notes |
| --- | --- | --- |
| `latitude` | Detection latitude | Decimal degrees, WGS84 |
| `longitude` | Detection longitude | Decimal degrees, WGS84 |
| `brightness` (MODIS) | Brightness temperature, band 21/22 | Kelvin, e.g. `311.65` |
| `bright_t31` (MODIS) | Brightness temperature, band 31 | Kelvin |
| `bright_ti4` (VIIRS) | I-4 brightness temperature | Kelvin |
| `bright_ti5` (VIIRS) | I-5 brightness temperature | Kelvin |
| `scan`, `track` | Pixel dimensions at nadir | Kilometres, e.g. `1.03` |
| `acq_date` | Acquisition date | `YYYY-MM-DD`, GMT |
| `acq_time` | Acquisition time | **Integer HHMM, not zero-padded.** `1` = 00:01, `236` = 02:36, `631` = 06:31, `1425` = 14:25 |
| `satellite` | Platform | `Terra`, `Aqua`, `N20`, `N21`, `SNPP`, `NOAA-20` |
| `instrument` | Sensor | `MODIS` or `VIIRS` |
| `confidence` | Detection confidence | MODIS: integer 0–100. VIIRS: `l` / `n` / `h` |
| `version` | Product version | e.g. `6.1NRT`, `2.0NRT` |
| `frp` | Fire radiative power | MW, e.g. `10.58` |
| `daynight` | Day or night detection | `D` or `N` |

## 4. What this means for the pipeline

1. **Never require `",datetime"` in the payload.** FIRMS has no such column. The
   previous connector gate made every real payload unparseable.
2. **Parse by header name.** MODIS and VIIRS expose different brightness columns.
3. **Accept `acq_time` as 1–4 digits.** Requiring `^\d{4}$` rejects legitimate records
   such as `1`, `6`, `236`, and `631`.
4. **Treat confidence per instrument.** A single 0–100 rule is wrong for VIIRS letters;
   a single `l/n/h` rule is wrong for MODIS integers.
5. **`acq_date` + `acq_time` are GMT.** Build `observed_at` as timezone-aware UTC.

## 5. Scientific caveat

FIRMS records are **active fire detections** — thermal anomalies flagged by an algorithm.
They are not fire perimeters, not burn severity, not spread rate, and not a forecast.
A single detection can be a false positive (industrial flare, hot surface, gas flare).
Any downstream claim must preserve that distinction and cite the product and version.

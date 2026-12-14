# Dataset Catalog Integration Report — NASA 20X

Updated: 2026-12-14

## Outcome

Created project-specific source notes and JSON manifests for all 20 project directories, added a central catalog, and appended candidate source records to the dataset registry. These are metadata-only entries; **no raw dataset was downloaded**.

## Source inventory

| Project | Candidate source records |
|---|---|
| 01 — Wildfire Intelligence | NASA FIRMS MODIS/VIIRS active-fire detections, NASA MCD64A1 burned-area product |
| 02 — Agricultural Intelligence | NASA POWER Daily API, NASA SMAP soil-moisture data, NASA MODIS MOD13Q1 vegetation indices, USGS Landsat missions |
| 03 — Flood Intelligence | NASA MODIS data, USGS Landsat missions, NASA Global Precipitation Measurement (GPM), NASADEM elevation data |
| 04 — Coastal Intelligence | USGS Landsat missions, NASA MODIS data |
| 05 — Urban Heat Intelligence | USGS Landsat thermal imagery, NASA MODIS data, NASA POWER |
| 06 — Air Quality Intelligence | NASA Aura / OMI via GES DISC, NASA MODIS MAIAC MCD19A2 AOD, US EPA Air Quality System (AQS) reference |
| 07 — NEO Analytics | JPL Small-Body Database (SBDB) API, JPL Close Approach Data (CAD) API, JPL Sentry impact-risk system |
| 08 — Water Resource Intelligence | USGS Landsat missions, NASA MODIS data, NASA SMAP data, NASA GPM data, NASA POWER |
| 09 — Landslide Intelligence | NASADEM elevation data, NASA GPM data, USGS Landsat missions, NASA MODIS data |
| 10 — Space Life Science AI | NASA Open Science Data Repository (OSDR/GeneLab), NASA Physical Sciences Informatics (PSI) |
| 11 — Methane Intelligence | NASA EMIT methane products |
| 12 — Marine Ecosystem Intelligence | NASA OceanColor data, NASA MODIS data |
| 13 — Snow and Glacier Intelligence | NASA MODIS data, USGS Landsat missions, NASA ICESat-2 data, NSIDC snow and ice data |
| 14 — Coral Reef Intelligence | NASA OceanColor data, NASA PO.DAAC sea-surface temperature products |
| 15 — Dust Intelligence | NASA MODIS MAIAC aerosol products, NASA GES DISC atmospheric data |
| 16 — Ocean Intelligence | NASA PO.DAAC ocean data products |
| 17 — Solar Site Intelligence | NASA POWER solar and meteorological data |
| 18 — Land Subsidence Intelligence | NASA-ISRO SAR (NISAR) data, Alaska Satellite Facility DAAC SAR data |
| 19 — Forest Carbon Intelligence | NASA GEDI mission data, USGS Landsat missions, NASA MODIS data |
| 20 — Urban Growth Intelligence | USGS Landsat missions, NASA Black Marble VIIRS nighttime lights |

All exact source descriptions, provider labels, URLs, access notes, and verification flags are in each project's `SOURCES.md` and `manifest.json`. Dataset/version-specific access and license terms are unverified and must be checked before use.

## Validation results

- Project directory audit: all 20 directories identified; no pre-existing `SOURCES.md` or `manifest.json` was overwritten.
- JSON: all 20 manifests parse; 52 source records have required metadata fields and explicit access/license/URL status.
- CSV: 52 registry records parse and cover project IDs 01-20.
- Cross-file checks: each project directory has both source files; manifest IDs and slugs match directory names; all source records are indexed in the central registry.
- Whitespace check: `git diff --check` passed after CSV line-ending normalization.
- URL checks: blocked by DNS resolution failure in this environment; this is an environment limitation, not evidence that the source hosts are down.
- Access: no live data retrieval or authentication test performed. Existing Wave 1 audits remain conditional.
- Raw data: none downloaded or committed.

## Unresolved issues

- External network DNS was unavailable, so none of the official URLs could be rechecked during this integration.
- Exact products/collections, temporal/spatial coverage, file formats, QA fields, and units remain unselected for most projects.
- Every source license and redistribution/attribution term is marked unverified; review exact product/API terms before reuse.
- NASA PSI's relevance and canonical access path for the life-sciences project remain unresolved.
- No samples, ground-truth references, or scientific validation were added.

## Changed files

- `projects/01-wildfire/manifest.json`
- `projects/01-wildfire/SOURCES.md`
- `projects/02-agriculture/manifest.json`
- `projects/02-agriculture/SOURCES.md`
- `projects/03-flood/manifest.json`
- `projects/03-flood/SOURCES.md`
- `projects/04-coastal/manifest.json`
- `projects/04-coastal/SOURCES.md`
- `projects/05-urban-heat/manifest.json`
- `projects/05-urban-heat/SOURCES.md`
- `projects/06-air-quality/manifest.json`
- `projects/06-air-quality/SOURCES.md`
- `projects/07-neo/manifest.json`
- `projects/07-neo/SOURCES.md`
- `projects/08-water/manifest.json`
- `projects/08-water/SOURCES.md`
- `projects/09-landslide/manifest.json`
- `projects/09-landslide/SOURCES.md`
- `projects/10-space-life-science/manifest.json`
- `projects/10-space-life-science/SOURCES.md`
- `projects/11-methane/manifest.json`
- `projects/11-methane/SOURCES.md`
- `projects/12-marine-ecosystem/manifest.json`
- `projects/12-marine-ecosystem/SOURCES.md`
- `projects/13-glacier/manifest.json`
- `projects/13-glacier/SOURCES.md`
- `projects/14-coral-reef/manifest.json`
- `projects/14-coral-reef/SOURCES.md`
- `projects/15-dust/manifest.json`
- `projects/15-dust/SOURCES.md`
- `projects/16-ocean/manifest.json`
- `projects/16-ocean/SOURCES.md`
- `projects/17-solar/manifest.json`
- `projects/17-solar/SOURCES.md`
- `projects/18-subsidence/manifest.json`
- `projects/18-subsidence/SOURCES.md`
- `projects/19-forest-carbon/manifest.json`
- `projects/19-forest-carbon/SOURCES.md`
- `projects/20-urban-growth/manifest.json`
- `projects/20-urban-growth/SOURCES.md`
- `docs/DATASET_CATALOG.md`
- `data_registry/DATASET_REGISTER.csv`
- `docs/DATASET_CATALOG_20X_REPORT.md`
- `scripts/generate_open_dataset_sources.py`

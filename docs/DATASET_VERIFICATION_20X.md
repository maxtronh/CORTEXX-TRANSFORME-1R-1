# CORTEXX 20X — Milestone 2 Dataset Verification

Checked: 2026-12-14T21:18:19+00:00

## Status

Milestone 2 could not establish provider verification because external DNS/network access was unavailable in the execution environment. The 20 project records therefore remain `UNVERIFIED`; no canonical DOI, publication date, version, license, redistribution permission, storage requirement, or compute requirement was invented.

No test sample was downloaded or committed. The acquisition/check script below performs only bounded provider requests by default.

## Project reports

| ID | Project | Overall status | Primary candidate | Alternatives |
|---|---|---|---|---|
| 01 | [Wildfire Intelligence](../projects/01-wildfire/VERIFICATION_REPORT.md) | UNVERIFIED | NASA FIRMS MODIS/VIIRS active-fire detections | NASA MCD64A1 burned-area product |
| 02 | [Agricultural Intelligence](../projects/02-agriculture/VERIFICATION_REPORT.md) | UNVERIFIED | NASA POWER Daily API | NASA SMAP soil-moisture data<br>NASA MODIS MOD13Q1 vegetation indices<br>USGS Landsat missions |
| 03 | [Flood Intelligence](../projects/03-flood/VERIFICATION_REPORT.md) | UNVERIFIED | NASA MODIS data | USGS Landsat missions<br>NASA Global Precipitation Measurement (GPM)<br>NASADEM elevation data |
| 04 | [Coastal Intelligence](../projects/04-coastal/VERIFICATION_REPORT.md) | UNVERIFIED | USGS Landsat missions | NASA MODIS data |
| 05 | [Urban Heat Intelligence](../projects/05-urban-heat/VERIFICATION_REPORT.md) | UNVERIFIED | USGS Landsat thermal imagery | NASA MODIS data<br>NASA POWER |
| 06 | [Air Quality Intelligence](../projects/06-air-quality/VERIFICATION_REPORT.md) | UNVERIFIED | NASA Aura / OMI via GES DISC | NASA MODIS MAIAC MCD19A2 AOD<br>US EPA Air Quality System (AQS) reference |
| 07 | [NEO Analytics](../projects/07-neo/VERIFICATION_REPORT.md) | UNVERIFIED | JPL Small-Body Database (SBDB) API | JPL Close Approach Data (CAD) API<br>JPL Sentry impact-risk system |
| 08 | [Water Resource Intelligence](../projects/08-water/VERIFICATION_REPORT.md) | UNVERIFIED | USGS Landsat missions | NASA MODIS data<br>NASA SMAP data<br>NASA GPM data<br>NASA POWER |
| 09 | [Landslide Intelligence](../projects/09-landslide/VERIFICATION_REPORT.md) | UNVERIFIED | NASADEM elevation data | NASA GPM data<br>USGS Landsat missions<br>NASA MODIS data |
| 10 | [Space Life Science AI](../projects/10-space-life-science/VERIFICATION_REPORT.md) | UNVERIFIED | NASA Open Science Data Repository (OSDR/GeneLab) | NASA Physical Sciences Informatics (PSI) |
| 11 | [Methane Intelligence](../projects/11-methane/VERIFICATION_REPORT.md) | UNVERIFIED | NASA EMIT methane products | None identified |
| 12 | [Marine Ecosystem Intelligence](../projects/12-marine-ecosystem/VERIFICATION_REPORT.md) | UNVERIFIED | NASA OceanColor data | NASA MODIS data |
| 13 | [Snow and Glacier Intelligence](../projects/13-glacier/VERIFICATION_REPORT.md) | UNVERIFIED | NASA MODIS data | USGS Landsat missions<br>NASA ICESat-2 data<br>NSIDC snow and ice data |
| 14 | [Coral Reef Intelligence](../projects/14-coral-reef/VERIFICATION_REPORT.md) | UNVERIFIED | NASA OceanColor data | NASA PO.DAAC sea-surface temperature products |
| 15 | [Dust Intelligence](../projects/15-dust/VERIFICATION_REPORT.md) | UNVERIFIED | NASA MODIS MAIAC aerosol products | NASA GES DISC atmospheric data |
| 16 | [Ocean Intelligence](../projects/16-ocean/VERIFICATION_REPORT.md) | UNVERIFIED | NASA PO.DAAC ocean data products | None identified |
| 17 | [Solar Site Intelligence](../projects/17-solar/VERIFICATION_REPORT.md) | UNVERIFIED | NASA POWER solar and meteorological data | None identified |
| 18 | [Land Subsidence Intelligence](../projects/18-subsidence/VERIFICATION_REPORT.md) | UNVERIFIED | NASA-ISRO SAR (NISAR) data | Alaska Satellite Facility DAAC SAR data |
| 19 | [Forest Carbon Intelligence](../projects/19-forest-carbon/VERIFICATION_REPORT.md) | UNVERIFIED | NASA GEDI mission data | USGS Landsat missions<br>NASA MODIS data |
| 20 | [Urban Growth Intelligence](../projects/20-urban-growth/VERIFICATION_REPORT.md) | UNVERIFIED | USGS Landsat missions | NASA Black Marble VIIRS nighttime lights |

Machine-readable summary: [`PROJECT_VERIFICATION_SUMMARY.csv`](./dataset-verification/PROJECT_VERIFICATION_SUMMARY.csv).

Acquisition and bounded verification script: [`scripts/verify_dataset_sources.py`](../scripts/verify_dataset_sources.py).

The project reports are project-local `VERIFICATION_REPORT.md` files and the same report path is recorded in each `manifest.json`.

# Dataset sources — Project 06: Air Quality Intelligence

Owner: Manoj. This is a **candidate source list**, not a verified acquisition manifest.

**No raw datasets were downloaded.** Exact products/collections are unselected in most cases. Every license is unverified. External URLs could not be checked on 2026-12-14 because DNS resolution failed in the audit environment; this does not prove that the source itself is offline.

| Source | Provider | Description | Official URL | Access method | Version / license | Current status |
|---|---|---|---|---|---|---|
| NASA Aura / OMI via GES DISC | NASA GES DISC / Aura | Candidate atmospheric column observations (including possible NO2 products); not surface concentration. | <https://disc.gsfc.nasa.gov/> | GES DISC/Earthdata product access; exact product route and authentication unverified. | Product/collection not selected; license **unverified** | URL not verified (network unavailable); access not live-tested |
| NASA MODIS MAIAC MCD19A2 AOD | NASA LP DAAC / USGS EROS | Aerosol optical-depth candidate with product-specific QA; AOD is not direct surface PM2.5. | <https://lpdaac.usgs.gov/products/mcd19a2v061/> | LP DAAC/Earthdata product access; exact authentication and terms unverified. | Candidate V061; product guide not rechecked; license **unverified** | URL not verified (network unavailable); access not live-tested |
| US EPA Air Quality System (AQS) reference | US Environmental Protection Agency | Potential US ground-monitor reference; pollutant, monitor, averaging period, coverage, and QA need selection. | <https://www.epa.gov/aqs> | EPA files/API; current registration and access procedure unverified. | Not applicable; monitor data are time/location dependent; license **unverified** | URL not verified (network unavailable); access not live-tested |

Product-specific spatial/temporal coverage, units, quality flags, formats, attribution, and reuse terms must be verified before analysis. Do not treat indicators as ground truth, downloaded data, a forecast, or a validated model output.

Machine-readable details: [`manifest.json`](./manifest.json).

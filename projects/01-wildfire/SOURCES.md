# Dataset sources — Project 01: Wildfire Intelligence

Owner: Yugwardhan. This is a **candidate source list**, not a verified acquisition manifest.

**No raw datasets were downloaded.** Exact products/collections are unselected in most cases. Every license is unverified. External URLs could not be checked on 2026-12-14 because DNS resolution failed in the audit environment; this does not prove that the source itself is offline.

| Source | Provider | Description | Official URL | Access method | Version / license | Current status |
|---|---|---|---|---|---|---|
| NASA FIRMS MODIS/VIIRS active-fire detections | NASA FIRMS | Satellite active-fire observations for descriptive mapping; detections are not fire perimeters or forecasts. | <https://firms.modaps.eosdis.nasa.gov/content/active_fire/> | FIRMS Area API over HTTPS; free MAP_KEY required, kept server-side. | Sensor product/version not pinned; existing audit notes FIRMS API v4.2.14; license **unverified** | URL not verified (network unavailable); access not live-tested |
| NASA MCD64A1 burned-area product | NASA LP DAAC / USGS EROS | Burned-area mapping candidate for a future, separately validated workflow. | <https://lpdaac.usgs.gov/products/mcd64a1v061/> | LP DAAC product download; exact Earthdata access requirements must be confirmed. | Candidate Collection 6.1; product guide not rechecked; license **unverified** | URL not verified (network unavailable); access not live-tested |

Product-specific spatial/temporal coverage, units, quality flags, formats, attribution, and reuse terms must be verified before analysis. Do not treat indicators as ground truth, downloaded data, a forecast, or a validated model output.

Machine-readable details: [`manifest.json`](./manifest.json).

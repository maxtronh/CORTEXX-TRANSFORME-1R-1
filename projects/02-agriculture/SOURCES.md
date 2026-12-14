# Dataset sources — Project 02: Agricultural Intelligence

Owner: Sumit. This is a **candidate source list**, not a verified acquisition manifest.

**No raw datasets were downloaded.** Exact products/collections are unselected in most cases. Every license is unverified. External URLs could not be checked on 2026-12-14 because DNS resolution failed in the audit environment; this does not prove that the source itself is offline.

| Source | Provider | Description | Official URL | Access method | Version / license | Current status |
|---|---|---|---|---|---|---|
| NASA POWER Daily API | NASA POWER / LaRC | Daily meteorological and solar parameters for regional environmental context; parameter and time standard must be selected. | <https://power.larc.nasa.gov/docs/services/api/temporal/daily/> | HTTPS API; parameters and authentication requirements need a live check. | Daily API candidate; parameters not selected; license **unverified** | URL not verified (network unavailable); access not live-tested |
| NASA SMAP soil-moisture data | NASA / NSIDC DAAC | Soil-moisture retrieval candidate; exact product, grid, cadence, scale, and QA are product-specific. | <https://nsidc.org/data/smap> | NSIDC/Earthdata product access; exact authentication and product route unverified. | Exact short name and collection not selected; license **unverified** | URL not verified (network unavailable); access not live-tested |
| NASA MODIS MOD13Q1 vegetation indices | NASA LP DAAC / USGS EROS | NDVI/EVI composite candidate with product-specific QA and scale factors. | <https://lpdaac.usgs.gov/products/mod13q1v061/> | LP DAAC/Earthdata product access; current authentication and terms unverified. | Candidate V061; product guide not rechecked; license **unverified** | URL not verified (network unavailable); access not live-tested |
| USGS Landsat missions | USGS / NASA | Multispectral and thermal imagery candidate; sensor, level, collection, and scene must be selected. | <https://www.usgs.gov/landsat-missions> | USGS/NASA archive; product-specific access and terms need confirmation. | Mission/product not selected; license **unverified** | URL not verified (network unavailable); access not live-tested |

Product-specific spatial/temporal coverage, units, quality flags, formats, attribution, and reuse terms must be verified before analysis. Do not treat indicators as ground truth, downloaded data, a forecast, or a validated model output.

Machine-readable details: [`manifest.json`](./manifest.json).

# Dataset sources — Project 07: NEO Analytics

Owner: Manthan. This is a **candidate source list**, not a verified acquisition manifest.

**No raw datasets were downloaded.** Exact products/collections are unselected in most cases. Every license is unverified. External URLs could not be checked on 2026-12-14 because DNS resolution failed in the audit environment; this does not prove that the source itself is offline.

| Source | Provider | Description | Official URL | Access method | Version / license | Current status |
|---|---|---|---|---|---|---|
| JPL Small-Body Database (SBDB) API | NASA/JPL CNEOS | Object properties and orbital solutions with source-defined uncertainties. | <https://ssd-api.jpl.nasa.gov/doc/sbdb.html> | Public HTTPS GET API; existing repository audit states no key is required; not re-tested. | API 1.3 observed in existing repository audit; not rechecked; license **unverified** | URL not verified (network unavailable); access not live-tested |
| JPL Close Approach Data (CAD) API | NASA/JPL CNEOS | Computed close-approach records with encounter and uncertainty fields. | <https://ssd-api.jpl.nasa.gov/doc/cad.html> | Public HTTPS GET API; existing repository audit states no key is required; not re-tested. | API 1.5 observed in existing repository audit; not rechecked; license **unverified** | URL not verified (network unavailable); access not live-tested |
| JPL Sentry impact-risk system | NASA/JPL CNEOS | Candidate public impact-risk monitoring context; not a validated prediction target. | <https://ssd.jpl.nasa.gov/sentry/> | Public web/API access method must be checked for the selected interface. | Current product/interface version not captured; license **unverified** | URL not verified (network unavailable); access not live-tested |

Product-specific spatial/temporal coverage, units, quality flags, formats, attribution, and reuse terms must be verified before analysis. Do not treat indicators as ground truth, downloaded data, a forecast, or a validated model output.

Machine-readable details: [`manifest.json`](./manifest.json).

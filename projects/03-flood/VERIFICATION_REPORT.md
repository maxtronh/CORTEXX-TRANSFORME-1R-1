# Dataset verification — Project 03: Flood Intelligence

- **Owner:** Yugwardhan
- **Milestone:** 2
- **Checked:** 2026-12-14T21:18:19+00:00
- **Overall result:** `UNVERIFIED`

## Primary candidate

- **Dataset:** NASA MODIS data
- **Provider:** NASA MODIS
- **Canonical title:** UNVERIFIED
- **DOI:** UNVERIFIED
- **Version:** UNVERIFIED
- **Publication date:** UNVERIFIED
- **License:** UNVERIFIED
- **Redistribution:** UNVERIFIED
- **Official URL:** https://modis.gsfc.nasa.gov/data/
- **Availability:** network_error
- **HTTP status:** UNREPORTED
- **Test sample:** NOT DOWNLOADED
- **Format/schema/metadata/checksum:** NOT VALIDATED
- **Estimated storage:** UNKNOWN
- **Estimated compute:** UNKNOWN

## Alternatives

- USGS Landsat missions — USGS / NASA; https://www.usgs.gov/landsat-missions
- NASA Global Precipitation Measurement (GPM) — NASA GPM; https://gpm.nasa.gov/data
- NASADEM elevation data — NASA LP DAAC / USGS EROS; https://lpdaac.usgs.gov/products/nasadem_hgtv001/

## Verification details

| Field | Result |
|---|---|
| Provider access | network_error |
| Public API/download availability | network_error |
| Canonical metadata | UNVERIFIED |
| License terms | UNVERIFIED |
| Redistribution permission | UNVERIFIED |
| Storage requirement | UNKNOWN |
| Compute requirement | UNKNOWN |
| Acquisition sample | NOT DOWNLOADED |

No result above was invented. External network access was unavailable or the provider endpoint did not return a verifiable response.

## Reproduction

Run:

```bash
python scripts/verify_dataset_sources.py --check
```

The checker performs bounded metadata requests only. It refuses acquisition until provider, license, and redistribution verification succeeds, regardless of the optional download flags.

# Dataset verification — Project 18: Land Subsidence Intelligence

- **Owner:** Yugwardhan
- **Milestone:** 2
- **Checked:** 2026-12-14T21:18:19+00:00
- **Overall result:** `UNVERIFIED`

## Primary candidate

- **Dataset:** NASA-ISRO SAR (NISAR) data
- **Provider:** NASA/JPL and ISRO
- **Canonical title:** UNVERIFIED
- **DOI:** UNVERIFIED
- **Version:** UNVERIFIED
- **Publication date:** UNVERIFIED
- **License:** UNVERIFIED
- **Redistribution:** UNVERIFIED
- **Official URL:** https://nisar.jpl.nasa.gov/data/
- **Availability:** network_error
- **HTTP status:** UNREPORTED
- **Test sample:** NOT DOWNLOADED
- **Format/schema/metadata/checksum:** NOT VALIDATED
- **Estimated storage:** UNKNOWN
- **Estimated compute:** UNKNOWN

## Alternatives

- Alaska Satellite Facility DAAC SAR data — NASA/USGS ASF DAAC; https://asf.alaska.edu/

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

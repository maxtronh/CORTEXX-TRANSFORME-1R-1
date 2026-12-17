# Project 04 — Coastal Intelligence Status

**Status date:** 2026-12-17  
**Overall state:** BLOCKED_PENDING_OWNER_EVIDENCE_AND_ARCHITECT_DECISIONS  
**Release readiness:** NOT READY

## 1. Confirmed evidence state

- R1/R2 shoreline reference captures are not available in the owner-provided evidence set.
- The reported evidence root `metadata/provider_terms/` contains 0 files and 0 subdirectories; `raw/` contains 0 files.
- `shoreline_reference/` is absent and no corresponding register entries are present.
- The intake verifier status is `NOT_EXECUTED_NO_CAPTURES`.
- REF-01 remains `BLOCKED_PENDING_REFERENCE`; no candidate has been accepted against the full 11-criterion reference standard.
- Missing captures must not be replaced by synthetic fixtures or inferred evidence.

## 2. Methodology decisions

- SA-1 through SA-7 are PROPOSED, not frozen.
- D-13-01 through D-13-04 remain pending Architect decision:
  1. Minimum matched transect count.
  2. Satellite matching window.
  3. Agreement statistic and threshold.
  4. Datum compatibility under ADR-12-02.
- No methodology freeze is valid until explicit Architect approval is recorded in the canonical ADR register.
- The existing 11-criterion reference standard and all-11 rule remain unchanged.

## 3. Other reported evidence and access blockers

- USGS D1: A1/A2/B1/B2 missing.
- NOAA: C1/C2 missing.
- Nourishment: D1-D3 missing.
- USGS M2M: M1 remains among 12 items marked TO-VERIFY.
- NASA CMR: live query/verification not executed.
- Earthdata and USGS M2M credentials: NOT_CONFIGURED; no secret values were accessed.
- Acquisition authorization: NOT_AUTHORIZED.

## 4. Required next actions

1. Preserve current Git state; inspect branch, working tree, and stash before any recovery action.
2. Identify the authoritative source/package and exact required formats for R1/R2.
3. Obtain the owner-provided R1/R2 captures and complete register entries through an explicitly authorized acquisition/submission process.
4. Once captures exist, run the structural intake verifier; report structural intake separately from scientific acceptance.
5. Obtain Architect decisions for D-13-01 through D-13-04 and record approval in the canonical ADR register.
6. Continue collecting the remaining evidence listed above.
7. Re-run independent review and release-readiness checks only after the dependencies are satisfied.

## 5. Safety and execution boundaries

- Do not fabricate, infer, or silently substitute evidence.
- Do not perform live provider/CMR requests, imagery downloads, credential configuration, datum conversion, or P2-09 acquisition without the required explicit authorization.
- Do not apply, pop, or drop `stash@{0}`; do not reset, clean, switch branches, force-push, or modify `main` as part of this status update.
- No dataset acceptance, methodology freeze, release approval, or merge is implied by this record.

## 6. Source and confidence note

This status records the Project 04 Phase 13 and Phase 17B reports supplied in the project conversation, plus the owner's confirmation on 2026-12-17 that R1/R2 are not available locally. Repository-side evidence has not been independently re-read by this status document. Re-verify local paths, branch state, and evidence registers before execution.


## 7. Candidate authoritative source identified (2026-12-17)

- Candidate source: USGS ScienceBase item `64dfa9fdd34e5f6cd553bc64`, data release DOI `10.5066/P9HYNUNV`.
- Dataset: `NCnorth_shoreline_2017`, a 2017 lidar-derived mean-high-water shoreline polyline for northern North Carolina.
- The USGS record describes the package as a polyline shapefile with its component files, browse PNG, and FGDC metadata. It reports public-domain access with USGS attribution.
- Official record: https://www.sciencebase.gov/catalog/item/64dfa9fdd34e5f6cd553bc64
- Official data-package endpoint: https://www.sciencebase.gov/catalog/file/get/64dfa9fdd34e5f6cd553bc64
- DOI: https://doi.org/10.5066/P9HYNUNV
- Owner confirmed approval on 2026-12-17 to proceed with the previously discussed R1/R2 source-identification and acquisition-preparation work.
- The candidate source has not yet been downloaded or ingested into the project evidence root. The automated download attempt did not complete.
- Before classifying package files as R1/R2, reconcile their exact file-level mapping and required register fields against the canonical Project 04 intake specification. Source identification is not evidence acceptance.
- No live CMR query, unrelated provider acquisition, datum conversion, methodology freeze, dataset acceptance, or release authorization is implied.


## 8. R1/R2 source-file mapping verified against USGS metadata

The USGS north-coast shoreline metadata identifies the following package contents:

- **R1 candidate (feature-table / geometry evidence):** `NCnorth_shoreline_2017` polyline shapefile. The shapefile is a multi-file dataset; retain the common-prefix components together: `.shp`, `.shx`, `.dbf`, `.prj`, `.cpg`, `.sbn`, and `.sbx`. Do not submit only the DBF as a complete shapefile.
- **R2 candidate (browse evidence):** `NCnorth_shoreline_2017_browse.PNG`.
- **Supporting provenance:** accompanying FGDC CSDGM XML metadata. Preserve it with the package; do not substitute it for R1 or R2.

USGS metadata states that the feature is a 2017 lidar-derived mean-high-water (MHW) shoreline polyline for the North Carolina coast from the Virginia border to Cape Hatteras, in WGS 84 UTM Zone 18N, with an attribute table including survey date, uncertainty, source, derivation method, year, and shoreline type. This describes the source product only; Project 04's own datum/compatibility and scientific acceptance criteria remain to be assessed.

Official metadata / FAQ: https://cmgds.marine.usgs.gov/catalog/whcmsc/SB_data_release/DR_P9HYNUNV/NCnorth_shoreline_2017.faq.html  
Official USGS Science Data Catalog: https://data.usgs.gov/datacatalog/data/USGS%3A64dfa9fdd34e5f6cd553bc64  
ScienceBase item / package endpoint: https://www.sciencebase.gov/catalog/item/64dfa9fdd34e5f6cd553bc64 and https://www.sciencebase.gov/catalog/file/get/64dfa9fdd34e5f6cd553bc64  
DOI: https://doi.org/10.5066/P9HYNUNV

**Acquisition status:** the package has not been downloaded into the project workspace. The available transfer attempt did not complete. The owner approval authorizes proceeding with acquisition preparation, but the nine-field project register must be copied exactly from the canonical Phase 17B intake template before registering or placing files. That template was not available in the currently accessible repository search results; no register line has been fabricated. Structural intake and scientific acceptance remain pending.

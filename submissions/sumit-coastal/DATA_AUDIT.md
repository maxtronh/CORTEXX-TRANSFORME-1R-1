# Dataset Audit — Coastal Intelligence (Project 04)

**Owner:** Sumit
**Date (YYYY-MM-DD):** 2026-12-14
**Pilot geography / target object:** Outer Banks, NC — Duck to Hatteras shoreline transects
**Time window:** 2015–2025
**Feasibility verdict:** CONDITIONAL

> Evidence discipline: items marked **VERIFIED (2026-12-14)** were fetched
> during the parent audit on 2026-12-14. Everything else is **TO VERIFY**
> at the audit-with-access stage. No rate, URL, resolution, or datum below
> is asserted unless it carries a VERIFIED tag or is explicitly flagged
> TO VERIFY / secondary.

## 1. Scientific problem
- What real-world question are we trying to answer?
  How has the shoreline position along the Duck→Hatteras reach of the
  Outer Banks changed between 2015 and 2025, epoch by epoch, measured
  from satellite observations with tide context recorded (not corrected)?
- Who would use the output?
  Coastal researchers and policy makers who need documented shoreline
  *measurements* — explicitly not erosion forecasts or predictions.
- What exactly will the system output?
  Per-epoch shoreline observations (record type `OBSERVATION`) with
  provenance, synthetic/real labeling, and nearest-tide context, plus
  per-transect endpoint change indicators (record type `INDICATOR`):
  displacement and rate over the observed span. Phase 1 implements this
  output shape on synthetic fixtures only.

## 2. Dataset inventory
For each source, record:

### P04-LANDSAT-01 — Landsat shoreline imagery (provider to confirm: USGS)
- Provider and dataset/product name: USGS Landsat — **exact product not
  pinned; TO VERIFY**
- Version / collection / processing level: **VERIFY** (dataset register
  `version_collection=VERIFY`)
- Official landing page / API documentation: **TO VERIFY** — no URL is
  recorded here because none was verified in this audit pass.
- Access route and authentication requirements: download via USGS
  EarthExplorer; **VERIFIED (2026-12-14): EarthExplorer requires login
  to download**. Registration approval is pending, so real acquisition
  is blocked at the time of writing.
- Spatial coverage and spatial resolution: product-specific; **TO
  VERIFY** once the product is pinned. Coverage needed: pilot reach
  Duck→Hatteras.
- Temporal coverage and temporal resolution: pilot window 2015–2025;
  scene cadence for the pinned product **TO VERIFY**.
- Variables, units and coordinate reference system: shoreline position
  observations; real-product variables/units/CRS **TO VERIFY**. The
  synthetic Phase 1 pipeline uses `cross_shore_distance_m` (positive =
  seaward of transect origin) as an invented placeholder axis.
- File/API format: **TO VERIFY** for the pinned product.
- Usage terms / citation / attribution: **TO VERIFY**; license recorded
  as `unknown` in the dataset register until verified at audit-with-access.
- Date accessed: 2026-12-14 (EarthExplorer access requirement only; no
  data downloaded).

### P04-MODIS-01 — MODIS coastal monitoring (provider to confirm: NASA)
- Provider and dataset/product name: NASA MODIS — **exact product not
  pinned; TO VERIFY**
- Version / collection / processing level: **VERIFY**
- Official landing page / API documentation: **TO VERIFY** (no URL
  recorded; none verified in this pass).
- Access route and authentication requirements: **TO VERIFY**
  (product-specific; not yet investigated with access).
- Spatial coverage and spatial resolution: **TO VERIFY** once pinned;
  any MODIS shoreline use must document its coarse-resolution limits
  explicitly rather than assume them.
- Temporal coverage and temporal resolution: pilot window 2015–2025;
  product cadence **TO VERIFY**.
- Variables, units and coordinate reference system: **TO VERIFY**.
- File/API format: **TO VERIFY**.
- Usage terms / citation / attribution: **TO VERIFY**; license
  `unknown` in the register.
- Date accessed: not accessed in this pass; recorded 2026-12-14 as the
  audit date with `access_verified=no`.

### P04-TIDE-01 — NOAA tide station 8651370 (Duck)
- Provider and dataset/product name: NOAA tide/water-level station
  8651370 (Duck). **VERIFIED (2026-12-14): the station page exists.**
- Version / collection / processing level: **TO VERIFY** (datum and
  series not yet extracted).
- Official landing page / API documentation: **TO VERIFY** — page
  existence is verified; no URL is recorded here because none was
  verified in this pass.
- Access route and authentication requirements: **TO VERIFY**.
- Spatial coverage and spatial resolution: point station at Duck;
  applicability along the full Duck→Hatteras reach **TO VERIFY**.
- Temporal coverage and temporal resolution: **TO VERIFY** (series
  not yet extracted; sampling interval unknown).
- Variables, units and coordinate reference system: tide height with an
  explicit datum. **Datum not yet extracted — TO VERIFY.** Phase 1
  policy regardless: `tide_datum` is preserved verbatim and heights are
  never converted between datums; no tide correction is applied.
- File/API format: **TO VERIFY**.
- Usage terms / citation / attribution: **TO VERIFY**; license
  `unknown` in the register.
- Date accessed: 2026-12-14 (page existence only; datum/series not extracted).

### P04-REF-01 — Independent shoreline reference dataset
- Provider and dataset/product name: **not yet identified; TO VERIFY**
- Version / collection / processing level: **VERIFY** once identified.
- Official landing page / API documentation: **TO VERIFY** (none recorded).
- Access route and authentication requirements: **TO VERIFY**.
- Spatial coverage and spatial resolution: must cover the pilot reach
  at transect-compatible locations; **TO VERIFY**.
- Temporal coverage and temporal resolution: must overlap 2015–2025
  epochs used in the pilot; **TO VERIFY**.
- Variables, units and coordinate reference system: independent
  shoreline positions (survey or equivalent) with documented units/CRS
  and uncertainty; **TO VERIFY**. Alignment with satellite transects is
  an open audit item, not an assumption.
- File/API format: **TO VERIFY**.
- Usage terms / citation / attribution: **TO VERIFY**; license `unknown`.
- Date accessed: none. No reference dataset has been acquired or verified.

## 3. Sample evidence
- Query parameters or download procedure: none executed for real data.
  A parent-audit fetch on 2026-12-14 established only that USGS
  EarthExplorer requires login to download (**VERIFIED**) and that the
  NOAA 8651370 (Duck) station page exists with datum/series not yet
  extracted (**VERIFIED** extent: existence only).
- Sample filename or API response reference (do not commit secrets):
  none — no real sample was downloaded, and no credentials are recorded
  or committed anywhere in this audit.
- Number of rows / pixels / records: 0 real records. Phase 1 exercises
  7 synthetic shoreline rows, 6 synthetic tide rows, and deliberate
  invalid/empty/malformed fixtures under `tests/offline/fixtures/coastal/`.
- Missing values / quality flags: characterized only for the synthetic
  fixtures (see the fixture README). Real-product missing-value and QA
  behavior is **TO VERIFY**.
- Screenshot or small safe-to-share preview, if useful: none. A
  secondary-source context note only: the Outer Banks shoreline is
  described as shifting by several feet per year (Wikipedia,
  **secondary** source, fetched in the parent audit). This is context,
  not a measurement; no rate from it is used anywhere in the pipeline
  or tests, and the figure is **TO VERIFY** against primary sources
  before any pilot use.

## 4. Ground truth and validation
- What is the target label or reference measurement?
  Independent shoreline positions for the pilot transects/epochs
  (P04-REF-01 candidate above), against which satellite-derived
  positions and endpoint change can be compared.
- Where will independent reference data come from?
  **TO VERIFY** — candidate not yet identified, let alone acquired.
  Identifying and verifying this reference is a gating item for any
  real-data claim.
- Is the reference spatially and temporally aligned?
  Unknown; alignment of transect locations, epochs, units, CRS, and
  datum/tide handling is **TO VERIFY** at audit-with-access.
- Potential leakage or sampling bias:
  - Using the same imagery/product for both input and reference would
    be circular; reference must be independent of the satellite input.
  - Cloud-free scene availability biases epochs toward clear-sky
    conditions; nourishment and storm episodes (below) can dominate
    endpoint change at specific transects/epochs.

## 5. Proposed baseline
- Baseline method (not necessarily deep learning):
  The Phase 1 deterministic baseline already implemented: validate and
  normalize shoreline observations, attach nearest-in-time tide context
  (no tide correction, datum verbatim), then per transect compute
  endpoint displacement (last − first cross-shore distance) and rate =
  displacement / observed span in Julian years (365.25 days). No model
  or forecast is involved.
- Input features:
  Transect id, tz-aware observation time, position, sensor, product +
  product_version, cross-shore distance, optional scene/cloud/
  confidence/quality/uncertainty/station fields; tide station, time,
  height, datum.
- Output / target:
  `OBSERVATION` records (is_forecast=false) and per-transect
  `INDICATOR` records with n observations, first/last times,
  displacement, rate (null if span is 0), sensor mix, and tide status
  counts. Confidence is preserved verbatim; no numeric confidence is
  invented.
- Evaluation metric(s):
  Against P04-REF-01 once acquired: position differences at matched
  transects/epochs and displacement differences over matched spans,
  reported with the reference's own uncertainty. No metric is computed
  in Phase 1 because no reference exists yet.
- Train/validation/test split strategy:
  Not applicable to a measurement baseline. When real data arrives,
  transects/epochs must be split so that any future model tuning never
  touches the reference epochs used for reported validation.

## 6. Risks and limitations
- Known scientific limitations:
  - Endpoint rates assume the first/last epochs represent the span;
    they are not regressions and carry no uncertainty adjustment.
  - **Beach nourishment confounder:** nourishment episodes at Duck in
    2017 and 2023 are reported in the owner-approved pilot brief. Their
    dates, footprints, and placement volumes are **TO VERIFY** against
    primary sources; until then, endpoint change near Duck across
    those years must not be attributed to natural shoreline movement.
  - **Inlet confounder:** inlet migration and inlet-adjacent dynamics
    along the Duck→Hatteras reach can move local shorelines
    independently of reach-wide trends; magnitude and affected
    transects are **TO VERIFY** and are not modeled in Phase 1.
  - Storm impacts, sensor/product changes between Landsat generations,
    and mixed-sensor transects can all masquerade as shoreline change.
- Coverage gaps / cloud / sensor limitations:
  Optical shoreline extraction is cloud-limited; the pipeline flags
  high cloud cover as a warning only. Real-product cloud/QA behavior
  and usable scene density over 2015–2025 are **TO VERIFY**.
- Compute/storage requirements: negligible for the CSV Phase 1
  pipeline; real imagery volumes are **TO VERIFY** after product pinning.
- Licensing or access concerns:
  - USGS EarthExplorer login is required to download (**VERIFIED
    2026-12-14**); registration approval is pending. No credentials
    are stored in this repository.
  - Licenses for all four register rows are unverified (`unknown`);
    attribution/terms are **TO VERIFY** before any real-data use.
  - Tide datum for station 8651370 is not yet extracted; mixing datums
    without conversion discipline would corrupt heights, so Phase 1
    carries datum verbatim and applies no correction.

## 7. Recommendation
CONDITIONAL — the synthetic Phase 1 pipeline proceeds now; real Landsat
acquisition is blocked pending (a) USGS registration approval, (b)
pinning the exact Landsat (and MODIS, if used) product/version and its
terms, and (c) identifying and verifying the independent reference
dataset (P04-REF-01) including spatial/temporal alignment. Supporting
evidence: EarthExplorer's login requirement is verified but no download
was possible; the NOAA Duck station page exists but its datum/series
remain unextracted; the only rate-like context (several ft/yr) is
secondary (Wikipedia) and is used nowhere quantitatively. Everything
beyond those facts is TO VERIFY at the audit-with-access stage.

## 8. Reviewer notes
**Reviewer:** TO VERIFY (independent review pending)
**Review date:** TO VERIFY
**Required changes:** Confirm, at audit-with-access: pinned Landsat and
MODIS products/versions with terms; NOAA 8651370 datum and series
characteristics; identified independent reference dataset with
alignment evidence; primary-source verification of the Duck
nourishment episodes (reported 2017/2023) and inlet effects along the
pilot reach; and replacement of the secondary shifting-rate context
with primary measurements or its removal.

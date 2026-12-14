# SCIENTIFIC METHODOLOGY — Project 04 Coastal Intelligence (Phase 2)

**Status:** DRAFT (P2-06, 2026-12-14)
**Pilot:** Outer Banks, NC — Duck → Hatteras, 2015–2025
**Supersession note:** This document does not modify the CONDITIONAL verdict in
`submissions/sumit-coastal/DATA_AUDIT.md`. Register rows are unchanged until an
approved register-edit batch (see `PRODUCT_DECISIONS.md`). It materializes the
P2-05 architect methodology decisions; it creates no artifact, acquires no
data, and freezes no value that is marked TO-CONFIRM-AT-ACCESS.

> Evidence grades: **VERIFIED-S0** (S0 research pass, 2026-12-14),
> **PROPOSED** (architect decision), **TO-VERIFY** (confirm at access),
> **TO-CONFIRM-AT-ACCESS** (freeze from real samples at S1). Every
> quantitative-sounding item carries its grade. No numeric uncertainty,
> threshold, spacing value beyond the stated candidates, or season boundary
> is asserted here.

## 1. Shoreline definition

- The shoreline is the **instantaneous land/water threshold crossing along a
  transect at `SCENE_CENTER_TIME`** (epoch time; tz-aware per
  `PRODUCT_DECISIONS.md` D1). **PROPOSED** definition.
- Tide is **recorded, not corrected**: the nearest Duck tide record is
  attached as context (see `PRODUCT_DECISIONS.md` D3 and
  `TIDE_VALIDATION.md`); no tide correction is applied to any position.
- It is **NOT the vegetation line**. Any vegetation-line reference product is
  therefore not a waterline reference (see `REFERENCE_ASSESSMENT.md`).
- `cross_shore_distance_m` is **signed along the seaward azimuth, positive
  seaward**, continuing the Phase 1 sign convention (`pipeline.py` docstring:
  "positive = seaward of the transect origin").

## 2. Transect architecture

Per the P2-05 §4 process (**PROPOSED** throughout unless graded otherwise):

- **Anchors:** owner-search anchors at Duck and Hatteras, plus scene
  footprints from the test-season inventory (values
  **TO-CONFIRM-AT-ACCESS**).
- **Baseline preference order:**
  1. Independent reference polyline, if unblocked (currently blocked —
     `BLOCKED_PENDING_REFERENCE`, see `REFERENCE_ASSESSMENT.md`).
  2. Otherwise, a documented reference-scene waterline smoothed by a named,
     recorded algorithm — **geometry only, never validation**. The algorithm
     name/recording is **TO-CONFIRM-AT-ACCESS**; no algorithm is asserted here.
- **Origins:** placed at frozen spacing along the baseline.
- **Azimuth:** local normal to the baseline, oriented seaward. Acceptance
  test: `azimuth · (baseline→water) > 0` for every transect; a transect
  failing this is rejected, not silently flipped.
- **Spacing candidates:** `{250 m, 500 m}`, frozen at S1
  (**TO-CONFIRM-AT-ACCESS**). Default if feasibility is equal: **500 m**
  (rationale: fewer, better-supported transects preferred over denser
  coverage the epoch feasibility gate cannot sustain — a stated rationale,
  not a measurement). The 250 m / 500 m figures are candidate values from
  the decision summary, frozen only at S1.
- **Multi-path geography:** the transect set is defined by geography across
  all covering paths; **no mosaicking in v1**. **PROPOSED.**
- **IDs:** `P04v1-T####`, sequential, **never reused** (a retired ID is
  never recycled for a different transect). **PROPOSED.**
- **Artifact (future, not created now):**
  `projects/04-coastal/transects/transect_set_v1.csv` +
  `transect_set_v1_manifest.json` — **TO-CONFIRM-AT-ACCESS** (path as named
  in the decision summary; creation requires the S1 gate).
- **Immutability/versioning:** once frozen, a transect-set version is
  immutable; any geometry change is a new version with a new manifest, never
  an in-place edit. **PROPOSED.**

## 3. Epoch design

- **Fixed season window:** frozen at S1 from the real inventory; boundaries
  and rationale are recorded then. **No boundary is asserted in this draft**
  (the only window asserted anywhere is the pilot window 2015–2025 from
  `DATA_AUDIT.md`). **TO-CONFIRM-AT-ACCESS.**
- **Feasibility gate:** ≥3 usable epochs per transect, which by construction
  gives ≥2 same-season pairs. A transect below the gate is excluded from
  change indicators (consistent with the Phase 1 limitation: "Transects
  with fewer than two valid epochs are retained as observations but excluded
  from change indicators", `pipeline.py` ~L709–710). **PROPOSED.**
- **Exclusions:** pilot-marked in the manifest at S1; scenes are always
  retained and logged — an exclusion is a flag, never a deletion.
  **PROPOSED.**

## 4. QA masking (exact bits, from verified QA_PIXEL)

From the S0-verified QA_PIXEL bit definitions (**VERIFIED-S0**):

A pixel is **unusable** if any of these bits is set:

| Bit | Meaning |
|---|---|
| 0 | Fill |
| 1 | Dilated Cloud |
| 2 | Cirrus |
| 3 | Cloud |
| 4 | Cloud Shadow |
| 5 | Snow |

- DN `0` is excluded **pre-scale** (see `PRODUCT_DECISIONS.md` D1).
- Bits 6/7 and `SR_QA_AEROSOL` bit 2 are **diagnostics only** — they never
  mask a pixel in v1.
- Confidence pairs in bits 8–15 are **unused in v1** pending re-verification
  (**TO-VERIFY**).
- The usable-fraction parameter (minimum usable fraction of a transect /
  scene) is frozen at S1. **No value is asserted here**
  (**TO-CONFIRM-AT-ACCESS**).

## 5. Water index — evaluation plan (no superiority asserted)

- **Candidates:** NDWI vs MNDWI. **No superiority is asserted** for either.
- **Band mapping:** **TO-VERIFY** from real MTL records at access (band
  numbers are not asserted here).
- **S1 selection criteria** (each scored on real samples, recorded in the
  S1 freeze):
  1. Land/water separability on pilot samples.
  2. Cross-date and Landsat 8 / Landsat 9 stability.
  3. Wet-sand and turbidity artefacts.
  4. Threshold-sensitivity width (how far the crossing moves per threshold
     step — see §6).
  5. Same-date overlap agreement between covering scenes.
- **Outcome:** exactly one index is frozen as primary for v1; the other is
  carried as a sidecar sensitivity only. **PROPOSED.**

## 6. Threshold

- **Candidates:** fixed threshold vs per-scene adaptive (Otsu-class),
  evaluated at S1 on real samples. **TO-CONFIRM-AT-ACCESS.**
- Exactly **one** primary method is frozen **before** production runs.
- **Mandatory sensitivity:** at pre-registered offsets, defined **before**
  endpoint outcomes are examined. Offset values are **not asserted here**
  (pre-registration at S1, **TO-CONFIRM-AT-ACCESS**).
- Adaptive per-scene threshold values, when used, go to the sidecar — never
  overwritten into the primary record.
- **Sub-pixel interpolation** of the crossing is an option decided on sample
  evidence at S1 (**TO-CONFIRM-AT-ACCESS**); not assumed in v1.

## 7. Uncertainty outline (no numbers asserted)

Sources to be carried into a future sidecar/report (the Phase 1 pipeline
computes **none** of these — `pipeline.py` limitations: rates are "not
adjusted for measurement uncertainty"):

1. **MTL geometric RMSE** — field names **TO-VERIFY** from real MTL at
   access; no field name or value is asserted here.
2. **Threshold-sensitivity spread** — from the mandatory sensitivity runs
   (§6); spread values **TO-CONFIRM-AT-ACCESS**.
3. **Pixel quantisation** — 30 m pixel (**VERIFIED-S0**).

- **Combination:** root-sum-square (RSS) is **proposed**; confirm or replace
  at S1 (**TO-CONFIRM-AT-ACCESS**).
- **Endpoint propagation (proposed formulas, no values):**
  `u_disp = sqrt(u_last² + u_first²)` and
  `u_rate = u_disp / span_years`, with `span_years` in Julian years
  (365.25 days — consistent with Phase 1 `DAYS_PER_YEAR = 365.25`).
- **Status:** pipeline `INDICATOR` records compute none of this; uncertainty
  appears in sidecar/report outputs only, until an authorized pipeline
  change. Output remains observations + endpoint change only — not a
  forecast (`pipeline.py` ~L695–701).

## 8. Sensor handling (Landsat 8 / Landsat 9)

- Landsat 8 is 12-bit and Landsat 9 is 14-bit (**VERIFIED-S0**).
- Surface-reflectance scaling (D1) handles the difference; **raw DN values
  are never compared** across sensors.
- S1 evaluation is **stratified by sensor** (separability, stability,
  overlap agreement scored per sensor before any pooling).
- A sensor offset found at S1 becomes a **recorded amendment** — never
  silent pooling of the two sensors. **PROPOSED.**
- `confidence` is a **categorical** value, **frozen at S1** and **preserved
  verbatim** thereafter (Phase 1 limitation, `pipeline.py` ~L714–715: "no
  numeric confidence is invented"). Vocabulary: **TO-CONFIRM-AT-ACCESS**.

## 9. Confounders

- **Beach nourishment:** episodes at Duck in 2017 and 2023 are reported in
  the owner-approved pilot brief (**TO-VERIFY**; see `DATA_AUDIT.md` §6).
  Workflow: primary-source verification → confounder register entry →
  frozen `quality_flag` vocabulary (values frozen at S1,
  **TO-CONFIRM-AT-ACCESS**). Until verified and flagged, endpoint change
  near Duck across those years **must not be attributed to natural
  shoreline movement** (`DATA_AUDIT.md` §6; `pipeline.py` ~L711–713).
- **Inlet-adjacent dynamics:** a distinct `quality_flag` (vocabulary frozen
  at S1); inlet-adjacent transects are flagged, not modeled in v1.
  Affected transects/epochs **TO-VERIFY**.
- **Ambiguous / multiple crossings:** along a transect with multiple
  land/water crossings (e.g. washover, inlet channels), the crossing is
  **flagged and excluded** per the frozen rule (**TO-CONFIRM-AT-ACCESS**);
  no crossing is silently picked.
- Storms and other confounders are **not modeled** in v1; endpoint change
  must not be attributed to a single cause from this output alone
  (`pipeline.py` ~L711–713).

Next gate: S1 access-stage approval — freeze, from real samples only: season window + rationale, spacing (250 m vs 500 m), usable-fraction parameter, water index + threshold method + pre-registered sensitivity offsets, sub-pixel decision, RSS confirm/replace, MTL RMSE field names, confidence/`quality_flag` vocabularies, and the transect-set artifact; persistence of this draft is already approved, but no freeze, acquisition, or code change is authorized by it.

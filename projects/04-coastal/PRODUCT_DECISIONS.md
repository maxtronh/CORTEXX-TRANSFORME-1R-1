# PRODUCT DECISIONS — Project 04 Coastal Intelligence (Phase 2)

**Status:** DRAFT (P2-06, 2026-12-14)
**Pilot:** Outer Banks, NC — Duck → Hatteras, 2015–2025
**Supersession note:** This document does not modify the CONDITIONAL verdict in
`submissions/sumit-coastal/DATA_AUDIT.md`. Register rows are unchanged until an
approved register-edit batch (§ Register-edit batch, future single approval,
NOT applied). It materializes the P2-05 architect decisions; it is not an
acquisition authorization and authorizes no install, download, or edit.

> Evidence grades used throughout: **VERIFIED-S0** (verified in the S0
> research pass, 2026-12-14), **PROPOSED** (architect decision, not yet
> verified at access), **TO-VERIFY** (must be confirmed at the access stage),
> **TO-CONFIRM-AT-ACCESS** (value/mechanism to be frozen from real samples at
> S1/access). No value, coordinate, threshold, URL, or rate is asserted here
> beyond its grade.

## Decision D1 (amended 2026-12-15) — Landsat product pin (PROPOSED)

> Provenance: L2SR-only pin amended to L2SP-default by architect decision
> record (scientific decision review, 2026-12-15) following dry-run
> discovery evidence that corridor candidates are delivered as L2SP;
> amendment text approved by owner 2026-12-15. Status remains
> **PROPOSED** — upgrade gate (a)–(e) below still applies in full. This
> amendment authorizes no download and no register change.

- **Product level:** Landsat Collection 2 Level-2 **L2SP**
  (`PROCESSING_LEVEL=L2SP`, LaSRC surface reflectance co-delivered with
  surface temperature) is the default v1 bundle. The pinned product
  actually used by the shoreline workflow is the SR band set
  (`SR_B1`–`SR_B7`) plus QA bands (`QA_PIXEL`, `QA_RADSAT`,
  `SR_QA_AEROSOL`); ST bands (`ST_*`) are present in the bundle but are
  **ignored by allowlist and must not enter shoreline extraction**.
  **PROPOSED** (rendition evidence; USGS-primary TO-VERIFY — usgs.gov
  returned 403/empty in S0 and again in the 2026-12-15 review).
- **Mixing prohibition:** L2SP and L2SR are never silently mixed. Default
  inventory is L2SP. An L2SR scene may enter only as a named, recorded
  exception with rationale, after MTL confirmation that SR algorithm
  source, scaling, and QA definitions match the frozen values; any
  pooling across levels for change indicators requires a recorded S1
  pooling assessment, failing closed on mismatch. **PROPOSED.**
- **Scaling (VERIFIED-S0 via NASA/GEE rendition; USGS-primary
  re-confirmation pending):** scale factor `0.0000275`, offset `−0.2`;
  valid DN range `1–65455`; DN `0` (fill) is excluded before scaling.
  Grades: values **VERIFIED-S0** (secondary NASA/GEE rendition);
  USGS-primary confirmation **TO-VERIFY**.
- **Tier:** Tier T1 is the default. Tier T2 is a recorded-exception only,
  with MTL RMSE preserved in the sidecar manifest (mechanism
  **TO-CONFIRM-AT-ACCESS**). **PROPOSED.**
- **CSV field mapping (shoreline CSV → pipeline contract fields in
  `connector.py`/`pipeline.py`):**

  | CSV field | Source | Grade |
  |---|---|---|
  | `sensor` | `SPACECRAFT_ID` + `SENSOR_ID` | PROPOSED |
  | `product` | `PROCESSING_LEVEL` | PROPOSED |
  | `product_version` | collection + `PROCESSING_SOFTWARE_VERSION` | PROPOSED |
  | `scene_id` | `LANDSAT_PRODUCT_ID` | PROPOSED |
  | `cloud_cover_pct` | `CLOUD_COVER_LAND`, fallback `CLOUD_COVER` (fallback frozen at S1) | TO-CONFIRM-AT-ACCESS |
  | `observed_at` | `SCENE_CENTER_TIME`, timezone-aware | TO-CONFIRM-AT-ACCESS |

- **Sidecar recording per scene (required):** `PROCESSING_LEVEL`,
  `LANDSAT_PRODUCT_ID`, `PROCESSING_SOFTWARE_VERSION`,
  `ALGORITHM_SOURCE_SURFACE_REFLECTANCE`, `WRS_PATH`/`WRS_ROW`,
  `TARGET_WRS_PATH`/`TARGET_WRS_ROW`, `COLLECTION_CATEGORY`,
  `CLOUD_COVER`, `CLOUD_COVER_LAND`, `SCENE_CENTER_TIME`, and the full
  MTL record.
- **Access route:** owner-manual EarthExplorer first (login requirement
  **VERIFIED 2026-12-14** in `DATA_AUDIT.md`). Scripted routes are later and
  require separate approval. Discovery catalogs are not the pinned product.
  **PROPOSED.**
- **Path/row procedure:** 1. Owner search with Duck and Hatteras anchors.
  2. Export the test-season scene list. 3. Record `WRS_PATH`/`WRS_ROW` +
  target per scene. 4. Take the minimal covering set (actual footprints,
  not bboxes, at access). 5. Deduplicate by `LANDSAT_PRODUCT_ID`, never by
  date. 6. Log same-date overlaps. Dry-run discovery evidence (2026-12-14,
  metadata-only, no download): WRS paths 013/014 rows 035/036 returned for
  the pilot bbox; the 014/036 scene does not cover Duck — candidate
  `LC08_L2SP_014035_20190922_20200826_02_T1` is recorded in the review as
  recommended single-scene smoke candidate **pending separate download
  GO + size verification** (not authorized by this amendment).
  **PROPOSED.**
- **Upgrade VERIFY → pinned requires ALL of:** (a) USGS-primary evidence
  archived and dated; (b) ≥1 real MTL per sensor (L8 and L9) matching the
  pinned SR scaling, QA, and algorithm-source values; (c) path/row +
  actual-footprint coverage evidence for the full corridor; (d) terms
  verified; (e) an approved register batch. Until all five hold, the pin
  stays **PROPOSED**. An availability gap at access remains a **STOP**
  plus amendment by decision record.

## Decision D2 — MODIS dropped from Phase 2 v1

- **Status:** **DROPPED** from Phase 2 v1. Rationale (architect decision,
  **PROPOSED** basis): 500 m cannot locate a 30 m waterline; MOD09GA /
  MCD43A4 have no documented shoreline purpose; MCD43A4 16-day modeling
  breaks `observed_at`; scaling/QA unverified (**TO-VERIFY**, not pursued).
  The 500 m / 30 m / 16-day figures are carried as stated in the P2-05
  decision summary, not re-derived here.
- **Permitted if reinstated:** sidecar cloud-context only. **PROPOSED.**
- **Prohibited:** shoreline position, epoch filling, validation, and
  `sensor=MODIS` in the shoreline CSV. **PROPOSED.**
- **Terra note:** Terra ceased 2026-12-01 (as recorded in S0,
  **VERIFIED-S0**); historical 2015–2025 coverage is unaffected; no
  post-2025 continuity assumption is made.

## Decision D3 — NOAA tide provisional scope (summary)

Full detail is in `TIDE_VALIDATION.md`; summarized here only:

- Duck station 8651370 only, nearest-time context, provisional.
- The tide record is **not** station-matched, **not** corrected, and **not**
  representative at Hatteras. (Pipeline limitation, `pipeline.py` ~L702–708:
  tide joined by nearest time only, not matched by `station_id`.)
- The metadata step is gated (separate approval; see `TIDE_VALIDATION.md`).
- The ≤60 min tolerance is retained pending a real sample
  (**TO-CONFIRM-AT-ACCESS**).
- The station-matched trigger is defined in `TIDE_VALIDATION.md`.
  Grades: system behavior **VERIFIED-S0**; station-specifics
  **TO-VERIFY** / **TO-CONFIRM-AT-ACCESS**.

## Decision D4 — Reference blocked

Canonical wording: **BLOCKED_PENDING_REFERENCE** (full text in
`REFERENCE_ASSESSMENT.md`). No validation claim is permitted while this
holds.

## Decision D5 — Dependency direction

- **Recommended:** `rasterio` (license and wheel availability
  **TO-VERIFY** at pin time).
- **Fallback:** GDAL.
- **Rejected for v1:** `xarray` + `rioxarray`.
- **Pinning:** via a future file `projects/04-coastal/requirements-phase2.txt`
  (not created by this document set).
- **Failure mode:** import failure must fail closed (non-zero exit / explicit
  error; no silent fallback path).
- This document set authorizes **no install**. Grades: **PROPOSED**,
  pending pin-time verification.

## Register-edit batch (future single approval — NOT applied)

No register row is edited by this document. A future single approved batch
will carry:

| Row | Future edit |
|---|---|
| LANDSAT-01 | Pin wording/status conditions per D1 (upgrade criteria (a)–(e)) |
| MODIS-01 | Dropped status + `date_accessed` correction (audit says not accessed) |
| TIDE-01 | System-verified / station-TO-VERIFY wording per `TIDE_VALIDATION.md` |
| REF-01 | `BLOCKED_PENDING_REFERENCE` per `REFERENCE_ASSESSMENT.md` |
| `PROJECT_REGISTER.csv` P04 row | Only when justified by the approved batch |

## Not-touched list

- `submissions/sumit-coastal/DATA_AUDIT.md` (CONDITIONAL verdict unchanged)
- All dataset/project registers (until the approved batch above)
- `PROJECT_MEMORY/*`, the `wip/cortexx-p04` worktree, and every Phase 1 file
  (`pipeline.py`, `connector.py`, fixtures, tests) — read-only context

## Governance header

Sequential execution per `PROJECT_MEMORY/HANDOVER.md` (D-009/D-010):
architect → researcher → implementation → tester → reviewer →
security-auditor; `parallel_execution_allowed=false`. Persistence of this
draft was approved for drafting (P2-06); access-stage freezes, the pin
upgrade, and the register batch each still require their own approval.

Next gate: approval of the S0→S1 access-stage plan (Landsat test-season inventory via owner-manual EarthExplorer, MTL capture, and the freezes listed in `SCIENTIFIC_METHODOLOGY.md` / `TIDE_VALIDATION.md`); no acquisition, install, or register edit is authorized by this draft.

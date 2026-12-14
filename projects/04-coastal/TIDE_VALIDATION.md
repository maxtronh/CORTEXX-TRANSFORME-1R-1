# TIDE VALIDATION — Project 04 Coastal Intelligence (Phase 2)

**Status:** DRAFT (P2-06, 2026-12-14) — skeleton/checklist; no field below is
filled from a real sample yet.
**Pilot:** Outer Banks, NC — Duck → Hatteras, 2015–2025
**Supersession note:** This document does not modify the CONDITIONAL verdict in
`submissions/sumit-coastal/DATA_AUDIT.md`. Register rows are unchanged until an
approved register-edit batch (see `PRODUCT_DECISIONS.md`). It materializes the
P2-05 architect tide decisions (Decision D3, summarized in
`PRODUCT_DECISIONS.md`); it authorizes no access.

> Evidence grades: **VERIFIED-S0** (S0 research pass, 2026-12-14),
> **SYSTEM-verified** (NOAA system documentation, S0), **PROPOSED**,
> **TO-VERIFY**, **TO-CONFIRM-AT-ACCESS**. Blank fields in §3 are completed
> only from a real, authorized sample at access.

## 1. Provisional scope (architect wording, transcribed)

Duck station 8651370 only, nearest-time context — **not station-matched, not
corrected, and not representative at Hatteras**. NOAA cautions on datum
extrapolation away from the station (**VERIFIED-S0**, NOAA system
documentation): a Duck datum/height must not be extrapolated along the
Duck→Hatteras reach as if locally measured.

Pipeline basis (`pipeline.py` ~L702–708): tide context is the nearest tide
record within the configured delta; no tide correction is applied;
`tide_height_m` is never converted between datums (`tide_datum` preserved
verbatim); the join is by nearest time only and **not matched by
`station_id`** — a multi-station tide file may attach a different station's
record. That limitation stands until the station-matched trigger (§4) fires
under an authorized pipeline change.

## 2. What is already established

| Item | Grade |
|---|---|
| Station 8651370 (Duck) page exists | VERIFIED (2026-12-14, `DATA_AUDIT.md` — existence only) |
| System products/intervals documented by NOAA (see §3) | SYSTEM-verified (S0) |
| QA flag vocabularies (see §3) | SYSTEM-verified (S0) |
| Terms: public domain | VERIFIED-S0 (re-confirm at access) |
| Station datum values, units as served, series span, sentinel | TO-VERIFY / TO-CONFIRM-AT-ACCESS |

## 3. Verification checklist (complete at access; blanks are intentional)

| # | Field | Expected / rule | Grade | Value at access |
|---|---|---|---|---|
| 1 | Station identity, name, coordinates | Observed from the station's own metadata response; no coordinate asserted here | TO-CONFIRM-AT-ACCESS | _blank_ |
| 2 | Datum value(s) published | Single datum set per file, preserved verbatim; no conversion | TO-VERIFY | _blank_ |
| 3 | Units | Metric request only in v1; any unit conversion is **prohibited** | PROPOSED (rule) | _blank_ |
| 4 | Products offered | Record exactly what the station serves | TO-VERIFY | _blank_ |
| 5 | Documented intervals | 6-min `water_level` / hourly `hourly_height` are SYSTEM-verified; the station's actual offerings TO VERIFY | SYSTEM-verified / TO-VERIFY | _blank_ |
| 6 | Series span vs pilot epochs | Must cover the pilot epochs actually used (2015–2025 window) | TO-CONFIRM-AT-ACCESS | _blank_ |
| 7 | QA flags | `t/v/s/f/q`; preliminary `O/F/R/L`, verified `I/F/R/T` (SYSTEM-verified vocabulary; station usage TO-VERIFY) | SYSTEM-verified | _blank_ |
| 8 | Missing-value sentinel | Identify from a real sample; the adapter excludes and counts sentinels (never passes them through) | TO-CONFIRM-AT-ACCESS | _blank_ |
| 9 | Terms | Public domain (VERIFIED-S0); re-confirm at access and record the re-confirmation date | VERIFIED-S0 / TO-VERIFY | _blank_ |

No URL, coordinate, datum value, or sentinel value is asserted in this draft.

## 4. Gated steps

1. **Metadata step (separate approval required).** Named, documented
   resources only; metadata-only (no series download); the output file is
   named in the approval. Completes §3 rows 1–5, 7, 9 as far as metadata
   allows.
2. **Series step (separate approval required).** Documented length limits
   respected, chunking declared, provenance recorded per chunk. Completes
   §3 rows 6 and 8 from the real sample.
3. **Tolerance:** ≤60 min retained pending the sample
   (**TO-CONFIRM-AT-ACCESS**). The actual `tide_delta_minutes` per attach is
   reported, not assumed.
4. **Station-matched trigger:** if the tide file contains **≥2 stations**,
   OR any use goes **beyond Duck-applicability**, then station assignment
   plus an authorized pipeline change are required **before** such records
   are used. Until then: Duck-only tide CSV + the station-blind limitation
   verbatim (§1) in every output/report.

## 5. Acceptance checks (all must pass before any tide CSV is used)

- [ ] Datum non-blank, verbatim, and a **single** datum set per file.
- [ ] Height unit proven **metres** from metadata/request log (metric
      request only; no conversion performed or implied).
- [ ] All timestamps timezone-aware.
- [ ] Sentinel/missing values excluded **pre-CSV** and counted in the
      manifest (count recorded; sentinel value recorded from the sample).
- [ ] ±30 m plausibility bound applied as a **validity bound ≠ datum
      range** (it is the pipeline's MAX_ABS_TIDE_HEIGHT_M credibility bound,
      not a statement about the station's datum or tidal range).
- [ ] No conversion and no correction anywhere in the path
      (datum verbatim; height as served).

Next gate: separate approval for the metadata step (named documented resources, metadata-only, output file named in the approval), then separate approval for the series step; this draft authorizes neither.

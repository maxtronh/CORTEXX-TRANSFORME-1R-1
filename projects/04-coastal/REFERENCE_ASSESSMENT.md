# REFERENCE ASSESSMENT — Project 04 Coastal Intelligence (Phase 2)

**Status:** DRAFT (P2-06, 2026-12-14)
**Pilot:** Outer Banks, NC — Duck → Hatteras, 2015–2025
**Supersession note:** This document does not modify the CONDITIONAL verdict in
`submissions/sumit-coastal/DATA_AUDIT.md`. Register rows are unchanged until an
approved register-edit batch (see `PRODUCT_DECISIONS.md`, Decision D4). It
materializes the P2-05 architect reference decision; it identifies no new
dataset and authorizes no access.

> Evidence grades: **VERIFIED-S0** (S0 research pass, 2026-12-14),
> **VERIFIED** (quote/fact checked in S0), **PROPOSED**, **UNKNOWN**
> (investigated or attempted in S0 but not established), **TO-VERIFY**.

## 1. Canonical status wording (verbatim)

> “P04-REF-01: BLOCKED_PENDING_REFERENCE — no independent per-epoch reference
> identified or verified as of 2026-12-14; S0 investigation incomplete due to
> access failures (403/transport/search HTTP 402), which is not proof of
> absence. Validation claims prohibited; no validation metric computed.”

This wording is the register/status text for REF-01 in the future approved
batch (`PRODUCT_DECISIONS.md`); it is not applied by this draft.

## 2. The eleven criteria (§9)

A candidate reference must carry **evidence for all eleven** criteria below
(each criterion is PASS only with cited evidence, otherwise the block stays).
The criteria are the reference requirements stated in `DATA_AUDIT.md`
(§2 P04-REF-01 fields and §4 alignment requirements), enumerated:

| # | Criterion | Evidence required |
|---|---|---|
| 1 | Provider, dataset/product name, and version/collection identified | Official landing page / API documentation |
| 2 | Access route and authentication requirements documented | Documented route; no credential assumed |
| 3 | Usage terms, citation, and attribution verified | Terms text archived and dated |
| 4 | Spatial coverage includes the Duck→Hatteras pilot reach | Coverage extent from primary documentation |
| 5 | Spatial resolution / locations compatible with the transect set | Transect-compatible locations, not just reach-wide extent |
| 6 | Temporal coverage overlaps the pilot epochs used (2015–2025) | Per-epoch availability over the epochs actually used |
| 7 | Variable is per-epoch shoreline **waterline** position | Position variable matches the target (not a vegetation line, rate-only, or proximity product) |
| 8 | Units and CRS documented | Units/CRS from primary documentation |
| 9 | Uncertainty documented per position | Stated uncertainty, usable in comparisons |
| 10 | Datum/tide handling documented and alignable | Alignment of transects, epochs, units, CRS, datum/tide handling evidenced, not assumed |
| 11 | Independence from the satellite input | Reference not derived from the same Landsat imagery/product (circularity excluded; `DATA_AUDIT.md` §4) |

File/API format and a real sample are recorded with criteria 2/11 evidence
at access (**TO-VERIFY** until then).

## 3. Candidate matrix (S0 outcomes)

| Candidate class | Disposition | Basis (grade) |
|---|---|---|
| NC DCM long-term shoreline-change rates | **REJECTED** as validation reference | Target is a vegetation line, not the waterline — **VERIFIED** S0 quote in `DATA_AUDIT.md` context; rates are 50-year rates with not-predictive / <20 yr warnings (**VERIFIED-S0** as reported); independence **UNKNOWN** (source PDF unextractable in S0) |
| NC DCM inlet products | **REJECT** (class) | Inlet products as a class rejected in S0 (basis as recorded in the P2-05 summary; no product-level evidence asserted here) |
| USGS / USACE / FEMA / academic sources | **UNKNOWN** | Not established in S0: sources blocked (403/transport) or unfetched (search HTTP 402) — reason per class as recorded in §1 |
| Landsat-derived products | **REJECT by design** | Circular: the same imagery/product as input cannot validate itself (`DATA_AUDIT.md` §4) |

### NC DCM long-term rates — permitted and prohibited uses

- **Permitted:** context-citation only, carrying its warnings (50-year,
  vegetation-line, not-predictive / <20 yr) verbatim with any citation.
- **Prohibited validation uses:** position comparison at any transect/epoch;
  displacement/rate comparison over any span; use as epoch filling; use as
  transect-baseline validation; any statement that satellite positions were
  "validated against NC DCM rates". Independence remains **UNKNOWN**, so no
  independence claim may be made either.

## 4. Retry plan

- **When:** when search/access tooling is available again (the S0 failures in
  §1 are tooling/access failures, not findings of absence).
- **Targeted classes:** (a) USGS and USACE per-epoch shoreline/survey
  products for the Outer Banks; (b) FEMA coastal products only where a
  per-epoch waterline variable is documented; (c) academic per-epoch
  survey datasets with primary documentation. Landsat-derived classes are
  not retried (rejected by design, §3).
- **Scoring rule:** all eleven criteria (§2) PASS **with evidence**, or the
  `BLOCKED_PENDING_REFERENCE` wording (§1) stays. A partial pass is recorded
  as UNKNOWN per criterion, never rounded up.
- **Riding along:** primary-source verification of the Duck nourishment
  episodes reported for 2017/2023 (**TO-VERIFY**; `DATA_AUDIT.md` §6) is
  verified in the same retry pass, feeding the confounder register and
  frozen `quality_flag` vocabulary (see `SCIENTIFIC_METHODOLOGY.md` §9).

## 5. Consequence (descriptive only)

While `BLOCKED_PENDING_REFERENCE` holds, Phase 2 output is **descriptive
only**: per-epoch shoreline observations and endpoint change indicators over
the observed span (`pipeline.py` limitations, ~L695–716), with **no
validation claim, no validation metric, and no accuracy statement**. The S0
incompleteness is not proof that no reference exists; it is proof only that
none was identified or verified as of 2026-12-14.

Next gate: approval of a renewed reference search (when search/access tooling is restored) scored against the eleven criteria in §2, plus the nourishment primary-source verification riding along; until a candidate passes all eleven with evidence, the canonical wording in §1 stands and register REF-01 remains unchanged.

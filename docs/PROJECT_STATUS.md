# PROJECT STATUS — CORTEXX TRANSFORMERS

## Current Sprint 2C.4 baseline (2026-12-09)

**Canonical authority:** [`docs/PROJECT_REGISTER.csv`](PROJECT_REGISTER.csv) + [`data_registry/DATASET_REGISTER.csv`](../data_registry/DATASET_REGISTER.csv); source `819856721bc1c1f7e3f9de3e9866a2700ea399c7`. Projects **20**; datasets **8**; project register **24**; dataset register **26**; `status` last + name unchanged; currently `conditional` ×8. P01/P07 `IMPLEMENTED`; P01/P07 `TESTED`; P01/P02/P06/P07 `DATA_AUDITED`; other **16** documentation-only/data-audit-pending; no scientific validation; no `VALIDATED`, `QUANTIFIED`, `REVIEWED`, `INTEGRATED`, `MERGED_TO_MAIN`, `SCIENTIFICALLY_VALIDATED`. P06 historical Delhi NO-GO separated from current CONDITIONAL; P07 strictly descriptive-only; retained Sentry/PHA outputs require JPL-source + no P07 impact-probability/warning/predictive/operational claim. Conditional/unknown/no are explicit. Local dashboard implementation; no push/PR/merge/scientific promotion.

**Sprint 2C.4 additive rendering:** canonical project + dataset tables/cards; verbatim + qualification labels; evidence/provenance; safe unavailable/malformed/stale/missing/unknown states; responsive dark theme preserved. `PROJECT_MEMORY`, historical submissions, scientific core, generated outputs, and pre-existing untracked work aren't rewritten.

---

## Historical snapshot — superseded where inconsistent (original as-of 2026-11-28)

# PROJECT STATUS — CORTEXX TRANSFORMERS

**As of:** 2026-11-28 (Sprint 2.1.3 CLOSED)
**Verified baseline:** `f390afea9e47b9b05688379f7e67ceeeba92c213`
**Branch:** `feat/scientific-data-pipeline-sprint-2`
**HEAD:** `44a62cb Publish NASA 20X CORTEXX project baseline`
**Working tree:** Sprint 2 artifacts untracked (not committed)
**Overall status:** VERIFIED (offline) — Sprint 2.1.3 closed at f390afe; live FIRMS retrieval PENDING/UNVERIFIED

---

## 1. What is verified

| Area | State | Evidence |
| --- | --- | --- |
| Repository layout | 20 project directories under `projects/` | directory listing |
| Project registration | 20 rows in `docs/PROJECT_REGISTER.csv`; 20 entries in `data/registry/dataset_registry.json` → `dataset_registry.projects` | parsed both files |
| Shared ingestion package | Imports successfully: `configuration`, `exceptions`, `connectors`, `validation` | `py -c "import ..."` |
| Validation engine | `ValidationEngine`, `ValidationResult`, `ValidationIssue`, `DatasetValidationResult` present and importable | source read + import |
| HTTP connector | Imports; JSON-only response handling | source read |
| NEO client | Files exist under `projects/07-neo/src/neo_api/client/` but are untracked and untested | `git status` |
| Python toolchain | Python 3.11.9, pytest 9.2.0, respx/pytest-mock/pytest-cov installed | `py --version`, `py -m pytest --version` |

## 2. What is verified (Sprint 2.1.3)

| Area | State | Evidence |
| --- | --- | --- |
| Offline Wildfire pipeline | VERIFIED | 21 tests pass; pipeline exit 0, 5/5/0/5; `docs/sprint-2/SPRINT_2.1.3_OFFLINE_WILDFIRE_VERIFICATION.md` |
| FIRMS connector correctness | VERIFIED (offline) | header-driven MODIS/VIIRS parser; `DataParseError` on bad headers |
| Synthetic fixture validity | VERIFIED | exact MODIS header, 5 records, correct lat/lon, non-padded `acq_time` |
| Test suite | VERIFIED | `py -m pytest tests/offline -v` → 21 passed, 0 failed, 0 errors, 0 skipped (run twice) |
| Fail-closed data origin | VERIFIED | undeclared origin raises `DataValidationError` instead of labeling REAL |
| Live FIRMS retrieval | UNVERIFIED | no MAP_KEY, no outbound network; out of scope for Sprint 2.1.3 |
| NEO API client behavior | NOT EXERCISED | no tests; files untouched |

## 3. Known defects

1. `shared/data_ingestion/connectors/firms_connector.py` — non-functional parse path
   (`response["response"]`, `",datetime"` gate, unreachable return, ignored constructor
   args). Full inventory: `docs/sprint-2/SPRINT_2.1.3_BASELINE_AUDIT.md` §4.1.
2. `tests/offline/fixtures/wildfire/synthetic_firms.csv` — not FIRMS schema; swapped
   lat/lon; invalid confidence encoding. Baseline audit §4.2.
3. `projects/01-wildfire/pipeline.py` — stub, no executable behavior. Baseline audit §4.3.
4. `projects/01-wildfire/AI_FEATURES.md` — contains Project 02 (Agriculture) content and
   owner "Sumit". Blocked on project owner.
5. `docs/PROJECT_INDEX.md` — links four master documents that do not exist
   (`MASTER_ARCHITECTURE.md`, `MASTER_DATASET_REGISTRY.md`, `MASTER_TECH_STACK.md`,
   `MASTER_API_ARCHITECTURE.md`).
6. `data_registry/DATASET_REGISTER.csv` — 8 dataset rows for 4 of 20 projects.
7. Scratch files `fix_firms.py` and `test_firms.py` remain at repo root; `test_firms.py`
   imports a non-existent `pipeline.main`.

## 4. Scientific integrity position

- FIRMS provides **active fire detections**. They are observations of thermal anomalies,
  not fire-spread predictions, not burn-scar maps, and not risk forecasts. Any product
  built on this pipeline must keep that distinction in its labels.
- The offline fixture is **synthetic**. It must never be described as NASA observations,
  and any report generated from it must carry `data_origin: SYNTHETIC`.
- Validation errors and warnings must be preserved in the run report, not silently
  dropped, so a reader can see what was excluded and why.
- No model is trained or evaluated in Sprint 2.1.3. There is no predictive claim to make.

## 5. Next action

Sprint 2.1.3 offline scope is verified. Next: obtain a FIRMS MAP_KEY and run one
small live query to verify live retrieval, then re-run the `tester` and `reviewer`
subagents (capacity was unavailable this session), then decide on committing the
untracked Sprint 2 work.

## 6. Roadmap

Milestones live in `docs/MASTER_ROADMAP.md`. This file tracks only verified current state.

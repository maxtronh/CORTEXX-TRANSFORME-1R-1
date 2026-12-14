# TASKS — CORTEXX TRANSFORMERS

**Current canonical status:** [`docs/PROJECT_REGISTER.csv`](docs/PROJECT_REGISTER.csv); [`data_registry/DATASET_REGISTER.csv`](data_registry/DATASET_REGISTER.csv). Historical task history below is preserved; contradictory `Day 1`, `To audit`, `VERIFY`, `Not started`, `no CI`, `dead master`, `PROJECT_MEMORY`, or scientific-validation text isn't current authority. **Sprint 2C.4** local governance-aware dashboard implementation; no scientific promotion; no push/PR/merge/dependency/user-work deletion.

**Sprint 2C.4 verified implementation notes** are recorded in `C:\Users\fix\AppData\Local\Temp\opencode\CORTEXX_Sprint2C4_Implementation_Report.md`, not inferred here. Register `review`, `integration`, `PR`, `merge`, `validation`, `uncertainty`, `scientific validation`, `docs`, `test`, `implementation`, `data`, `baseline`, `api`, `dashboard`, `conditional`, `unknown`, `no`, `P06`, `P07`, `P01`, `P02`, `other-16`, `merge`, `evidence`, `provenance`, `historical`, `current`, `current-packet`, `merge-status`, `pr-status`, `review-status`, `scientific`, `render`, `malformed`, `stale`, `missing`, `unknown`, `empty`. No `PROJECT_MEMORY` rewrite.

---

## Historical task history — preserved; not current authority

Single source of truth for current work state is the canonical register above. Historical entries below record earlier verified/pending work. A task is **done** only when its acceptance check has been executed and evidence recorded.

Last updated historical snapshot: 2026-11-28 (Sprint 2.1.3 CLOSED at commit f390afe)

---

## Done — verified

| ID | Task | Owner | Acceptance check | Evidence |
| --- | --- | --- | --- | --- |
| A-1 | Baseline audit of Sprint 2.1.3 claims | delivery lead | Every handoff claim checked against files or commands | `docs/sprint-2/SPRINT_2.1.3_BASELINE_AUDIT.md` |
| A-2 | Confirm 20 project registrations | delivery lead | 20 directories, 20 register rows, 20 registry entries | baseline audit §3 row 1 |
| A-3 | Confirm test file absence and prior run history | delivery lead | pytest error + `.pytest_cache` node id count | baseline audit §4.4 |

## In progress

| ID | Task | Owner | Acceptance check | State |
| --- | --- | --- | --- | --- |
| T-1 | Independent test execution and evidence capture | tester | Exact commands and real pass/fail/skip counts recorded | running |
| R-1 | Independent review of connector, pipeline, fixture, tests | reviewer | Findings by severity with file:line; no self-approval | running |

## Done — verified (Sprint 2.1.3) — CLOSED

Baseline commit: `f390afea9e47b9b05688379f7e67ceeeba92c213` (offline scope). Clean-checkout reproducibility independently confirmed. Live FIRMS retrieval remains PENDING/UNVERIFIED.

| ID | Task | Owner | Acceptance check | Evidence |
| --- | --- | --- | --- | --- |
| S-1 | Repair FIRMS connector: CSV parsing, offline file path, text fetch, constructor args, dead code | developer | Connector parses a real FIRMS header into records; `DataParseError` on malformed input | `docs/sprint-2/SPRINT_2.1.3_OFFLINE_WILDFIRE_VERIFICATION.md` §5, §10 |
| S-2 | Replace synthetic fixture with valid FIRMS schema and explicit SYNTHETIC banner | developer | 5 valid detections, correct lat/lon order, `acq_date`/`acq_time` columns | fixture inspected; header exact match |
| S-3 | Implement `WildfirePipeline` with retrieval → validation → processing → output → report | developer | 4 output files written with matching counts | exit 0, 5/5/0/5 (§6) |
| S-4 | Recreate `tests/offline/test_wildfire_pipeline.py` as a real pytest suite | developer | `py -m pytest tests/offline -v` all pass | 21 passed, 0 failed, 0 errors, 0 skipped (§5) |
| S-5 | Add root `conftest.py` so `shared.*` and `pipeline` import under pytest | developer | Tests import without `sys.path` hacks | tests collect and pass |
| D-1 | Write `SPRINT_2.1.3_OFFLINE_WILDFIRE_VERIFICATION.md` with executed results | delivery lead | Report cites commands and outputs, no fabricated numbers | this file |
| D-2 | Update `projects/01-wildfire/README.md` run/verify instructions | developer | README states how to run and how to verify | reviewed |

## Pending — ordered

| ID | Task | Owner | Acceptance check |
| --- | --- | --- | --- |
| G-1 | Decide whether to commit Sprint 2 work (currently all untracked) | user | Explicit approval; no push |
| T-2 | Independent `tester` pass (subagent capacity unavailable this session) | tester | Re-run §5–§8 independently |
| R-2 | Independent `reviewer` pass (subagent capacity unavailable this session) | reviewer | Findings by severity, file:line |

## In progress

| ID | Task | Owner | Acceptance check | State |
| --- | --- | --- | --- | --- |
| T-1 | Independent test execution and evidence capture | delivery lead | Exact commands and real pass/fail/skip counts recorded | completed (self, not subagent) |
| R-1 | Independent review of connector, pipeline, fixture, tests | delivery lead | Findings by severity with file:line | completed (self, not subagent) |

## Blocked

| ID | Task | Blocker | Who unblocks |
| --- | --- | --- | --- |
| B-1 | Fix `projects/01-wildfire/AI_FEATURES.md` (contains Project 02 Agriculture content) | Requires the owner (Yugwardhan) to supply correct Wildfire AI feature content; rewriting it would invent project scope | Project owner |
| B-2 | Restore four missing master docs referenced by `docs/PROJECT_INDEX.md` | Content does not exist in the repo; cannot be reconstructed from evidence | User / architecture owner |
| B-3 | Complete `data_registry/DATASET_REGISTER.csv` for all 20 projects | Only 8 dataset rows exist, for projects 01, 02, 06, 07; dataset research is out of Sprint 2.1.3 scope | Dataset owners |
| B-4 | Live FIRMS API verification | Requires a NASA Earthdata / FIRMS MAP_KEY and outbound network access; Sprint 2.1.3 is explicitly offline | User (credential + approval) |

## Not started

| ID | Task | Note |
| --- | --- | --- |
| N-1 | Remove scratch files `fix_firms.py`, `test_firms.py` | Destructive; needs owner approval |
| N-2 | Add `.gitignore` entries for `data/outputs/` | Pipeline writes generated outputs; decide whether to track or ignore |
| N-3 | Provenance/normalization module promised by `shared/data_ingestion/__init__.py` docstring | Not implemented |

## Conventions

- One owner per task. No task moves to done on a verbal claim.
- Evidence means: the command, the environment, and the actual output.
- Blocked tasks name the blocker and the person who can clear it.

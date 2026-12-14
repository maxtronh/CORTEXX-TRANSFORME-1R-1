# BASELINE AUDIT — Project 04 Coastal Intelligence (Phase 0)

**Date:** 2026-12-14
**Branch:** `feature/p04-coastal-intelligence` @ `fe91ad4` ("p02")
**Status:** `BLOCKED_PENDING_REQUIREMENTS` — pilot coast/period, pinned product/version,
tide source, and independent reference are not yet selected. No source code was
modified during this audit. This file is the only file created by the audit.

## 1. Repository state (verified)

- Repo `E:\CORTEXX-TRANSFORMERS`; remote `origin` = github.com/maxtronh/CORTEXX-TRANSFORMER-1.
  This branch has no upstream.
- Pre-existing uncommitted user work (preserved, untouched by this audit):
  `PROJECT_MEMORY/{AGENT_STATE.json,DECISIONS.md,EVIDENCE_INDEX.md,HANDOVER.md}` and
  `projects/03-flood/MODEL_CARD.md` modified; `projects/03-flood/{SECURITY.md,TESTING_STRATEGY.md}` untracked.
- A separate worktree `wip/cortexx-p04` holds a prior uncommitted P04 attempt
  (23 entries). Per `PROJECT_MEMORY/EVIDENCE_INDEX.md` §8 it was not inspected for
  content, reused, modified, or merged by prior sessions; the owner ruled
  2026-12-14 that it remain **untouched**.
- Runtimes: Python 3.11.9, Node v24.22.1 / npm 11.19.1. No CI configuration
  (no `.github/`). No database anywhere in tracked files (no sqlite/postgres/prisma/migrations).

## 2. Project 4 authoritative identity

Coastal Intelligence, `projects/04-coastal/` (README, PROJECT_OVERVIEW,
PROBLEM_STATEMENT). Canonical register `docs/PROJECT_REGISTER.csv:5`: Wave 2,
historical attribution Sumit, earth-observation; objective: "Measure shoreline
position and change for a selected coastline and time period, accounting for
tides, seasonality, and sensor differences." Register status:
`NOT_STARTED / DATA_AUDIT_PENDING / docs PARTIAL`. Register next task: select one
coast and period, acquire one shoreline product sample with tide context.

Scientific boundary (agreed in all P04 docs): observations only — mapped shoreline
positions, change rates, confidence levels, comparison with independent survey
data. Shoreline change must not be presented as erosion or flood forecast.
Candidate inputs: Landsat (30 m), MODIS, tide/coastline reference data.

`data_registry/DATASET_REGISTER.csv` contains 8 rows (projects 01/02/06/07) and
zero P04 rows. No P04 dataset-audit submission exists. First governance task:
complete the dataset audit (`submissions/DATA_AUDIT_TEMPLATE.md`) and register rows.

## 3. Existing architecture and reusable components

- Only P01 (Wildfire) is implemented: `projects/01-wildfire/pipeline.py` importing
  `shared/data_ingestion/` (HTTP connector with timeout/retry, validation engine,
  exception hierarchy), with offline tests and synthetic fixtures under `tests/offline/`.
  P02 is documentation-only. P03 is an 11-file design layer with zero code
  (its FastAPI/PostGIS stack is specification-only).
- `apps/dashboard-web` (React 18 + TypeScript + Vite): only the Overview route is
  functional (`src/nav.ts`); no coastal route exists. `apps/dashboard-api`
  (FastAPI + Pydantic v2): read-only composition of CSV/JSON registers per request,
  GET-only CORS, uniform error envelope, no authentication, no database.
  P04 already surfaces generically in the dashboard Overview via the project register.
- `brain/` is an offline library with no HTTP boundary (`not_connected`).
  `shared/{geospatial,preprocessing,evaluation}` contain placeholder READMEs only.
- P04 has no code on HEAD: no connector, pipeline, route, page, or test.

## 4. Governing constraint (load-bearing)

`PROJECT_MEMORY/HANDOVER.md` (2026-12-14, D-009/D-010) records an owner ruling that
existing PROJECT_MEMORY governance takes precedence over generic parallel-swarm
directives: `parallel_execution_allowed=false`; sequential agents only
(architect → researcher → implementation → tester → reviewer → security-auditor);
OpenCode is the exclusive implementation IDE for P04; protected paths
(`brain/`, `shared/`, `projects/`, `data_registry/`, `tests/`, `PROJECT_MEMORY/`,
`TASKS.md`) are read-only unless explicitly authorized per file; no commits,
pushes, merges, or deployments without authorization. Recorded next action was a
read-only architect audit; implementation status `NOT_STARTED`.

## 5. Owner rulings recorded 2026-12-14 (this session)

1. Execution mode: **sequential per HANDOVER** (not parallel swarm).
2. Prior `wip/cortexx-p04` work: **leave untouched** — no inspection for reuse, no merge.
3. Product shape: **P01 pattern first** — dataset audit → offline Python pipeline +
   synthetic fixtures + tests under `projects/04-coastal/`; dashboard surface
   deferred to a later, separately authorized phase.
4. Pilot coast: researcher to **propose 2–3 candidates** with data/reference
   availability; owner selects before any acquisition.
5. This baseline report: **persist** as `projects/04-coastal/BASELINE_AUDIT.md`
   (new file; no existing file modified).

## 6. Risks and missing requirements

- Pilot coast + period undefined; product/version unpinned; tide source unselected;
  independent shoreline reference unidentified; no sample data acquired.
- Real-data access (e.g. Earthdata/Landsat) may require registration/credentials —
  credential use needs separate approval; plan must work offline on synthetic
  fixtures first, mirroring P01 (live FIRMS path remains unverified there too).
- Dashboard file-scope docs forbid a coastal router without a new authorized scope.
- Precedent risk: P03 design docs contain format corruption and status staleness;
  P04 specs must be verified against the registers before being marked current.

## 7. Proposed Phase 1 (sequential, per rulings)

1. Architect: P04 design (dataset-audit plan, pipeline architecture following the
   P01 pattern, input/output + provenance contracts, test plan, pilot-selection criteria).
2. Researcher: 2–3 pilot-coast candidates (Landsat/MODIS availability, tide source,
   independent reference, cloud/seasonality notes) for owner selection. No acquisition.
3. Owner checkpoint: pilot selection + per-file write authorization list.
4. Implementation (only after checkpoint): audit submission + dataset-register rows;
   `projects/04-coastal/pipeline.py`-style module reusing `shared/data_ingestion`
   patterns; synthetic fixtures; offline tests. No edits to P01–P03, `brain/`, or
   dashboard apps in this phase.

## 8. Evidence and limitations

Evidence: direct reads of `docs/PROJECT_REGISTER.csv`, `docs/PROJECT_INDEX.md`,
`PROJECT_MEMORY/HANDOVER.md`, `projects/04-coastal/*.md`, `data_registry/DATASET_REGISTER.csv`,
`apps/dashboard-web/src/nav.ts`; `git status/branch/log/worktree/diff` outputs;
three read-only exploration passes (P01–P03 patterns, platform stack, governance/P04
references) spot-verified by the lead. Limitations: `wip/cortexx-p04` contents were
intentionally not inspected (owner ruling); no tests were executed in Phase 0;
no live data source was contacted; dashboard `dist/` and caches were not audited.

# CORTEXX — Phase 2 Readiness Review

**Review date:** 2026-12-14
**Repository baseline:** `main` at `c766805f2b3e147e6e121c368b1f6f2d29789ba6`
**Scope:** Verification of PR #8 audit documents and proposed execution plan; independent review of PR #6 and PR #7; Phase 2 readiness for projects 01, 02, 06, and 07.

## Executive decision

**PHASE 2 IS NOT APPROVED FOR IMPLEMENTATION.**

The repository audit and roadmap are useful Phase 1 documents, but Phase 2 remains blocked by missing provider evidence, the absence of CI, unresolved scientific scopes for the four pilot candidates, and the lack of a Python compatibility policy. PR #6 and PR #7 are open, have no submitted reviews, and remain unmerged. No source record should be promoted to `VERIFIED`.

Phase 2 may begin only for documentation, evidence collection, offline validation, and CI design. Dataset downloads, application changes, and broad platform implementation remain out of scope.

## 1. PR #8 review

PR #8 contains only:

- `docs/CORTEXX_FULL_REPOSITORY_AUDIT.md`
- `docs/PROJECT_EXECUTION_ROADMAP.md`

It has a clean merge state, no submitted review decision, and only a skipped CodeRabbit check. The two-document scope matches the Phase 1 deliverables.

### Verified findings

| PR #8 finding | Review result |
|---|---|
| Main baseline is 177 tracked files | Verified on `main` |
| Exactly 20 project directories exist | Verified; project IDs 01–20 each have a matching directory |
| Project 01 and 07 contain Python packages | Verified |
| The 18 remaining project directories lack project Python packages | Verified by package-manifest and source-package inspection |
| Wildfire and NEO implementations exist | Verified; scope and limits are consistent with source code |
| No `.github/workflows/` directory exists | Verified |
| Python floors differ: 3.11 and 3.12 | Verified in project TOML files |
| No root lockfile or unified package manifest exists | Verified |
| PR #6/7 are open and unmerged | Verified |
| Team ownership in the roadmap matches `docs/PROJECT_REGISTER.csv` | Verified for all 20 rows |
| Dataset records remain unverified | Verified in PR #6 and PR #7 evidence |

### Corrections required

1. **Python file count scope should be stated explicitly.**
   - PR #8 audit states that `main` contains 52 Python files.
   - A full current-main count found 52 Python files and 18 test files.
   - A project-only count is 29 Python files, so future reports should identify whether the metric is project-only or repository-wide.

2. **Project 13 name is repository-specific.**
   - `docs/PROJECT_REGISTER.csv` names project 13 “Snow and Glacier Intelligence”.
   - PR #8 consistently calls it “Glacier Intelligence” in the prose audit and roadmap.
   - This is a label normalization issue, not a directory mismatch, but canonical names should come from the project register until the owner approves renaming.

3. **Project 17 name is repository-specific.**
   - `docs/PROJECT_REGISTER.csv` names project 17 “Solar Site Intelligence”.
   - PR #8 names it “Solar Energy Intelligence”.
   - Correct the canonical display name or explicitly document the approved alias.

4. **Project 08/10/15/16 names are shortened or expanded differently.**
   - PR #8 shortens register names such as “Water Resource Intelligence”, “Ocean Intelligence”, and “Dust Intelligence”.
   - The audit should consistently reference `docs/PROJECT_REGISTER.csv` canonical names and use the master prompt names as approved aliases.

5. **PR #8 acceptance criteria need two explicit separations.**
   - Gate A/B acceptance is currently mixed with implementation milestones.
   - For readiness, separate **scientific approval** from **provider evidence approval** and **license/redistribution approval**.

6. **CI acceptance should be stated as proposed, not existing.**
   - PR #8 says the repository lacks CI correctly. It must not imply that its proposed CI is already present.

No incorrect project-to-directory ID mapping was found. No obsolete path was found in project 01 or 07 references. The two PR #8 documents are documentation-only and do not modify application code.

## 2. Independent PR review

### PR #6

- **State:** Open; targets `main`; branch `data/open-dataset-catalog-20x`
- **Commit:** `90f41cd1baac7c345811d7da512fae9a6bbd4e27`
- **Diff:** 44 files, metadata/manifests, catalog, registry update and generator
- **Reviews:** None submitted
- **Checks:** CodeRabbit reported only a skipped check
- **Merge state:** Clean merge state, but no review or approval

PR #6 is an evidence-limited metadata integration, not dataset verification. It proposes 20 project manifests and 52 source entries. It does not establish exact product identity, DOI, version, publication date, redistribution terms or live availability. The added scripts generate metadata but do not verify provider facts. **No merge recommendation.**

### PR #7

- **State:** Open; targets `main`; branch `data/dataset-verification-20x`
- **Commits:** `90f41cd` plus `a83f738ab5f392646518db1d4f6da468028b42fa`
- **Diff:** PR #6 content plus verification reports and an acquisition/check script
- **Reviews:** None submitted
- **Checks:** CodeRabbit reported only a skipped check
- **Evidence state:** All 20 project records are `UNVERIFIED`; availability is `network_error`

PR #7 correctly avoids claiming verification and sets `test_sample_downloaded: false`. The bounded script also refuses acquisition unless provider, license and redistribution evidence is present. This is evidence-preserving behavior and should remain. It must not be read as a successful provider verification run.

## 3. Dataset status integrity

The aggregate PR #7 status is evidence-based:

- Overall project statuses: 20 `UNVERIFIED`
- Canonical title: `UNVERIFIED`
- DOI: `UNVERIFIED`
- Version: `UNVERIFIED`
- Publication date: `UNVERIFIED`
- License: `UNVERIFIED`
- Redistribution: `UNVERIFIED`
- Storage: `UNKNOWN`
- Compute: `UNKNOWN`
- Samples downloaded: 20 `false`

No source may be changed to `VERIFIED` from reachability, repository text, or the existence of a public API. Promotion requires provider-hosted product documentation, license/redistribution terms, and a successful bounded availability check as applicable.

## 4. Gate A/B checklist for projects 01, 02, 06 and 07

### Project 01 — Wildfire Intelligence

**Gate A — scientific scope**

- [ ] Owner confirms intended output: observation mapping, historical activity analysis, or a more limited descriptive workflow.
- [ ] Define pilot geography and date range.
- [ ] Define active-fire, burned-area or perimeter observation semantics.
- [ ] Identify independent perimeter or burned-area reference.
- [ ] Explicitly exclude forecast, spread, damage or public-safety claims unless separately validated.
- [ ] Define acceptance for QA flags, missing observations and temporal aggregation.

**Gate B — provider evidence**

- [ ] Record FIRMS exact collection/product and provider documentation URL.
- [ ] Record canonical title, collection ID, version/date and update cadence.
- [ ] Verify API terms, authentication, quota and redistribution conditions.
- [ ] Determine whether MCD64A1 is the official alternative and pin the LP DAAC collection/product version.
- [ ] Record source license or data-use terms and redistribution permissions.
- [ ] Document bounded geography, date and size ceilings.
- [ ] Capture HTTPS response evidence and endpoint behavior.
- [ ] Select primary source and alternative or mark the project blocked.

**Independent reference:** approved burned-area perimeter or incident reference and matching time window.

### Project 02 — Agricultural Intelligence

**Gate A — scientific scope**

- [ ] Confirm Central Valley/corn pilot or explicitly replace the proposed scope.
- [ ] Define target: vegetation condition, soil moisture, or a different fit-for-purpose indicator.
- [ ] Define spatial unit and time window.
- [ ] Select compatible field/soil/crop reference.
- [ ] Document scale mismatches among POWER grid, satellite pixels and field observations.

**Gate B — provider evidence**

- [ ] Pin POWER Daily API parameters, units and temporal convention.
- [ ] Pin exact SMAP collection, version and spatial resolution.
- [ ] Pin MOD13Q1 collection/version or replace it with an approved vegetation product.
- [ ] Verify provider term pages and redistribution rights.
- [ ] Verify public API/download availability and authentication requirements.
- [ ] Record DOI/product citation and publication/update date.
- [ ] Estimate one bounded sample and complete-pilot storage/compute.

**Independent reference:** field, soil or crop observations matched spatially and temporally.

### Project 06 — Air Quality Intelligence

**Gate A — scientific scope**

- [ ] Confirm target pollutant or aerosol indicator.
- [ ] Define region, averaging period and temporal/spatial support.
- [ ] Identify matching surface monitoring network and QA criteria.
- [ ] Explicitly prohibit relabeling column/AOD observations as surface concentration.
- [ ] Define whether the output is descriptive, exploratory or predictive.

**Gate B — provider evidence**

- [ ] Pin exact Aura/OMI product and GES DISC collection.
- [ ] Pin MODIS MAIAC MCD19A2 collection/version if used.
- [ ] Verify EPA AQS terms and API identity requirements.
- [ ] Record provider URL, DOI/citation, version, publication/update date and QA flags.
- [ ] Verify license and redistribution terms separately.
- [ ] Record authentication, download size and any free-access limits.
- [ ] Define the minimum bounded test region and period.

**Independent reference:** temporally and spatially matched ground-monitor observations.

### Project 07 — NEO / Asteroid Analytics

**Gate A — scientific scope**

- [ ] Approve a descriptive question: close-approach reporting, object metadata or query functionality.
- [ ] Define refresh cadence and accepted uncertainty fields.
- [ ] Prohibit impact probability, risk or operational warning claims unless separately scientifically evaluated.
- [ ] Define source precedence for SBDB, CAD and Sentry.

**Gate B — provider evidence**

- [ ] Verify JPL SBDB API documentation and current response fields.
- [ ] Verify JPL CAD API documentation and current fields.
- [ ] Verify Sentry public source and data-use terms.
- [ ] Record canonical dataset/API title, version/update behavior and publication date if available.
- [ ] Verify authentication and public API limits.
- [ ] Verify license and redistribution terms.
- [ ] Estimate bounded sample size and compute needs.

**Independent reference:** JPL or another provider-owned authoritative response for fixture and consistency testing.

## 5. Network and offline verification split

| Check | Network access required | Offline alternative |
|---|---|---|
| Provider product page and API documentation | Yes | No for live evidence; archive or owner-supplied dated evidence may support review |
| DOI and publication/version metadata | Yes | Cite exact provider-hosted metadata already saved or approved by reviewer |
| License and redistribution terms | Yes | Review a dated approved copy only as preliminary evidence; keep status `LICENSE_REVIEW` |
| API endpoint/HTTP availability | Yes | Replay approved fixtures and response examples |
| Authentication and quota requirements | Yes | Confirm documentation; do not test credentials |
| Small public sample acquisition | Yes, except approved fixture replay | Local fixture validation, schema and checksum tests |
| JSON/CSV syntax and cross-file consistency | No | Required local CI check |
| Project ID/name/owner mapping | No | Registry-to-directory and manifest consistency check |
| Python syntax/import/test collection | No, with installed dependencies | Package environment setup is required |
| Secret pattern scan | No | Required local/CI check |
| Ruff/Mypy/type/lint checks | No, with tool dependencies | CI package validation |
| License identification from repository text | No | Cannot by itself verify redistribution rights |

Official provider evidence cannot be replaced by DNS, repository URL existence or a generic NASA or JPL portal.

## 6. Blocker register

| Severity | Blocker | Evidence | Owner | Resolution criteria |
|---|---|---|---|---|
| P0 | No provider/product verification | PR #6/7 list 20 `UNVERIFIED` project records; public network checks failed | Repository owner + assigned project owners | Dated provider evidence for canonical product, version, date, license and redistribution; one primary/alternative decision or documented block |
| P0 | No approved Gate A scope for pilots 01/02/06/07 | Project register marks all four scope/audit work pending | Yugwardhan/Sumit/Manoj/Manthan + scientific reviewers | Gate A sign-off records target, geography, time, reference, limitations and exclusions |
| P0 | Pytest/Ruff availability was not established in the audit environment | Package TOML dev dependencies exist, but no lock/root environment was present | Sumit; CI maintainer | A reproducible environment installs package extras and runs offline tests; a successful CI run is observed |
| P1 | No repository CI or `.github/workflows/` | Main repository tree has no workflow directory | Repository owner + Sumit | Implement and approve proposal in `docs/CI_RESTORATION_PROPOSAL.md` |
| P1 | Python support policy is inconsistent | Wildfire/Security require 3.12; NEO supports 3.11 | Repository owner + Manthan/Sumit | Matrix policy and package compatibility evidence; no unsupported claim |
| P1 | NEO runtime dependency/import mismatch is unresolved | `pydantic-settings` is declared but no source import/use was found | Manthan | Verify dependency usage or remove it through a separately approved code change |
| P1 | PR #8 Python count scope is ambiguous | Audit says 52 repository-wide Python files; project-only scope is 29 | Documentation reviewer | State “repository-wide” or “project-only” consistently in future reports |
| P1 | Canonical project names differ | Register uses “Snow and Glacier” and “Solar Site”; PR #8 uses shorter/alternate names | Project owners | Add aliases or update docs with an owner-approved canonical-name mapping |
| P1 | PR #8 missing project implementation count reconciliation | Roadmap mixes register status and implementation status | Documentation reviewer | Add a direct count/table that distinguishes package implementation, prototype, and planning-only state |
| P1 | No independent scientific references selected | Project register marks pilots pending | Assigned project owners + Manoj | Reference datasets/studies and match keys, time windows and QA criteria recorded |
| P1 | Provider evidence requires network access | PR #7 reports `network_error` | Repository owner; external network operator | Authorize network access or provide owner-approved provider evidence |
| P1 | PR #6/#7 have no submitted reviews | Open PR metadata | Repository owner | Human review and explicit merge/close decision |
| P2 | Duplicate project diagram trees | 20 project diagrams exist in `projects/` and another 20 in `CORTEXX_TRANSFORMERS_Diagrams_and_Workflows/projects/` | Manthan + repository owner | Choose canonical tree and remove/redirect duplicates only by approved change |
| P2 | `docs/PROJECT_INDEX.md` links missing master documents | Master links and a placeholder matrix row remain | Documentation owner | Repair or label missing documents; remove placeholder `...` row |
| P2 | Raw-data ignore policy is incomplete | `.gitignore` excludes `data/raw/` and `data/interim/` but no provenance/storage policy is documented | Sumit + security reviewer | Add approved storage, retention and provenance policy before acquisition |

## 7. Readiness result

| Area | Status |
|---|---|
| Repository audit | COMPLETED with corrections |
| PR #8 verification | COMPLETED |
| PR #6 independent review | COMPLETED |
| PR #7 independent review | COMPLETED |
| Dataset status evidence review | COMPLETED; remains UNVERIFIED |
| CI restoration proposal | COMPLETED in companion document |
| Gate A/B pilot checklist | COMPLETED for 01, 02, 06 and 07 |
| Pilot provider evidence | BLOCKED on network/provider access |
| Application implementation | NOT STARTED |
| Dataset download | NOT STARTED |
| PR merge/close | NOT STARTED |

## 8. Recommended next action

Approve PR #8 correction items and the CI proposal, then assign named reviewers for the 01/02/06/07 Gate A/B evidence reviews. Do not begin provider-specific implementation or acquisition until canonical source, license and redistribution evidence are captured.

# CORTEXX NASA 20X — Prioritized Project Execution Roadmap

**Planning baseline:** 2026-12-14
**Repository baseline:** `main` at `c766805f2b3e147e6e121c368b1f6f2d29789ba6`
**Precondition:** This is a staged plan, not an authorization to implement broad platform changes, merge PRs, acquire data, or deploy services. Get repository-owner approval for the next implementation milestone and project-owner agreement on the affected scientific scope.

## Current state

| State | Evidence |
|---|---|
| **COMPLETED** | Phase 1 repository inventory, PR #6 review, project mapping review, and baseline command checks are documented in [`CORTEXX_FULL_REPOSITORY_AUDIT.md`](./CORTEXX_FULL_REPOSITORY_AUDIT.md). |
| **IN PROGRESS** | PR #6 proposes candidate source manifests; PR #7 proposes verification reports. Both are open, unreviewed, and unmerged at audit time. Their candidate records are not verified datasets. |
| **BLOCKED** | Official provider URL checks could not be completed because external DNS/network access was unavailable. The test environment also lacks pytest and Ruff. No license or redistribution conclusion is available for most products. |
| **NOT STARTED** | Shared ingestion/geospatial code, shared metadata API, project dashboard integration, CI workflow, deployment setup, and project-specific model pipelines. |

No sample datasets have been approved or downloaded in this audit. No application capabilities or scientific results are being represented as complete.

## Execution gates

Every project follows the same evidence gates. A gate can return **blocked** or **no-go**; it must not be bypassed to meet a schedule.

### Gate A — Scientific question and project scope

The accountable owner records intended user, scientific question, measurable output/target (or explicitly descriptive output), geography, period, spatial/temporal unit, known limitations, and the independent reference needed to evaluate any claim.

**Acceptance:** project owner and scientific reviewer approve a concise scope; project register and project brief agree; no unsupported forecast, causal, health, safety, yield, risk, or accuracy claim.

### Gate B — Source and terms verification

For each candidate, record provider-confirmed canonical title and URL, DOI if one exists, version/collection, publication/update date, coverage, spatial/temporal resolution, format, authentication, documented API/download method, estimated sample/full-product size, free-use limits, citation, license, and redistribution terms. Preserve evidence URLs, check timestamp, response/result, and reviewer.

Use the repository's explicit statuses: `VERIFIED`, `CANDIDATE`, `ACCESS_RESTRICTED`, `LICENSE_REVIEW`, `UNAVAILABLE`, or `DEPRECATED`. `VERIFIED` requires current evidence of product identity and access, and separate review of license/redistribution; a reachable portal alone does not qualify.

**Acceptance:** one primary source and at least one suitable alternative are selected or the project is explicitly blocked; source status and evidence have reviewer sign-off; open-license/redistribution rights are known before committing any sample.

### Gate C — Small-sample authorization and data contract

Request repository-owner approval before downloading. Confirm that the proposed sample is small, free to acquire, license-compatible, contains no credentials/restricted data, and can be stored outside Git by default. Estimate sample and full-coverage storage/compute; do not use paid services or large downloads without separate approval.

**Acceptance:** approved request, exact bounded query/asset, size ceiling, output location, and cleanup policy exist. Acquisition captures UTC timestamp, request parameters, source/version, checksum, response headers/status, and license citation. Automated tests use committed synthetic fixtures unless data reuse is explicitly approved.

### Gate D — Data validation and baseline

Validate actual sample format, schema, geospatial CRS/axis order, time encoding, units/scaling, no-data values, QA flags, metadata completeness, row/pixel counts, extent, missingness, and checksum. Normalize time/CRS only with recorded transformations. Establish a transparent descriptive/scientific baseline before considering ML.

**Acceptance:** deterministic offline fixture-based tests reproduce validations; sample report includes failures and limitations; baseline outputs are reproducible and not confused with source observations.

### Gate E — Evaluation and ML justification

Use ML only if the question has fit-for-purpose labels and independent references. Select temporal, spatial, event, study, or site-based splits before training. Compare against a simple baseline; record metrics, uncertainty, limitations, model and data versions, and reproducible inference steps.

**Acceptance:** no leakage across split; a held-out evaluation is independent of tuning; results are reported with counts, uncertainty and baseline comparison. If labels/references are missing, retain a descriptive workflow and mark ML as not justified.

### Gate F — API, dashboard, and deployment

Integrate only supported validated outputs. Preserve current Wildfire routes and NEO client/CLI behavior. Show dataset/source status and time; provide explicit loading, empty, and error states. Clearly label demonstrations and never fill gaps with synthetic “live” data.

**Acceptance:** typed API contract, input/error tests, offline integration test, frontend build/browser checks, auth/CORS/rate-limit/logging decisions, monitoring and deployment/security review. Do not expose the current unauthenticated Wildfire prototype as a public service.

## Prioritized milestones

| Priority / milestone | Scope | Exit criteria |
|---|---|---|
| **P0 — Owner decisions and review hygiene** | Review PR #6 and PR #7 independently; decide if/when to merge or revise them. Approve this roadmap. Confirm owners, study scopes, and review roles. Do not merge automatically. | Accepted source-catalog shape, named reviewers, branch/PR rules maintained, no unresolved status claims promoted to verified. |
| **P0 — Restore reproducible engineering checks** | Select supported Python versions; establish root developer/test commands and CI for existing Wildfire, NEO, and Security packages. Keep network-dependent tests opt-in. Add JSON/CSV consistency checks when catalog is accepted. | CI runs package tests, syntax/type/lint checks and metadata checks offline; known baseline failures are recorded; no secret or raw data required. |
| **P1 — Dataset evidence by project** | Execute Gate A/B for all 20 project scopes and candidate sources. Prioritize existing Wave 1 audits (01, 02, 06, 07), then wave order. Recheck candidate records from PR #6 against providers; assess appropriate NASA alternatives where relevant. | Per-source evidence and explicit status; primary plus alternative chosen per project or documented blocker; title/DOI/version/date/license/access/size fields complete where provider supplies them. |
| **P1 — Minimal reusable data contract** | Agree on manifest schema and typed source/status/provenance models; create offline validators and a small adapter interface. Add download support only after Gate C and approval. | Unit tests cover malformed metadata, access errors, safe bounds, checksums, and reproducible provenance; no credentials in URLs/logs/artifacts; data stays out of Git by default. |
| **P2 — First end-to-end research slice** | Choose an owner-approved project with usable evidence. The existing 01 Wildfire and 07 NEO work are candidates for hardening, not automatic choices. Preserve existing behavior and use a descriptive baseline. | One approved small sample or documented API response processed reproducibly through validation to an existing or agreed view; offline replay tests and scientific limitations documented. |
| **P2 — Shared API/catalogue service** | Only after schema and first slice are stable, expose project/source catalogue and health/ingestion state. No job or model endpoints until those capabilities exist. | Typed contracts, structured errors, auth boundary, tests, OpenAPI review, and no fabricated “healthy/live” source status. |
| **P3 — Dashboard integration** | Extend the existing vanilla Wildfire UI or select a shared frontend stack with owner approval. Add 20-project navigation and real catalogue/project states; don't add fake maps, charts, model scores, or live badges. | API-backed loading/empty/error states, responsive checks, browser tests and visible source/provenance labels. |
| **P4 — Project analytics/ML** | Implement per-project processing and models only after Gates A–E; choose suitable geospatial tools from actual product formats and environment needs. | Baseline, independent reference, split strategy, metrics, uncertainty, model version, tests and reproducibility instructions for every claimed model. |
| **P5 — Release readiness** | Security, dependency, operations, storage, backup, monitoring, docs and deployment review. | CI green, signed-off source/license records, access controls, retention policy, operational runbook, rollback, and human approval to deploy. |

## Project-wise task list and acceptance evidence

These are assigned by the existing `docs/PROJECT_REGISTER.csv` and `docs/TEAM_ROLES.md`; they are not claims of work performed by a named person. Sources listed are candidate families already in repository project documentation, not new verified recommendations.

| ID / project | Owner | First tasks | Project acceptance evidence |
|---|---|---|---|
| **01 Wildfire Intelligence** | Yugwardhan | Confirm a pilot area and dates; pin FIRMS source/product and terms; plan a small query and independent perimeter reference. Retain the current observation-not-perimeter distinction. | Reproducible bounded API request and schema/QA summary; approved sample handling; matched independent reference before incident/perimeter metrics; synthetic offline tests remain. |
| **02 Agricultural Intelligence** | Sumit | Confirm the Central Valley/corn pilot and dates; select POWER parameters/time standard and exact SMAP/MODIS/Landsat product(s); choose compatible soil/field/crop reference. | Parameter/product metadata and sample validation; spatial-support comparison; crop/field claims only with compatible independent references. |
| **03 Flood Intelligence** | Yugwardhan | Choose one event/region; resolve optical/radar/precipitation/elevation products and access; obtain independent flood extent/reference. | Time-matched maps and QA report; cloud/nodata handling; spatial/temporal event split if modeling; no flood-depth claim from extent alone. |
| **04 Coastal Intelligence** | Sumit | Choose a coastline and time range; select imagery, tide and shoreline survey sources; define tide correction and transect/measurement protocol. | Independent shoreline reference and positional uncertainty; documented acquisition/tide alignment before change-rate outputs. |
| **05 Urban Heat Intelligence** | Yugwardhan | Expand the brief to select a city, period, LST product, observation unit, and aligned station/reference data. | Explicit distinction between land-surface and near-surface air temperature; QA/cloud handling and matched in-situ comparison. |
| **06 Air Quality Intelligence** | Manoj | Choose pollutant, averaging period and region; pin exact OMI/AOD products and ground-monitor network; define pixel/station/time matching. | Product QA and unit summary; adequate matched-monitor sample; column/aerosol indicators never relabeled as surface concentration. |
| **07 NEO / Asteroid Analytics** | Manthan | Review SBDB/CAD existing client/sample audit and API versions; define any descriptive question; keep Sentry/interface source details current. | Offline request/response tests and recorded API provenance; descriptive uncertainties preserved; no impact-model claim without a separate target and independent validation. |
| **08 Water Resources Intelligence** | Sumit | Select a water body and period; decide whether extent, level, or another variable is the output; select matching imagery/hydrology products and gauges. | Independent gauge/extent reference with spatial/temporal match; no water-volume inference from surface area alone. |
| **09 Landslide Intelligence** | Yugwardhan | Choose region and susceptibility target; assess independent inventory coverage/date/position; select terrain/rainfall/imagery sources. | Inventory quality report and event/region holdout design; susceptibility is not event timing or an operational warning. |
| **10 Space Life Science** | Manthan | Define organism, assay and biological question; select OSDR/GeneLab studies; resolve PSI relevance, metadata harmonization and study reuse conditions. | Study inclusion/provenance schema, batch/protocol review and independent-study validation; no causal/clinical claim from cross-study association. |
| **11 Methane Intelligence** | Manthan | Select EMIT product/version, use case, region and scenes; review quality flags and retrieval method; identify independent plume confirmation. | Reproducible scene subset and retrieval metadata; no source attribution or continuous emission rate without supporting evidence. |
| **12 Marine Ecosystem Intelligence** | Manoj | Select ecosystem question, region, period and OceanColor/MODIS product; identify in-situ samples and quality requirements. | Product-level QA and matched in-situ validation; chlorophyll remains an indicator rather than a complete health measure. |
| **13 Glacier Intelligence** | Manoj | Select glacier/period and target (extent, elevation, or another variable); pin product and reference observations. | Reference/time alignment and uncertainty; avoid implying mass balance from incomplete observations. |
| **14 Coral Reef Intelligence** | Manoj | Select reef sites and a heat-stress/SST variable; resolve OceanColor/SST source; locate matched reef or bleaching surveys. | Biological observation/reference is independent and date/site aligned; environmental indicators alone do not claim bleaching. |
| **15 Dust Storm Intelligence** | Manthan | Define dust-event criteria and region; select aerosol/atmospheric products and a surface visibility/particulate reference. | QA-screened sample and matched surface evidence; AOD is not surface dust concentration/exposure. |
| **16 Ocean Intelligence** | Manthan | Select one variable, region and period; choose PO.DAAC product and in-situ reference. | Units/cadence/coverage documented; validated descriptive comparison; a historical time series is not a forecast. |
| **17 Solar Energy Intelligence** | Sumit | Select decision use, sites, POWER parameters/community/time standard, and local irradiation or production reference. | Resolution/time standard and site representativeness documented; screening not described as bankable energy yield. |
| **18 Land Subsidence Intelligence** | Yugwardhan | Confirm NISAR availability or choose compatible SAR product; select region, processing method, reference frame and GNSS/leveling source. | Reproducible deformation pipeline with acquisition/processing provenance and independent geodetic comparison; uncertainty retained. |
| **19 Forest Carbon Intelligence** | Manoj | Select forest type/region and biomass/structure target; pin GEDI/imagery products; acquire compatible field plot reference only after approval. | Field/footprint/time alignment, sampling limitations and independent plot holdout; no complete carbon/sequestration claim from satellite indicators alone. |
| **20 Urban Growth Intelligence** | Sumit | Select city/boundary/dates and built-up/land-cover target; pin Landsat/VIIRS products and independent urban reference. | Definitions and time alignment fixed; independent map/building/census reference; nighttime lights not treated as a built-up boundary. |

## Team work distribution

| Owner | Assigned projects | Initial responsibility |
|---|---|---|
| Manthan | 07 NEO, 10 Space Life Science, 11 Methane, 15 Dust, 16 Ocean | Source/API and study-specific metadata; scope and validation design; review changes affecting cross-project interfaces. |
| Yugwardhan | 01 Wildfire, 03 Flood, 05 Urban Heat, 09 Landslide, 18 Land Subsidence | Geospatial observation/processing definitions; QA/CRS and independent spatial reference design. |
| Sumit | 02 Agriculture, 04 Coastal, 08 Water, 17 Solar, 20 Urban Growth | Dataset acquisition/provenance contracts, metadata and API integration proposals; no downloads before approval. |
| Manoj | 06 Air Quality, 12 Marine Ecosystem, 13 Glacier, 14 Coral Reef, 19 Forest Carbon | Scientific source/label QA, reference alignment, baseline/evaluation design and reproducibility review. |

Reviewers should be assigned by the repository owner or project owners. This roadmap does not infer a reviewer or attribute repository changes to a project owner.

## Next recommended milestone

Owner approval of the repository audit and this roadmap, plus a decision on PRs #6 and #7. Then complete Gate A/B for the existing Wave 1 pilots with access to official provider documentation. If source reachability remains blocked, keep source records at `CANDIDATE` and do not download samples or report verification. Start the minimal shared data contract only after agreeing its required fields and offline tests.

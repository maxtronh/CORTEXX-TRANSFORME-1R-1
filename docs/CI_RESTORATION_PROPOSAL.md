# CORTEXX — CI Restoration Proposal

**Status:** PROPOSAL ONLY
**Scope:** Reproducible checks for the existing Wildfire, NEO and Security Python packages and repository metadata.
**Not included:** Application implementation, dataset download, provider verification, deployment or merge of PR #6/#7.

## Objective

Restore repository-level CI without changing application behavior. CI should:

1. Establish supported Python versions.
2. Install the three existing package sets from declared extras.
3. Run offline unit/integration tests.
4. Run syntax, lint, type and metadata consistency checks.
5. Refuse raw datasets, credentials or secret values.
6. Keep external network tests explicitly disabled or separately approved.

## Compatibility policy

The repository currently declares:

| Package | `requires-python` | Ruff target | Test framework |
|---|---:|---:|---|
| Wildfire | >=3.12 | py312 | pytest |
| NEO | >=3.11 | py311 | pytest, pytest-mock, respx |
| Security | >=3.12 | py312 | pytest |

Proposed policy:

- Run NEO on Python 3.11.
- Run Wildfire and Security on Python 3.12.
- Do not advertise Python 3.13 until dependency compatibility is tested.
- Add a root workflow matrix only after the package boundaries are stable.
- Do not merge lockfiles or dependency upgrades until their effects are reviewed.

No package should receive a broad geospatial or ML dependency stack until a project-specific need is documented.

## Proposed workflow jobs

### Job 1 — NEO offline tests

Environment:

- Python 3.11
- Ubuntu
- `cd projects/07-neo`
- `python -m pip install -e '.[dev]'`

Checks:

- `python -m compileall -q src tests`
- `python -m pytest -m 'not online'`
- `python -m ruff check src tests`
- `python -m mypy src`

Offline tests must use mocked/respx fixtures. Network-dependent tests must remain opt-in and must not depend on secrets.

### Job 2 — Wildfire offline tests

Environment:

- Python 3.12
- Ubuntu
- `cd projects/01-wildfire`
- `python -m pip install -e '.[dev]'`

Checks:

- `python -m compileall -q src tests`
- `python -m pytest`
- `python -m ruff check src tests`

FIRMS network tests must be excluded or marked offline-safe. Do not add live credentials to CI.

### Job 3 — Security tests

Environment:

- Python 3.12
- Ubuntu
- `cd security`
- `python -m pip install -e '.[dev]'`

Checks:

- `python -m compileall -q .`
- `python -m pytest`
- `python -m ruff check .`

The workflow must preserve the documented Security boundaries:

- fake runtime may run locally
- Firecracker lifecycle is not production integrated
- eBPF auditor is observation-only
- local policy gate must not contact external OPA

### Job 4 — metadata validation

Environment:

- Python 3.12
- Repository root

Checks should be a separately reviewable script or workflow step:

- JSON parses under `projects/*/manifest.json`
- CSV parses under `data_registry/`
- project register IDs map 01–20 to existing directories
- manifest project IDs match directory IDs and project names where fields exist
- no manifest changes status to `VERIFIED` without evidence fields
- required verification status fields exist
- no raw-data download flag is set without a separately approved sample record
- Markdown local links resolve
- no credential-like values or private-key markers are introduced

This job may run without provider network access.

### Job 5 — secret/dependency policy

Required checks:

- repository secret scanning
- dependency vulnerability check, after a stable lock/pin decision
- `.env` and `.env.*` exclusion verification except `.env.example`
- no raw/interim data directories added
- no credential-bearing URLs or environment values in docs

Secret scanning is not a substitute for dependency review or provider-license review.

## Proposed triggers

- Pull requests targeting `main`
- Pushes to `main`
- Manual dispatch for controlled external checks

For pull requests that change package code, run the relevant package job. Run metadata validation for every PR. Security tests should remain independent of external services.

## External network policy

Provider verification is not an ordinary CI check yet because:

- provider responses can change
- Earthdata services may require authentication
- public reachability does not establish redistribution rights
- network failures can create flaky builds

Until a stable service contract exists:

- use offline fixtures for code tests
- run no live NASA/JPL check in normal CI
- allow a separately approved, manual provider-verification workflow
- require an evidence artifact and reviewer sign-off before status promotion

## Evidence and artifacts

CI may upload only:

- test report summaries
- lint/type summaries
- metadata validation reports
- provider response headers/status and minimal public metadata after approval

CI must not upload:

- raw or restricted datasets
- API keys or credentials
- private environment files
- private user data
- large Earth science archives

Raw sample data should remain outside Git and, where appropriate, outside CI artifacts.

## Dependency implementation order

1. Add a root CI workflow with the five package/metadata jobs.
2. Verify the smallest dev extras needed by each package.
3. Add a lock/constraint policy after confirming package compatibility.
4. Add provider-verification workflow only after owner approval and evidence schema.
5. Add geospatial dependencies only after the selected pilot formats and CRS requirements are established.

Do not add every geospatial or ML library to a global environment.

## Acceptance criteria

The restoration is complete only when:

- [ ] All three package jobs run on a supported Python matrix.
- [ ] NEO, Wildfire and Security test collection succeeds or failures are explicitly reported.
- [ ] No external provider call is required for normal PR CI.
- [ ] Metadata JSON/CSV/project mapping checks pass.
- [ ] Link and secret checks pass.
- [ ] CI reports no raw dataset or credential artifact.
- [ ] CI owner records actual command output and environment.
- [ ] Existing `main` remains unchanged if CI setup is intentionally proposed rather than approved.

## Proposed validation baseline

Before this proposal is implemented, the known baseline is:

- `python -m compileall -q projects security scripts` completed successfully on the audited `main`.
- Pytest was unavailable in the earlier audit environment; package test suites could not be collected.
- Ruff was unavailable in that environment.
- The current repository has no workflows or root lockfile.

These facts must not be relabeled as successful test results.

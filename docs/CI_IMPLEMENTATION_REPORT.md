# CORTEXX — CI Restoration Implementation Report

**Date:** 2026-12-14
**Branch:** `ci/restore-repository-validation`
**Base:** `main` at `c766805f2b3e147e6e121c368b1f6f2d29789ba6`
**Scope:** Repository CI, offline metadata validation and documentation of actual local check results.

## Summary

Added a repository GitHub Actions workflow and a standard-library validator for repository metadata and changed-file safety. No application source, dataset records, or scientific models were changed. The NEO package configuration preserves `backend` and `ml` as optional extras, while CI explicitly installs those extras for the NEO test matrix. No NASA/JPL request or dataset download was performed.

PR #9 was reviewed before implementation. It is open, targets `main`, has no submitted reviews, and its only reported check was CodeRabbit `SKIPPED`. The CI restoration proposal specifies Python 3.11 for NEO and 3.12 for Wildfire/Security. The workflow retains that policy and adds NEO Python 3.12 coverage because NEO declares `requires-python >=3.11`.

## Files added

| File | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Separate metadata, Wildfire, NEO, and Security checks on PRs to `main`, pushes to `main`, and manual dispatch |
| `scripts/validate_repository_metadata.py` | Offline JSON/CSV parsing, 20-project register/directory validation, manifest ID checks, local link checks, secret-pattern scan, and raw/environment-file exclusion checks |
| `docs/CI_IMPLEMENTATION_REPORT.md` | Scope, commands, results, and remaining CI-runtime validation status |

## Package configuration reviewed

| Package | Declared Python support | Dev dependencies used by CI | CI Python |
|---|---|---|---|
| `projects/01-wildfire` | `>=3.12` | `httpx`, `pytest`, `ruff` | 3.12 |
| `projects/07-neo` | `>=3.11` | pytest tools, `respx`, Ruff, Mypy | 3.11 and 3.12 |
| `security` | `>=3.12` | `pytest`, `ruff` | 3.12 |

Wildfire and Security install with `python -m pip install -e ".[dev]"`; NEO installs with `python -m pip install -e ".[backend,ml,dev]"` so optional backend and ML modules are covered without making those libraries mandatory for every NEO API client installation. CI runs no live NASA/JPL calls. NEO excludes tests marked `online`; Wildfire tests use their existing local/mocked fixtures. Security tests run the package's existing suite.

## Exact local validation results

Recorded on Linux with Python **3.12.3**. The initial local runs used the then-current NEO dependency declaration. The follow-up packaging correction restores optional `backend` and `ml` extras and changes the CI install command; a fresh hosted run on the corrected commit is still required to validate that exact configuration.

### Wildfire — `projects/01-wildfire`

Commands:

```text
python -m pip install -e ".[dev]"     SUCCESS
python -m compileall -q src tests     SUCCESS (no output)
python -m pytest                      26 passed, 1 warning in 1.36s
python -m ruff check src tests        All checks passed!
```

The test warning is a dependency deprecation warning from the installed Starlette/httpx test client integration. No test failed.

### NEO — `projects/07-neo`

Commands:

```text
python -m pip install -e ".[backend,ml,dev]" SUCCESS (recorded dependency set; corrected extras layout awaits fresh CI)
python -m compileall -q src tests     SUCCESS (no output)
python -m pytest -m "not online"      51 passed in 2.57s
python -m ruff check src tests        All checks passed!
python -m mypy src                    Success: no issues found in 11 source files
```

Python 3.11 is declared supported and is configured in the GitHub Actions matrix, but no Python 3.11 interpreter is installed in this local environment. Its result depends on the PR workflow run.

### Security

Commands:

```text
python -m pip install -e ".[dev]"     SUCCESS
python -m compileall -q .             SUCCESS (no output)
python -m pytest                      41 passed in 2.85s
python -m ruff check .                All checks passed!
```

### Repository validation

The validator reported:

```text
CSV files parsed: 3
JSON files parsed: 0
project IDs validated: 20
project manifests checked: 0
Markdown files link-checked: 1
changed text files secret-scanned: 3
tracked and changed paths safety-checked: 180
Repository metadata validation passed.
```

On the `main` baseline there are no dataset manifest JSON files; the validator therefore reports zero manifests rather than implying any were checked. It checks every manifest when present. Candidate manifests from PR #7 are separately exercised during implementation validation, and remain `UNVERIFIED`.

The PR #7 branch was checked in a temporary Git worktree with the new validator:

```text
CSV files parsed: 4
JSON files parsed: 20
project IDs validated: 20
project manifests checked: 20
Markdown files link-checked: 43
changed text files secret-scanned: 68
tracked and changed paths safety-checked: 243
Repository metadata validation passed.
```

The 20 PR #7 manifests all passed structural consistency validation; this does not verify their providers, licenses, or source availability and does not change their `UNVERIFIED` status.

The changed Markdown link check runs in the workflow when documentation changes. It does not silently waive broken links in changed files. Existing unrelated documentation links are not rewritten as part of this CI-only change.

## GitHub-hosted CI result and failure investigation

The manually dispatched GitHub Actions run [49400123435](https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/49400123435) completed with an overall **failure**:

| Job | Result |
|---|---|
| Repository metadata and safety | PASS |
| Wildfire tests (Python 3.12) | PASS |
| Security tests (Python 3.12) | PASS |
| NEO tests (Python 3.11) | BLOCKED — 50 passed, 1 failed |
| NEO tests (Python 3.12) | BLOCKED — 50 passed, 1 failed |

Both NEO jobs fail the existing `tests/test_cli.py::TestCLI::test_sbdb_help` assertion. The test expects the literal substring `--des`; GitHub Actions captured ANSI-styled help output where color escape sequences split the option text, so that assertion fails. NEO package installation and compilation succeeded on both Python versions. Ruff and Mypy steps were skipped after pytest failed.

### Root cause and reproduced behavior

The test and assertion are unchanged: `assert "--des" in result.stdout`. Typer's installed Rich help formatter sets `FORCE_TERMINAL = True` when the `GITHUB_ACTIONS` environment variable is present. That forces styled terminal output even though `typer.testing.CliRunner` captures stdout; ANSI escape sequences appear between the option characters, so the literal substring is absent.

Reproduced locally on Python 3.12.3 with the installed NEO development dependencies:

| Environment | Focused `test_sbdb_help` result |
|---|---|
| Default local environment | PASS |
| `CI=true GITHUB_ACTIONS=true` | FAIL with the same ANSI-containing output |
| `GITHUB_ACTIONS=true NO_COLOR=1` | FAIL; NO_COLOR does not override Typer's forced terminal |
| `GITHUB_ACTIONS=true TERM=dumb` | PASS; no ANSI sequences and literal `--des` is present |

The full NEO suite also passed locally under `GITHUB_ACTIONS=true TERM=dumb`: **51 passed in 1.83s**.

After applying the CI-only setting to the workflow, full local regression results were:

| Python | NEO tests (`GITHUB_ACTIONS=true TERM=dumb`) | Ruff | Mypy |
|---|---|---|---|
| 3.11.18 | 51 passed in 1.92s | Passed | No issues in 11 source files |
| 3.12.3 | 51 passed in 2.80s | Passed | No issues in 11 source files |

The shared workflow change was also followed by local regression runs: Wildfire **26 passed** (one existing Starlette/httpx deprecation warning) and Ruff passed; Security **41 passed** and Ruff passed. The repository metadata validator and workflow YAML parse checks passed.

### CI-only corrective change

Set `TERM: dumb` only on the NEO pytest step in `.github/workflows/ci.yml`. This is a standard terminal capability setting for this non-interactive test process; it disables Rich color detection while keeping the test, application, and runtime dependencies unchanged. It does not set private Typer environment switches or weaken/skip the assertion.

Corrective commit: [`3db92131213272ceb7313e7697f67262f9f36280`](https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/commit/3db92131213272ceb7313e7697f67262f9f36280).

The manually dispatched GitHub Actions run [49401888882](https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/49401888882), on that commit and associated with PR #10, completed successfully:

| GitHub-hosted job | Runtime | Result |
|---|---|---|
| Repository metadata and safety | Python 3.12 | PASS |
| Wildfire | Python 3.12.16 | 26 passed, 1 warning in 1.35s; Ruff passed |
| Security | Python 3.12.16 | 41 passed in 2.32s; Ruff passed |
| NEO | Python 3.11.18 | 51 passed in 1.31s; Ruff passed; Mypy reported no issues in 11 source files |
| NEO | Python 3.12.16 | 51 passed in 1.25s; Ruff passed; Mypy reported no issues in 11 source files |

The separate pull-request-triggered run [49401873662](https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/49401873662) concluded `action_required`. PR #10's check rollup still shows only CodeRabbit `SKIPPED`; the manually dispatched successful jobs are visible in Actions but are not attached as PR check runs. Repository-owner approval/configuration is still needed for the PR-triggered workflow checks to appear on the PR. This approval issue is separate from the successful manual run.

## Workflow behavior and safety

- CI is triggered for pull requests targeting `main`, pushes to `main`, and manual dispatch.
- Normal CI runs only offline unit tests and static/local repository checks.
- Provider availability, licenses and redistribution rights are not tested or inferred by CI.
- JSON and CSV syntax is checked offline; the project register is required to contain IDs `01`–`20`, exactly once, and those IDs must map to existing numbered project directories.
- Project manifests, when present, must map to their containing project directory. A `VERIFIED` claim requires explicit license, redistribution, timestamp, and evidence fields.
- Local Markdown links are checked for changed Markdown files.
- The validator scans changed text for common credential/private-key patterns and rejects tracked credentials, environment files other than `.env.example`, common raw-data paths, and raster/HDF/NetCDF/Zarr files.
- CI has read-only repository permissions and uploads no artifacts.

## Acceptance status and remaining validation

| Criterion | Result |
|---|---|
| Dedicated branch; no application edits | PASS |
| Isolated package CI jobs | IMPLEMENTED |
| Explicit Python versions | IMPLEMENTED; local run uses 3.12.3 |
| Offline JSON/CSV and all 20 project IDs | PASS locally; manifest branch coverage also checked |
| Changed Markdown local links | IMPLEMENTED; tested by the workflow when changed Markdown exists |
| Secret-pattern and raw-data exclusions | PASS locally on the changed files and tracked baseline |
| No live provider tests in normal CI | PASS by workflow design |
| No dataset or credential added | PASS by diff review and local scan |
| GitHub Actions result | PASS on manual dispatch run 49401888882; PR-triggered check approval remains blocked |
| NEO Python 3.11 GitHub test result | PASS: 51 passed; Ruff and Mypy passed |
| NEO Python 3.12 GitHub test result | PASS: 51 passed; Ruff and Mypy passed |

The manually dispatched CI suite passed all jobs on its earlier commit. The packaging/validator follow-up commits require a fresh PR-triggered run; no workflow run is currently attached to the latest head. The PR-triggered workflow has previously required owner approval and did not populate PR checks. PR #10 remains open and unmerged.


## Follow-up forensic corrections (2026-12-18)

- Corrected changed-path parsing to split Git `-z` output on the actual NUL byte, not the two-character backslash-zero sequence.
- Restored NEO `backend` and `ml` dependencies to optional extras and restored the `neo-fetch-jpl-neo` and `neo-validate-jpl-dataset` console entry points from the base configuration.
- Added `pandas-stubs` to development tooling and changed the NEO CI installation to `.[backend,ml,dev]`, retaining optional runtime dependencies for ordinary users.
- The NEO Mypy override for `neo_api.backend.persistence` still relaxes `disallow_untyped_defs`; this is explicitly a type-coverage exception, not a full strict type-check of that module. It should be removed only after the module is fully annotated and Mypy passes without the override.
- These follow-up commits have not yet received a fresh GitHub Actions run. No merge has been performed.

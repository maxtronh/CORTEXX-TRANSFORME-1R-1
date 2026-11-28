# Sprint 2.1.3 — Baseline Audit (Pre-Fix)

**Audit date:** 2026-11-28
**Branch:** `feat/scientific-data-pipeline-sprint-2`
**HEAD at audit:** `44a62cb Publish NASA 20X CORTEXX project baseline`
**Repository:** `E:\CORTEXX-TRANSFORMERS`
**Auditor role:** delivery lead (repository inspection + command execution)

This document records the state of the repository **before** any Sprint 2.1.3 repairs.
It exists to separate what the previous agent *claimed* from what the repository
actually contained.

---

## 1. Environment (verified)

| Item | Value | Evidence |
| --- | --- | --- |
| OS shell | Windows / PowerShell | session environment |
| Python | 3.11.9 | `py --version` |
| pytest | 9.2.0 | `py -m pytest --version` |
| pytest plugins | anyio 4.16.0, cov 7.1.0, mock 3.17.0, respx 0.23.1 | pytest session header |
| Rootdir detected | `E:\CORTEXX-TRANSFORMERS` | pytest session header |

No virtual environment was active; the global Python 3.11.9 interpreter was used.

---

## 2. Git state (verified)

```
$ git branch --show-current
feat/scientific-data-pipeline-sprint-2

$ git log --oneline -3
44a62cb Publish NASA 20X CORTEXX project baseline
61d9dc8 feat: add NEO Analytics API client with SBDB and CAD implementations
7468030 chore: initial commit - promote starter kit to root
```

`git status --short` showed **every Sprint 2 artifact as untracked**:

```
?? data/
?? docs/sprint-1/
?? fix_firms.py
?? projects/01-wildfire/pipeline.py
?? projects/07-neo/src/neo_api/client/cad_client.py
?? projects/07-neo/src/neo_api/client/sbdb_client.py
?? shared/data_ingestion/__init__.py
?? shared/data_ingestion/configuration.py
?? shared/data_ingestion/connectors/
?? shared/data_ingestion/exceptions.py
?? shared/data_ingestion/validation/
?? test_firms.py
?? tests/
```

Consequences:

- No Sprint 2 work is protected by version control. A single careless command would
  destroy it. This was preserved, not reset.
- The NEO client files are also untracked, although commit `61d9dc8` claims to add
  "NEO Analytics API client". The committed NEO client and the working-tree NEO client
  are therefore different artifacts.

---

## 3. Claim-by-claim verification

The handoff listed nine claims. Each was checked against files and commands.

| # | Claim | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | 20 scientific AI project registrations | **VERIFIED** | `projects/` contains 20 directories; `docs/PROJECT_REGISTER.csv` has 20 rows; `data/registry/dataset_registry.json` → `dataset_registry.projects` has 20 entries |
| 2 | Shared data ingestion infrastructure | **PARTIAL** | `shared/data_ingestion/` exists with `configuration.py`, `exceptions.py`, `connectors/`, `validation/`. Imports resolve. No provenance/normalization module despite the package docstring claiming one |
| 3 | HTTP connectors | **PARTIAL** | `http_connector.py` and `base_connector.py` exist and import. `HTTPConnector` can only parse JSON, so it cannot serve a CSV API such as FIRMS |
| 4 | Validation engine | **VERIFIED (exists)** | `validation/engine.py` and `validation/result.py` import; `ValidationEngine`, `ValidationResult`, `ValidationIssue`, `DatasetValidationResult` present |
| 5 | Ingestion configuration | **VERIFIED (exists)** | `configuration.py` defines `IngestionConfig` with `from_env()` and `to_dict()` |
| 6 | Custom exceptions | **VERIFIED** | `exceptions.py` defines 8 exception classes on a common base |
| 7 | Project 07 NEO API client | **PARTIAL** | `projects/07-neo/src/neo_api/client/{base,cad,sbdb}_client.py` exist but are untracked; not exercised in this sprint |
| 8 | Project 01 Wildfire FIRMS connector | **PRESENT BUT NON-FUNCTIONAL** | Compiles, imports, and constructs, but its parse path cannot return records. Defects in §4.1 |
| 9 | Project 01 Wildfire pipeline foundation | **FALSE** | `projects/01-wildfire/pipeline.py` is a 22-line file ending mid-import. No pipeline class, no `main`, no execution path |
| 10 | Dataset audit reports | **PARTIAL** | `data_registry/DATASET_REGISTER.csv` has 8 dataset rows covering only projects 01, 02, 06, 07 — not 20 |
| 11 | Master architecture documentation | **FALSE** | `docs/PROJECT_INDEX.md` links `MASTER_ARCHITECTURE.md`, `MASTER_DATASET_REGISTRY.md`, `MASTER_TECH_STACK.md`, `MASTER_API_ARCHITECTURE.md`; none of these files exist (14 files total in `docs/`) |
| 12 | Offline Wildfire synthetic test fixtures | **PRESENT BUT INVALID** | `tests/offline/fixtures/wildfire/synthetic_firms.csv` exists but is not FIRMS schema. Defects in §4.2 |
| 13 | Test structure with 8 test functions | **FALSE (source missing)** | `tests/offline/test_wildfire_pipeline.py` does not exist. Only `__pycache__` remains |
| 14 | FIRMS connector syntax fixed | **MISLEADING** | The file compiles, but "syntax fixed" was achieved by a string-replacement scratch script (`fix_firms.py`) that left unreachable and `None`-returning logic |
| 15 | Pipeline syntax verified | **MISLEADING** | A 22-line stub compiles trivially; it has no behavior to verify |
| 16 | Imports verified | **PARTIAL** | `import shared.data_ingestion.connectors.firms_connector` succeeds. A scratch `test_firms.py` imports `from pipeline import main`, which does not exist |
| 17 | Actual test execution pending | **CONFIRMED** | No test run is recorded anywhere. pytest cache holds exactly one node id |

---

## 4. Defect inventory

### 4.1 `shared/data_ingestion/connectors/firms_connector.py`

The module compiles and imports. `py -m compileall -f -q shared projects\01-wildfire`
returned exit code 0, and
`py -c "import shared.data_ingestion.connectors.firms_connector"` printed `IMPORT OK`.
Compilation is not correctness.

| ID | Defect | Consequence |
| --- | --- | --- |
| F-1 | `_parse_firms_csv` reads `response.get("response", "")` | `HTTPConnector` returns parsed JSON or `{"data": ...}`; the key `"response"` is never produced |
| F-2 | Parser only activates when the text contains `",datetime"` | Real FIRMS CSV has no `datetime` column, so the parser never matches real data |
| F-3 | Unreachable `return response` after a `return {...}`; every other path falls through | Function returns `None` for most inputs |
| F-4 | `line.split(",")` manual parsing | Breaks on quoted fields containing commas |
| F-5 | `HTTPConnector` forces `Accept: application/json` and JSON parsing | A CSV response raises `DataFetchError: Failed to parse JSON response` |
| F-6 | Constructor arguments ignored; hardcoded `3` and `1.5` | Timeout/retry configuration has no effect |
| F-7 | bbox validation message says `max_lon, max_lon` | Wrong error text for callers |
| F-8 | Duplicate `timezone` import, unused `urlencode`/`Optional`/`List`, dead `FIRESMokeTestResponse` | Dead code and confusion |

### 4.2 `tests/offline/fixtures/wildfire/synthetic_firms.csv`

| ID | Defect | Consequence |
| --- | --- | --- |
| D-1 | Header is `datetime,latitude,longitude,...` | `datetime` is not a FIRMS column; real columns are `acq_date` + `acq_time` |
| D-2 | Values are longitude,latitude while the header says latitude,longitude | First record is `-122.45, 38.12` — a California longitude written into the latitude column |
| D-3 | `#` comment lines embedded in CSV | Not valid CSV; the parser did not skip them |
| D-4 | Leading spaces inside numeric values (` -122.45`, `  38.12`) | Requires whitespace stripping that the parser did not do |
| D-5 | `confidence` values `3,4,2,5` | Not MODIS (`l/n/h`, 0–100) or VIIRS (0–100) confidence encoding |
| D-6 | No `frp`, `bright_t31`, `satellite`, `instrument` columns | Loses the fields a wildfire analysis would need |

### 4.3 `projects/01-wildfire/pipeline.py`

- 22 lines, ending immediately after imports. There is no `main`, no class, no function.
- Inserts `.../shared` into `sys.path` and then imports `shared.data_ingestion...`, so
  the path insert does not serve the import it precedes.
- Imports `ValidationIssue` from `validation.engine` (works only because `engine.py`
  re-exports it via `from .result import ...`).

### 4.4 Test evidence

`py -m pytest tests/offline/test_wildfire_pipeline.py -v` produced:

```
ERROR: file or directory not found: tests/offline/test_wildfire_pipeline.py
collected 0 items
no tests ran in 0.03s
Exit code: 1
```

`.pytest_cache/v/cache/nodeids` contained exactly one entry:

```json
["tests/offline/test_wildfire_pipeline.py::test_firms_connector_syntax"]
```

The surviving `__pycache__/test_wildfire_pipeline.cpython-311-pytest-9.2.0.pyc`
contains eight test-function names:

```
test_firms_connector_syntax, test_synthetic_csv_parsing, test_validation_engine,
test_empty_dataset, test_malformed_csv, test_missing_required_fields,
test_pipeline_execution, test_utc_timestamps
```

Its module-level constants include a `__main__` block, `print`, `exit`,
`traceback.print_exc`, and the string
`"Results: " ... " passed, " ... " failed out of " ... " tests"`.
The deleted file was therefore a **hand-rolled script runner**, not a pytest suite.
Only one test was ever collected by pytest. The claim "8 test functions created"
is true only in the sense that eight function names once existed in a deleted file.

### 4.5 Documentation integrity

- `projects/01-wildfire/AI_FEATURES.md` begins
  `# PROJECT_OVERVIEW.md — Agricultural Intelligence` and describes NASA POWER,
  SMAP and crop analysis with owner **Sumit**. It is Project 02 content filed under
  Project 01. This is a real documentation defect, not a formatting nit.
- `projects/01-wildfire/README.md` still says `Status: Not started`.
- No `docs/sprint-2/` directory existed before this audit.
- Four master documents referenced by `docs/PROJECT_INDEX.md` are missing (§3 row 11).

---

## 5. Scratch artifacts found

| File | Purpose | Disposition |
| --- | --- | --- |
| `fix_firms.py` | Rewrites `firms_connector.py` by literal string replacement; uses `ast.parse` to "verify syntax" | Left in place; recommended for removal by the owner |
| `test_firms.py` | Imports `from pipeline import main`, which does not exist; inserts `shared` on `sys.path` | Left in place; recommended for removal by the owner |

Neither file is part of the deliverable. Both are evidence of how the previous
"fixes" were applied: by mutating source text until it parsed, not by correcting logic.

---

## 6. Baseline conclusion

At the start of this session, Sprint 2.1.3 had **no executable verification path**:

- The test file was absent.
- The pipeline was a stub.
- The connector could not return records.
- The fixture was not FIRMS schema and had swapped coordinates.

Sprint 2.1.3 could not be marked verified on the basis of the previous report.
The repair scope was therefore: connector, fixture, pipeline, tests, and this report.

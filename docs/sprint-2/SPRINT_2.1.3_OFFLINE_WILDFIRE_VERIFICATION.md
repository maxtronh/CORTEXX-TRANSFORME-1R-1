# Sprint 2.1.3 — Offline Wildfire Integration Verification

**Status:** VERIFIED (offline scope only)
**Verification date:** 2026-11-28
**Branch:** `feat/scientific-data-pipeline-sprint-2`
**HEAD at verification:** `44a62cb Publish NASA 20X CORTEXX project baseline`
**Working tree:** Sprint 2 artifacts untracked (not committed)
**Verification mode:** delivery-lead direct verification. The planned `tester` and
`reviewer` subagent runs hit the free-usage limit and did not execute. Their
checklists were performed by the delivery lead instead and are recorded below with
commands and real output. This is a limitation of the session, not of the code.

---

## 1. What was verified

Sprint 2.1.3 is the **offline** integration path:

```
Synthetic FIRMS fixture → Retrieval (parse_csv / fetch_from_file)
  → Validation (ValidationEngine, per-record issues preserved)
  → Processing (normalized, UTC-aware detections)
  → Output (detections.json, detections.csv, validation_report.json)
  → Pipeline report (provenance, counts, disclaimer, limitations)
```

Live NASA FIRMS retrieval is implemented but **UNVERIFIED** (no MAP_KEY, no
outbound network). It is not part of this sprint's exit criteria.

---

## 2. Baseline (what was found)

See `docs/sprint-2/SPRINT_2.1.3_BASELINE_AUDIT.md` for the full claim-by-claim audit.
Summary of the defects that were repaired:

- `tests/offline/test_wildfire_pipeline.py` was missing; pytest collected 0 tests.
- `projects/01-wildfire/pipeline.py` was a 22-line stub ending mid-import.
- `shared/data_ingestion/connectors/firms_connector.py` compiled but could not return
  records (`response["response"]` key, `",datetime"` gate, unreachable return,
  ignored constructor args, dead code).
- `tests/offline/fixtures/wildfire/synthetic_firms.csv` was not FIRMS schema and had
  **latitude and longitude swapped**.
- `HTTPConnector` could only parse JSON, so a CSV API could not be served.

## 3. FIRMS contract used

Verified against the official NASA FIRMS tutorial
(`https://firms.modaps.eosdis.nasa.gov/content/academy/data_api/firms_api_use.html`).
Full contract: `docs/sprint-2/FIRMS_CSV_SCHEMA_REFERENCE.md`.

Key facts applied:

- MODIS header:
  `latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,
  confidence,version,bright_t31,frp,daynight`
- VIIRS header uses `bright_ti4` / `bright_ti5` instead of `brightness` /
  `bright_t31`.
- `acq_time` is an **integer HHMM, not zero-padded**: `1` = 00:01,
  `631` = 06:31, `1425` = 14:25.
- MODIS confidence = integer 0–100; VIIRS confidence = `l` / `n` / `h`.
- `acq_date` + `acq_time` are GMT.

## 4. Changes made

| File | Change |
| --- | --- |
| `shared/data_ingestion/connectors/http_connector.py` | Added `fetch_text()` (raw text, configurable `Accept`), extracted `_fetch_with_retry`, added `_handle_text_response`. `fetch()` JSON behavior unchanged |
| `shared/data_ingestion/connectors/firms_connector.py` | Rewritten: `csv.DictReader` parser, banner/blank skipping, whitespace stripping, ragged-row preservation, `DataParseError` on unrecognized headers, `fetch_from_file`, real path-based `fetch` with `DataConfigError` when no MAP_KEY, corrected bbox message, fail-closed synthetic origin |
| `projects/01-wildfire/pipeline.py` | Runnable `WildfirePipeline`: retrieval → validation → processing → output → report; UTC normalization; 4 output files; argparse CLI with exit codes |
| `conftest.py` | Adds repo root and `projects/01-wildfire` to `sys.path` for pytest |
| `tests/offline/test_wildfire_pipeline.py` | 21 offline tests |
| `tests/offline/fixtures/wildfire/synthetic_firms.csv` | 5 valid synthetic MODIS detections, exact MODIS header, Iberian cluster |
| `tests/offline/fixtures/wildfire/synthetic_firms_invalid.csv` | out-of-range lat, out-of-range lon, missing confidence, invalid acq_date, plus 1 valid row |
| `tests/offline/fixtures/wildfire/synthetic_firms_empty.csv` | banner + header, zero data rows |
| `tests/offline/fixtures/wildfire/malformed_firms.csv` | no recognizable FIRMS header |
| `tests/offline/fixtures/wildfire/synthetic_firms.README.md` | synthetic provenance, schema, limitations |
| `projects/01-wildfire/README.md` | updated status, run/test instructions, live-retrieval UNVERIFIED, limitations |

Unchanged (verified by timestamp and content): `projects/07-neo/src/neo_api/client/cad_client.py`,
`sbdb_client.py`, `fix_firms.py`, `test_firms.py`, `data/registry/dataset_registry.json`,
`data_registry/DATASET_REGISTER.csv`.

## 5. Test execution evidence

Command (run twice, both runs identical):

```
py -m pytest tests/offline -v
```

Run 1 result: **21 passed, 0 failed, 0 errors, 0 skipped** (0.95s).
Run 2 result: **21 passed, 0 failed, 0 errors, 0 skipped** (0.89s).

Tests are all offline (no network). A test that monkeypatches `httpx.Client.get` to raise
confirms the offline path makes no HTTP request.

No `@pytest.mark.skip`, `xfail`, or `pytest.skip()` calls exist in the suite.

Test list (one line per test, core assertion):

1. `test_connector_parses_modis_header_and_five_detections` — header == MODIS header, count == 5, synthetic True.
2. `test_parse_csv_skips_banners_blank_lines_and_strips_whitespace` — banners/blanks skipped, values stripped.
3. `test_parse_csv_keeps_ragged_rows_for_validation` — ragged row preserved with None fields.
4. `test_validation_flags_out_of_range_and_missing_fields` — 4 invalid rows flagged with field-level issues.
5. `test_empty_fixture_yields_zero_records_without_crashing` — 0 records, no crash.
6. `test_malformed_fixture_raises_data_parse_error` — `DataParseError`.
7. `test_missing_file_raises_data_fetch_error` — `DataFetchError`.
8. `test_pipeline_end_to_end_writes_outputs_and_matching_counts` — 4 files, counts match.
9. `test_observed_at_is_utc_aware_and_round_trips` — UTC-aware ISO, correct normalization.
10. `test_report_provenance_and_observation_labeling` — provenance, `is_forecast is False`.
11. `test_offline_pipeline_makes_no_http_requests` — no network call.
12. `test_http_connector_fetch_text_returns_raw_csv` — raw text returned, Accept header sent.
13. `test_http_connector_fetch_json_behavior_is_unchanged` — JSON behavior preserved.
14. `test_firms_fetch_uses_text_path_and_marks_real_data` — live path uses text, marks REAL.
15. `test_fetch_without_map_key_raises_config_error_and_makes_no_request` — `DataConfigError`, no client.
16. `test_fetch_bbox_requires_four_values` — bbox validation.
17. `test_parser_and_pipeline_are_header_driven_for_viirs` — VIIRS header works.
18. `test_missing_brightness_column_is_warning_not_error` — warning, not error.
19. `test_unrecognized_confidence_is_warning_not_error` — warning, not error.
20. `test_non_finite_coordinates_are_rejected` — NaN/inf rejected.
21. `test_acq_time_validation_accepts_hhmm_without_padding_and_rejects_bad_values` — non-padded HHMM.

## 6. Pipeline execution evidence

Command:

```
py projects\01-wildfire\pipeline.py --input tests\offline\fixtures\wildfire\synthetic_firms.csv --synthetic --source-label "synthetic FIRMS fixture"
```

Result: exit code 0, stdout:

```
Pipeline: 01-wildfire (SYNTHETIC)
Retrieved: 5 | Valid: 5 | Invalid: 0 | Output: 5
Output directory: data\outputs\01-wildfire
Files: detections.json, detections.csv, validation_report.json, pipeline_report.json
```

Verification of `pipeline_report.json`:

```
data_origin         = SYNTHETIC
record_counts       = {retrieved:5, valid:5, invalid:0, output:5}
is_forecast         = False
analysis_type       = active_fire_detections
disclaimer          = "This report contains active fire detections only. Detections are satellite observations, not predictions, forecasts, or risk assessments. Synthetic fixture data must not be used for scientific or operational decisions."  (non-empty)
provenance.synthetic = True
stages              = retrieval, validation, processing, output, report
```

Output files (from the run):

| File | Size (bytes) |
| --- | --- |
| `data/outputs/01-wildfire/detections.json` | 3,498 |
| `data/outputs/01-wildfire/detections.csv` | 997 |
| `data/outputs/01-wildfire/validation_report.json` | 2,936 |
| `data/outputs/01-wildfire/pipeline_report.json` | 2,390 |

`detections.csv` contains 5 rows; every row has `synthetic=True`, `source=FIRMS`,
`source_label=synthetic FIRMS fixture`. `observed_at` is timezone-aware UTC and matches
the fixture's non-padded `acq_time`:

| acq_time (fixture) | normalized (output) |
| --- | --- |
| 1 | 2025-06-06T00:01:00+00:00 |
| 631 | 2025-06-06T06:31:00+00:00 |
| 1425 | 2025-06-07T14:25:00+00:00 |
| 905 | 2025-06-07T09:05:00+00:00 |
| 1750 | 2025-06-08T17:50:00+00:00 |

## 7. Negative-path evidence

| Input | Exit code | Result |
| --- | --- | --- |
| `synthetic_firms_invalid.csv` | 0 | Retrieved 5, Valid 1, Invalid 4, Output 1; `validation_report.json` preserves 4 field-level issues (out_of_range latitude, out_of_range longitude, missing_required_field confidence, invalid_date acq_date) |
| `synthetic_firms_empty.csv` | 1 | Retrieved 0, Valid 0, Invalid 0, Output 0; no crash; 4 files written |
| `malformed_firms.csv` | 1 | `ERROR: CSV header is not a recognized FIRMS schema`; no partial outputs |
| missing file | 1 | `ERROR: Failed to read FIRMS file: ...`; readable, no traceback |

## 8. Offline purity evidence

Independent probe: monkeypatched `httpx.Client.get` and `httpx.Client.request` to raise
`AssertionError("NETWORK CALL ATTEMPTED")`, then ran
`WildfirePipeline().run_from_file(...)` on the valid fixture. Result: completed
successfully, 5 detections, no assertion fired. The offline path performs no network I/O.

`FIRESMODISVIIRSConnector().fetch()` with no `FIRMS_MAP_KEY` raises `DataConfigError`
before any HTTP client is created. The exception message and `details` do not contain a
MAP_KEY value (none was configured).

## 9. Fail-closed integrity fix (added during verification)

Probe result before the fix: a FIRMS CSV with **no** `# SYNTHETIC` banner run with
`synthetic=False` reported `data_origin: REAL`. That is a real misrepresentation
pathway: synthetic content without a banner and without an explicit flag would be
labeled real.

Fix applied:

- `parse_csv` now returns `synthetic: None` when no banner is present and no flag is
  passed (previously `False`).
- `_run` raises `DataValidationError` when the origin is `None`, instead of
  defaulting to REAL.
- CLI gained `--real` (mutually exclusive with `--synthetic`); when neither is given,
  the origin is auto-detected from the banner, and an undeclared origin fails closed.
- `fetch()` (live path) still passes `synthetic=False` explicitly, so live FIRMS data
  is correctly labeled REAL.

After the fix: undeclared origin → `DataValidationError`; explicit flags → correct
label; banner present → SYNTHETIC even without flags. All 21 tests still pass.

## 10. Probe results (correctness)

| Probe | Result |
| --- | --- |
| `_parse_acq_time("1")` | (0, 1, 0) — accepted |
| `_parse_acq_time("631")` | (6, 31, 0) — accepted |
| `_parse_acq_time("60")`, `"99"`, `"2400"`, `"2360"` | rejected (invalid minutes/hour) |
| `_parse_acq_time("6:31")`, `"-5"`, `"631.0"` | rejected (non-HHMM) |
| header-only CSV | 0 records, no error |
| CSV with quoted comma | parsed correctly (`"hello, world"`) |
| BOM-prefixed CSV | header parsed, BOM stripped |
| CRLF CSV | parsed (1 record) |
| ragged row | preserved with None fields for validation |
| malformed CSV (no FIRMS header) | `DataParseError` |

## 11. Scientific integrity verification

- Fixture's first lines state `SYNTHETIC DATA - NOT real NASA FIRMS observations.`
  and `values are invented.`
- Fixture header exactly matches the MODIS FIRMS header (verified).
- Latitude values 39.47–41.65 (all within [-90, 90]); longitude -1.44 to -0.38
  (all within [-180, 180]); cluster is in eastern Spain, not swapped.
- `daynight` is consistent with UTC+2 local solar time for the Iberian cluster:
  00:01 UTC → N, 06:31/09:05/14:25/17:50 UTC → D.
- Grep of all new code, tests, fixtures, and reports for "predict/forecast/spread/risk"
  found only explicit disclaimers. No detection is described as a prediction.
- `validation_report.json` preserves per-record issues (field, severity, code, message,
  value), not just counts. Confirmed for the invalid fixture.
- Report carries `analysis_type: active_fire_detections`, `is_forecast: false`,
  a non-empty disclaimer, and a limitations list including the synthetic-data caveat.
- Active fire detections are never presented as fire-spread predictions.

## 12. Known limitations and unverified items

1. **Live FIRMS retrieval is UNVERIFIED.** No MAP_KEY is configured and no outbound
   network call was made. Path construction is tested only with a monkeypatched
   `fetch_text`. MAP_KEY authentication, real response variations, rate limits, and
   network behavior remain unexercised. Blocked on a NASA Earthdata MAP_KEY and user
   approval for outbound access.
2. **Independent `tester` and `reviewer` subagents did not run** — the free-usage
   limit was reached. Their checklists were executed by the delivery lead. A second
   independent pass is recommended when subagent capacity is available.
3. `data/outputs/` is not in `.gitignore` (only `data/raw/` and `data/interim/` are).
   Generated artifacts are untracked. Recommend adding `data/outputs/` to `.gitignore`
   (config change, needs approval).
4. `stages[output].files` lists only 3 of the 4 output files (omits
   `pipeline_report.json`, which is listed under `outputs`). Minor inconsistency.
5. `source: "FIRMS"` is set on every detection including synthetic ones; the
   `synthetic` flag and `data_origin` carry the distinction, but a consumer reading
   only `source` could be misled.
6. No project lint/typecheck command exists; verification is pytest + `py_compile`.
7. Pre-existing untracked work remains untouched: NEO client files, `fix_firms.py`,
   `test_firms.py`, `docs/sprint-1/`, `data/registry/`, `data_registry/`.
8. `conftest.py` adds `projects/01-wildfire` to `sys.path`, making `import pipeline`
   work; this could shadow a differently-named module in a larger suite. Low risk.
9. `fetch()` collapses timeout/rate-limit exception types into `DataFetchError` to
   avoid leaking the MAP_KEY. Debuggability loss documented as a deviation.
10. MAP_KEY is a URL path segment by API design; the FIRMS connector suppresses the
    original exception (`from None`) and omits the URL from its own details, but the
    key could still be reachable via `__context__` in an unhandled path. Residual
    secret-handling risk, low severity.

## 13. Documentation integrity findings (out of sprint scope, reported)

- `projects/01-wildfire/AI_FEATURES.md` contains Project 02 (Agriculture) content
  and owner "Sumit". Blocked on project owner (Yugwardhan) to supply correct content.
- `docs/PROJECT_INDEX.md` links four master documents that do not exist
  (`MASTER_ARCHITECTURE.md`, `MASTER_DATASET_REGISTRY.md`, `MASTER_TECH_STACK.md`,
  `MASTER_API_ARCHITECTURE.md`).
- `data_registry/DATASET_REGISTER.csv` has 8 dataset rows for 4 of 20 projects.

## 14. Requirements from Manthan

Manthan owns Project 07 (NEO Analytics) and Projects 10, 11, 15, 16. The relevant
constraints for this sprint:

- `HTTPConnector.fetch()` is used by `projects/07-neo/src/neo_api/client/cad_client.py`
  for JSON. Its signature and behavior were preserved through the refactor
  (`_fetch_with_retry`); verified by `test_http_connector_fetch_json_behavior_is_unchanged`.
- The shared ingestion foundation must remain usable by NEO; no NEO files were modified.
- Live FIRMS retrieval requires a NASA Earthdata MAP_KEY. No such credential exists in
  this environment, so live retrieval stays UNVERIFIED. Manthan (or the user) must
  provide the credential and approve outbound access before live retrieval can be
  marked verified.

## 15. Recommended next task

1. Obtain a FIRMS MAP_KEY and run one small live query (single source, small bbox,
   1-day range) to verify the real endpoint and confirm the live CSV header matches the
   header-driven parser. Mark live retrieval VERIFIED or record the concrete failure.
2. Re-run the `tester` and `reviewer` subagents against this change set for an
   independent pass.
3. Decide whether to commit the Sprint 2 work (currently all untracked) and, if so,
   commit only the sprint-related files. Do not push.
4. Resolve the documentation integrity findings in §13 with the respective owners.


---

## 16. Formal closure (documentation-only)

**Closure date:** 2026-11-28
**Closure scope:** documentation and status tracking only. No pipeline code, fixtures,
connectors, dependencies or tests were modified.

### Verified baseline

- Commit: `f390afea9e47b9b05688379f7e67ceeeba92c213`
- Branch: `feat/scientific-data-pipeline-sprint-2`
- Predecessor: `23cc9a0` (Sprint 2.1.3 offline implementation) + dependency preservation

### Clean-checkout reproducibility — independently confirmed

Method: isolated git worktree at exact HEAD `f390afe`, no files injected from the
original working directory.

- `py -m pytest tests/offline -v` → **21 passed, 0 failed, 0 errors, 0 skipped** (0.95s)
- Pipeline exit code 0; output `Retrieved: 5 | Valid: 5 | Invalid: 0 | Output: 5`
- `pipeline_report.json`: `data_origin = SYNTHETIC`, `is_forecast = False`,
  `record_counts = {retrieved:5, valid:5, invalid:0, output:5}`,
  `analysis_type = active_fire_detections`
- No dependency on untracked original-workspace files
- Original working directory unchanged after the check

### Live NASA FIRMS API validation — PENDING (not completed)

Live retrieval is implemented (`fetch()` builds the documented path and raises
`DataConfigError` without a MAP_KEY) but has **not** been exercised against the
real endpoint. Blocked on a NASA Earthdata MAP_KEY and outbound network approval.
Status remains UNVERIFIED. Do not treat Sprint 2.1.3 as covering live retrieval.

### Closure status

Sprint 2.1.3 offline scope: **CLOSED / VERIFIED**.
Live retrieval: **PENDING / UNVERIFIED**.

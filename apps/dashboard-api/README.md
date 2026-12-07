# CORTEXX Dashboard API (M1 + Sprint 2A — Read-only Overview)

Isolated FastAPI + Pydantic v2 + Uvicorn HTTP boundary for the CORTEXX
dashboard, under `apps/dashboard-api`. **Additive only; no scientific-core
changes; `brain/api` is not modified and `brain` is not imported.**

**Scope:** app factory, basic configuration, safe error handling foundation,
CORS restricted to local development origins, OpenAPI, `GET /api/v1/health`,
and the Sprint 2A read-only `GET /api/v1/overview` with explicit source
provenance and freshness. **No database, no authentication, no agent
execution, no live NASA/JPL, no secrets, no `.env`.**

## Endpoints
- `GET /api/v1/health` → `{ "status": "ok", "offline": true }`
- `GET /api/v1/overview` → read-only Overview facts, provenance, and warnings
- `GET /openapi.json`, `GET /docs`, `GET /api/v1/...` (OpenAPI auto)
- `GET /` → app name + docs pointer

## Read-only Overview (Sprint 2A)
`GET /api/v1/overview` composes only these fixed repository-relative sources:

| Source | Use | If missing/malformed |
|---|---|---|
| `PROJECT_MEMORY/TASK_GRAPH.json` | Milestone snapshot, exact statuses, snapshot HEAD | `memory: null` + warning |
| `PROJECT_MEMORY/AGENT_STATE.json` | Whitelisted policy fields: `sequence`, `parallel_execution_allowed`, presence of `active_lease` | `governance: null` + warning |
| `data_registry/DATASET_REGISTER.csv` | Total rows and exact `status` counts | `datasets: null` + warning |
| Git `HEAD` / branch | Repository identity and freshness comparison | `repository: null` + warning |

**Freshness:** `current` when the snapshot HEAD equals the current Git HEAD,
`stale` when both are known and differ, `unknown` when either cannot be
established. There is no age-based threshold.

**Milestone `pushed` provenance:** `true` and `false` are returned only when
`TASK_GRAPH.json` records them. A missing or `null` field returns `null`; the UI
renders it as "Unknown" and never substitutes `false`.

**Lease presence:** `active_lease` is reduced to a boolean. `null`, `false`,
empty strings, and empty objects mean no active lease; non-empty strings or
objects mean present. Other types degrade governance with
`agent_state_invalid`.

**Warnings:** optional-source failures return HTTP 200 with an explicit
`warnings[]` entry and `null` for the affected source. The API never invents a
count, status, or timestamp. Warning codes include `task_graph_missing`,
`task_graph_invalid`, `snapshot_head_missing`, `stale_snapshot`,
`agent_state_missing`, `agent_state_invalid`, `dataset_registry_missing`,
`dataset_registry_invalid`, `dataset_status_missing`, and `git_unavailable`.

**Not exposed:** absolute filesystem paths, environment secrets, conversation
IDs, team-lead IDs, handover identifiers, milestone notes/evidence/metrics,
authorized-file lists, or lease identifiers. `active_lease` is a boolean
presence flag only. The engine field is the configuration fact
`{"state":"not_connected","queries_enabled":false}`; no engine adapter is
imported or probed.

`Cache-Control: no-store`; GET only; existing CORS policy unchanged.

## Safe errors
`app.errors.register_exception_handlers` returns `{"error": {code, message,
retryable}}`; 4xx passes safe messages; **5xx returns generic
`internal_error` with no stack traces/detail.**

## Local setup (NOT executed here; requires explicit authorization)
```sh
# from apps/dashboard-api, with Python 3.11+ and the repo importable
pip install -e ".[dev]"      # NOT run in this task; no lockfile generated
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000   # http://127.0.0.1:8000
```
Already-installed in the current environment (not re-installed): FastAPI
0.143.5, Pydantic 2.14.3, pydantic-settings 2.16.3, uvicorn, httpx, pytest.
To run **without installing the package**, from `apps/dashboard-api`:
```sh
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python -m pytest -p no:cacheprovider -q
python -m ruff check --no-cache app tests
```
Repository paths are resolved from `app/services/paths.py` via `__file__`,
not from the process working directory, so the Overview source reads are
independent of where Uvicorn is started.

## Configuration (env, `DASHBOARD_API_*`, no secrets)
`app_name`, `version`, `environment`, `offline`, `cors_origins`.
`pydantic-settings` `env_prefix="DASHBOARD_API_"`, `extra="ignore"`,
**`env_file=None`**; **no `.env` file is read; no `.env` is created; no
secrets.** Set `DASHBOARD_API_*` as **real process environment variables**
(e.g. `DASHBOARD_API_OFFLINE=true`); `.env.example` is a **names-only
reference**, not a `.env`, and is not loaded. **M1 `GET /api/v1/health`
always returns `offline: true`.** CORS: `allow_credentials=false`,
`allow_methods=["GET"]`, `allow_headers=["Content-Type"]`, origins restricted
to local development.

## Scientific integrity
No scientific truth is computed. The Overview reports registry and milestone
metadata only; it does not invent results, quality scores, recent activity,
agent availability, pipeline throughput, or engine health. Scientific-engine
integration is a later milestone.

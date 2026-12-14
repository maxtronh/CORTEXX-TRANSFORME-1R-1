# CORTEXX Dashboard Architecture

**Phase: discovery + implementation planning ONLY. No implementation. Nothing invented.**
**Legend:** `[VERIFIED]` read/observed in repo; `[RECORDED]` in project memory, not re-run; `[PROPOSED]` recommendation; `[ASSUMPTION]`; `[BLOCKED]` needs decision/credential.

## 0. Repository preflight evidence `[VERIFIED]`
- **Root** `E:\CORTEXX-TRANSFORMERS`; **branch** `feat/scientific-data-pipeline-sprint-2`; **HEAD** `376249e27dd53e8c38435277a13ba74bc47ab862`; **not pushed; no upstream.** 
- **Preserve existing work:** `M .gitignore` (pre-existing additive; not discarded); `?? apps/`; **11 original untracked** preserved byte-identical; no reset/clean/restore; no commits. 
- **No `PROJECT_MEMORY`/`HANDOVER` modified.** `PROJECT_MEMORY` `parallel_execution_allowed=false`, `antigravity→opencode→cline`, `active_lease=null`. 
- **No DB/ORM/auth `[VERIFIED]`.** **No UI component library / no Tailwind `[VERIFIED]`.** `brain/api` is a 1-line stub; `brain` in-process, no network/forecast. Scientific core untouched.

## 1. Existing architecture `[VERIFIED]`
```
brain/ (34 py; offline scientific engine; no HTTP)
  core/      ScientificBrain, build_offline_brain, CapabilityRouter, Capability, PrivacyLevel, QueryRequest/Context, BrainError+, Clock/FixedClock/UTCClock, BrainSettings
  science/   claims, ir, decompose, measurements, alignment, verifier, validator, benchmark (M2.4.x; author-derived labels)
  knowledge/ InMemoryEvidenceIndex, GroundedRetriever, EvidenceIndex (deterministic TF; privacy/provenance/project; in-memory only)
  models/    Document, Chunk, EvidenceDescriptor, DraftClaim, ModelRequest/Response, ModelAdapter, ModelRegistry, EchoAdapter, ...
  api/ STUB   memory/ STUB   tools/ STUB   evaluation/ STUB   (not modified; not used by dashboard in planning)
shared/data_ingestion/ BaseConnector, HTTPConnector, FIRESMODISVIIRSConnector, ValidationEngine, ValidationResult, exceptions  (offline FIRMS verified; live FIRMS UNVERIFIED FIRMS_MAP_KEY; shared/eval|geo|preproc README stubs)
projects/ 20 scientific apps; only 01-wildfire + 07-neo(neo-api JPL SBDB/CAD httpx+Typer) have code `[VERIFIED]`
data_registry/DATASET_REGISTER.csv (8 rows; VERIFY/To audit)
PROJECT_MEMORY/ (PROJECT_STATE,TASK_GRAPH,HANDOVER,AGENT_STATE,EVIDENCE_INDEX,DECISIONS,RESOURCE_LEDGER,HISTORY; M2.4.18 NOT_STARTED)
apps/dashboard-web/  React18 + TS + Vite5 (M1; typecheck+build PASS; `dist/`)  `[VERIFIED]`
apps/dashboard-api/  FastAPI + Pydantic v2 + uvicorn; `GET /api/v1/health`→{status:ok,offline:true}; OpenAPI; safe-errors; local CORS GET; `env_file=None`; no DB/auth; `brain` NOT imported `[VERIFIED]`
```

## 2. Dashboard boundary `[PROPOSED]`
**Keep `apps/dashboard-api`** (M1; `apps/dashboard-api` is dashboard HTTP boundary). **Do NOT modify `brain/api`.** Dashboard-api is a thin **read-only adapter** over unchanged `brain`, `shared`, `projects/07-neo`, `PROJECT_MEMORY`, `data_registry`. **No scientific re-implementation; no DB; no scientific-truth in frontend; no agent execution.** Frontend calls dashboard-api; `VITE_API_BASE_URL`. **Not starting M2** — this is planning.

## 3. Module architecture (11 modules) `[PROPOSED; implemented vs proposed explicit]`
For each: purpose · UI · routes · API deps · reuse · data · states · authz · tests.

### 1. Dashboard Overview
- **Purpose:** honest snapshot: repo identity, HEAD, milestone summary, counts, `UNKNOWN`/`UNVERIFIED`, quick links. **No fabricated telemetry.**
- **UI:** KPI cards, milestone list, recent evidence, status chips, `UNKNOWN`. 
- **Route:** `/`. **API:** `GET /api/v1/overview`,`GET /api/v1/health`. **Reuse:** `PROJECT_MEMORY/PROJECT_STATE`,`TASK_GRAPH`,`EVIDENCE_INDEX`,`/api/v1/health`. 
- **Data:** `MilestoneSummary`,`HealthResponse`. **States:** `LoadingState`,`EmptyState`,`ErrorState`,`UNKNOWN`. **Authz:** `PUBLIC/INTERNAL`, read-only. **Tests:** render no-fabrication; error/empty; contract.
- **Implemented `[VERIFIED]`:** M1 `/` + `GET /api/v1/health`. **Proposed:** `GET /api/v1/overview` + module.

### 2. AI Operations
- **Purpose:** run `ScientificBrain.query`, inspect `QueryRequest/Result`, `ValidationResult`, abstention, limitations, evidence, forecast, route. **No producing truth; no fabricated citations.** 
- **UI:** query panel; answer; `abstained`; `is_forecast`; counts; limitations; contradictions; evidence links. 
- **Route:** `/brain`. **API:** `GET /api/v1/brain/capabilities`,`POST /api/v1/brain/query`,`GET /api/v1/brain/health`. **Reuse:** `ScientificBrain`,`CapabilityRouter`,`EchoAdapter`,`GroundedRetriever`,`ScientificValidator`. **Data:** `QueryRequest`,`QueryResult`,`ValidationResult`,`EvidenceDescriptor`. **States:** `abstained`,`insufficient`,`UNKNOWN`. **Authz:** privacy passthrough; no promotion. **Tests:** `MODEL_INTERPRETATION` not promoted; abstention; forecast; contradiction; no network.
- **Implemented `[VERIFIED]`:** `ScientificBrain` in-process; `brain.api` stub. **Proposed:** `/api/v1/brain/*` adapter + UI. **`PARTIALLY`.**

### 3. Agent Management
- **Purpose:** read-only view of agents/lease/sequence. **No agent execution; no parallel.** 
- **UI:** agent list, `active_lease`, `handover_status`, `sequence`, `parallel_execution_allowed`. 
- **Route:** `/agents`. **API:** `GET /api/v1/agents`,`GET /api/v1/agents/lease`,`GET /api/v1/agents/state`. **Reuse:** `PROJECT_MEMORY/AGENT_STATE`,`HANDOVER`,`TASK_GRAPH`. **Data:** `AgentState`. **States.** **Authz:** read-only. **Tests.**
- **Implemented `[VERIFIED]`:** `PROJECT_MEMORY` cross-IDE control; `brain.tools` STUB; no in-repo agent runtime; **no parallel**. **Proposed:** read-only. **`PARTIALLY`/`MISSING`.**

### 4. Memory Graph
- **Purpose:** visualize `PROJECT_MEMORY` knowledge graph + `brain.knowledge` evidence graph. **Read-only.** 
- **UI:** milestone DAG; evidence↔claim graph; `TASK_GRAPH` nodes; `HISTORY`. 
- **Route:** `/memory`. **API:** `GET /api/v1/memory`,`GET /api/v1/memory/tasks`,`GET /api/v1/memory/evidence`,`GET /api/v1/memory/history`. **Reuse:** `TASK_GRAPH`,`EVIDENCE_INDEX`,`DECISIONS`,`HISTORY`,`InMemoryEvidenceIndex`,`GroundedRetriever`. **Data:** `Milestone`,`EvidenceDescriptor`,`ClaimEvidence`,`AlignmentReport`. **Authz:** read-only; `PROJECT_MEMORY` not modified. **Tests.**
- **Implemented `[VERIFIED]`:** `PROJECT_MEMORY` graph + `brain.knowledge`. **Proposed.** 

### 5. Task Orchestration
- **Purpose:** `TASK_GRAPH` milestones, depends_on, status, evidence, owner; sequential; **no starting M2.4.18; no parallel.** 
- **UI:** DAG; status; next. 
- **Route:** `/tasks`. **API:** `GET /api/v1/tasks`,`GET /api/v1/tasks/{id}`,`GET /api/v1/tasks/next`. **Reuse:** `TASK_GRAPH`,`PROJECT_STATE`,`HANDOVER`. **Data:** `Milestone`. **Authz:** read-only. **Tests.**
- **Implemented `[VERIFIED]`:** `TASK_GRAPH`. **Proposed.** `brain` no task scheduler; `M2.4.18 NOT_STARTED`. 

### 6. Scientific Data Pipeline
- **Purpose:** `shared.data_ingestion`, FIRMS/JPL, `ValidationEngine`, `data_registry`, projects/01,07; `data_origin`; `UNKNOWN`; no live NASA in planning. 
- **UI:** connector status; validation; provenance; synthetic-vs-real; dataset registry. 
- **Route:** `/data`,`/nasa`. **API:** `GET /api/v1/datasets`,`GET /api/v1/datasets/{id}`,`GET /api/v1/firms/offline`,`GET /api/v1/neo/sbdb`,`GET /api/v1/neo/cad`. **Reuse:** `FIRESMODISVIIRSConnector`,`HTTPConnector`,`ValidationEngine`,`SBDBClient`,`CADClient`, registry. **Data:** `EvidenceDescriptor`,`ValidationResult`,`SBDB*`,`CAD*`. **Authz:** `FIRMS_MAP_KEY` server-side; offline. **Tests.**
- **Implemented `[VERIFIED]`:** offline FIRMS; JPL SBDB/CAD offline; registry. **Live NASA UNVERIFIED `[BLOCKED FIRMS_MAP_KEY/network]`.** **Proposed.**

### 7. Analytics and Performance
- **Purpose:** `brain.science.benchmark`, `science` outputs; deterministic `BenchmarkReport`, confusion matrix, accuracy, FS/FC, abstention, limitations; perf `[RECORDED]`. **No independent truth.** 
- **UI:** Benchmark Lab; matrix; per-category; `known_limitations`. 
- **Route:** `/benchmark`. **API:** `GET /api/v1/benchmark/categories`,`POST /api/v1/benchmark/run`,`GET /api/v1/benchmark/limitations`. **Reuse:** `run_scientific_benchmark`,`benchmark.main`. **Data:** `BenchmarkReport`,`ConfusionMatrixData`,`CategoryMetrics`. **Authz.** **Tests.**
- **Implemented `[VERIFIED]`:** `science.benchmark` 32/32; **author-derived**. **Proposed.** `brain.evaluation` STUB. 

### 8. Logs and Monitoring
- **Purpose:** health, safe error logs, `_emit`, audit. **No leakage.** 
- **UI:** `/monitoring`, `/logs`. **API:** `GET /api/v1/health`,`GET /api/v1/logs`,`GET /api/v1/metrics`. **Reuse:** safe `errors`, `_emit`, `BrainError.safe_dict`, `RESOURCE_LEDGER`. **Data:** `HealthResponse`,`AuditEvent`. 
- **Implemented `[VERIFIED]`:** `GET /api/v1/health`, `errors.py` safe-500, `_emit` swallows, `RESOURCE_LEDGER`. **Proposed.** `brain.memory`/`brain.tools` STUB; `audit_event_ids=()`. **`PARTIALLY`.**

### 9. Notifications and Alerts
- **Purpose:** honest `UNKNOWN`, `abstained`, `is_forecast`, blockers, `M2.4.18`, security/audit. 
- **UI:** `/notifications`. **API:** `GET /api/v1/notifications`. **Reuse.** **Proposed.** nothing implemented. `[MISSING]`. no `brain.memory`. 

### 10. Settings and Integrations
- **Purpose:** `BrainSettings`,`DASHBOARD_API_*`,`VITE_API_BASE_URL`,`offline`, CORS, `.env.example`, integrations; **no secrets in browser; `env_file=None`; no real `.env`.** 
- **UI:** `/settings`. **API:** `GET /api/v1/settings` (safe, `SecretStr` not serialized, presence-only),`GET /api/v1/integrations`. **Reuse:** `BrainSettings`,`has_key`, safe `Settings`. 
- **Implemented `[VERIFIED]`:** `BrainSettings`, `DashboardAPISettings`, `.env.example`, no `.env`. **Proposed.** no secrets.

### 11. Global Navigation and Search
- **Purpose:** persistent `SideNav`, `TopBar`, skip-link, keyboard, `navItems`, search. **no fabricated.** 
- **Route:** shell `*`. **Reuse:** `Shell`,`SideNav`,`TopBar`,`nav.ts`. 
- **Implemented `[VERIFIED]`:** `Shell`,`SideNav`,`TopBar`,`navItems`,`NotFound`,`ComingSoon`. **Proposed search.** 

## 4. Design system `[PROPOSED]`
See `CORTEXX_DASHBOARD_IMPLEMENTATION_PLAN.md`. Dark scientific tokens; reuse `theme.css`. No new dependencies. `[VERIFIED]` current `--bg #0b0f17`,`--border #60728f`,etc.

## 5. Blocked/unresolved `[BLOCKED]`
No DB; no auth; no agent runtime; `brain.api` stub; no live NASA; no persistent retrieval; `M2.4.18`; **no parallel**; `npm audit` 4 `[reported not fixed]`; I001 proposed not applied; browser render not verified. No implementation authorized.

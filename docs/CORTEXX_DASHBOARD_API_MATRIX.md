# CORTEXX Dashboard API Matrix

**Planning ONLY. No APIs added. No invented endpoints.** `[VERIFIED implemented]` vs `[PROPOSED missing]`. 

## Currently implemented `[VERIFIED]`
| Route | Method | Status | Notes |
|---|---|---|---|
| `/api/v1/health` | GET | `[VERIFIED]` `apps/dashboard-api/app/api/v1/health.py` | `HealthResponse{status:"ok",offline:true}`; `Annotated`; no scientific; no `.env`; **live uvicorn + HTTP `[VERIFIED]`.** |
| `/openapi.json`,`/docs` | GET | `[VERIFIED]` | FastAPI. |
| `/` | GET | `[VERIFIED]` | app meta. |
| **Scientific `brain`** | in-process | `[VERIFIED]` | `ScientificBrain.query`; **not an HTTP API**; `brain.api` STUB; **not wired to dashboard-api.** |
| **`projects/07-neo`** | httpx | `[VERIFIED]` | `SBDBClient`/`CADClient`; **not dashboard-api; no key; live UNVERIFIED.** |
| **`shared.data_ingestion`** | Python | `[VERIFIED]` | `FIRESMODISVIIRSConnector` offline; live `[BLOCKED FIRMS_MAP_KEY/network]`. |

**CORS `[VERIFIED]`** `allow_origins=local`,`allow_credentials=false`,`allow_methods=["GET"]`,`allow_headers=["Content-Type"]`. **No wildcard.** **Safe errors `[VERIFIED]`.** **No auth.** **No DB.** 

## Missing API requirements `[PROPOSED]` (not invented; later M2; not started)
| Proposed | Module | Reuse | Data | Notes |
|---|---|---|---|---|
| `GET /api/v1/overview` | Overview | `PROJECT_MEMORY`,`TASK_GRAPH` | `MilestoneSummary` | no fabricated |
| `GET /api/v1/brain/capabilities`,`POST /api/v1/brain/query`,`GET /api/v1/brain/health` | AI Ops | `ScientificBrain`,`GroundedRetriever`,`ScientificValidator`,`EchoAdapter` | `QueryRequest`,`QueryResult`,`ValidationResult`,`EvidenceDescriptor` | `POST` later; M1 CORS `GET` currently |
| `GET /api/v1/agents`,`/agents/lease`,`/agents/state` | Agent Mgmt | `AGENT_STATE`,`HANDOVER`,`TASK_GRAPH` | `AgentState` | read-only; no exec |
| `GET /api/v1/memory`,`/memory/tasks`,`/memory/evidence`,`/memory/history` | Memory Graph | `PROJECT_MEMORY`,`brain.knowledge` | `Milestone`,`EvidenceDescriptor`,`ClaimEvidence`,`AlignmentReport` | read-only |
| `GET /api/v1/tasks`,`/tasks/{id}`,`/tasks/next` | Orchestration | `TASK_GRAPH`,`PROJECT_STATE`,`HANDOVER` | `Milestone` | read-only; no start |
| `GET /api/v1/datasets`,`/datasets/{id}` | Sci Data | `data_registry`,`docs/PROJECT_REGISTER` | dataset row | `VERIFY/UNKNOWN` |
| `GET /api/v1/firms/offline`,`POST /api/v1/firms/query` | NASA FIRMS | `FIRESMODISVIIRSConnector` | `parse_csv`,`fetch_from_file`,`ValidationResult` | offline; live `[BLOCKED FIRMS_MAP_KEY]`; synthetic labeled |
| `GET /api/v1/neo/sbdb`,`/neo/cad`,`/neo/cad-earth`,`/neo/cad-object` | NEO | `SBDBClient`,`CADClient` | `SBDB*`,`CAD*` | live UNVERIFIED; **no impact-prediction** |
| `GET /api/v1/benchmark/categories`,`POST /api/v1/benchmark/run`,`GET /api/v1/benchmark/limitations` | Analytics | `science.benchmark` | `BenchmarkReport`,`ConfusionMatrixData`,`CategoryMetrics` | deterministic; author-derived |
| `GET /api/v1/metrics`,`/logs`,`/monitoring` | Monitoring | `RESOURCE_LEDGER`,`_emit`,`BrainError.safe_dict` | `AuditEvent`,`HealthResponse` | safe; no leak |
| `GET /api/v1/notifications` | Notifications | — | `Notification` | `[MISSING]` |
| `GET /api/v1/settings`,`/integrations` | Settings | `BrainSettings`,`Settings`,`has_key` | safe view | `SecretStr` not serialized; `env_file=None`; no secrets |

## Existing service reuse opportunities `[VERIFIED]`
`ScientificBrain`,`CapabilityRouter`,`Capability`,`PrivacyLevel`,`EvidenceDescriptor`,`DraftClaim`,`ModelRequest/Response`,`EchoAdapter`,`ModelRegistry`,`ValidationResult`,`ScientificClaim`,`ClaimKind/Status`,`ScientificValidator`,`EvidenceSupportVerifier`,`GroundedRetriever`,`InMemoryEvidenceIndex`,`science.benchmark`,`BrainSettings`,`has_key`,`BrainError`,`FIRESMODISVIIRSConnector`,`HTTPConnector`,`ValidationEngine`,`ValidationResult`,`SBDBClient`,`CADClient`,`NEOAPI*`,`PROJECT_MEMORY`,`data_registry`. 

## Data contracts `[VERIFIED+PROPOSED]`
Reuse `brain.models`; `HealthResponse`; `Settings`; error envelope; `ValidationResult`. **No scientific re-implementation; `offline=true`; `is_heuristic_assessment`; `UNKNOWN`.** 

## Auth `[VERIFIED]`
**No auth implemented.** CORS local; `allow_credentials=false`. Proposed authorization `[P2/blocked]`; **no M1 change.** `PrivacyLevel` scientific ≠ web auth. 

## Backend file scope `[PROPOSED]`
`apps/dashboard-api/app/api/v1/*`,`app/services/*`,`app/schemas/*`. **No `brain` edits; no DB; no scientific-core.** 

## Blocked `[BLOCKED]`
no DB; no auth; no agent exec; no live NASA; `brain.api` stub; `M2.4.18`; `FIRMS_MAP_KEY`; `npm audit`. **Not starting M2.**

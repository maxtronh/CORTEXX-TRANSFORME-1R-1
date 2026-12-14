# CORTEXX Dashboard File Scope

**Planning ONLY. No production files modified in this phase.** Exact paths. **Ownership exclusive.** `[VERIFIED existing]` vs `[PROPOSED new]`. 

## Existing protected scientific core — NOT in dashboard scope (read-only reuse; no modification)
`brain/`, `shared/`, `projects/`, `data_registry/`, `tests/`, `PROJECT_MEMORY/`, `TASKS.md`, `.env`, scientific contracts/benchmark. **Dashboard-api reads but never edits.** 

## Existing dashboard (M1 `[VERIFIED]`, created; preserve; not modified in planning)
**`apps/dashboard-web/`** `package.json`,`package-lock.json`,`index.html`,`vite.config.ts`,`tsconfig.json`,`tsconfig.node.json`,`.env.example`,`README.md`,`src/main.tsx`,`src/App.tsx`,`src/router.tsx`,`src/nav.ts`,`src/vite-env.d.ts`,`src/layout/{Shell,SideNav,TopBar}.tsx`,`src/pages/{Overview,ComingSoon,NotFound}.tsx`,`src/components/{LoadingState,EmptyState,ErrorState}.tsx`,`src/styles/theme.css`.
**`apps/dashboard-api/`** `pyproject.toml`,`README.md`,`.env.example`,`app/__init__.py`,`app/main.py`,`app/settings.py`,`app/errors.py`,`app/schemas/__init__.py`,`app/schemas/health.py`,`app/api/__init__.py`,`app/api/v1/__init__.py`,`app/api/v1/health.py`,`tests/test_health.py`.
**root** `.gitignore` (additive `[VERIFIED pre-existing user change; preserve]`). 

## Proposed new scope `[PROPOSED]` (later sprints; not created)
**web** `apps/dashboard-web/src/pages/*`,`apps/dashboard-web/src/features/*`,`apps/dashboard-web/src/components/*` `[additive]`,`apps/dashboard-web/e2e/*`.
**api** `apps/dashboard-api/app/api/v1/{overview,brain,agents,memory,tasks,datasets,firms,neo,benchmark,monitoring,notifications,settings}.py`,`apps/dashboard-api/app/services/*`,`apps/dashboard-api/app/schemas/*`. 
**docs** these `CORTEXX_DASHBOARD_*.md`. 

## File ownership matrix `[PROPOSED]` (exclusive; no overlap; reconcile in Phase 5)
| Area | Owner (exclusive) | Shared contracts |
|---|---|---|
| Frontend shell/routing/theme | dashboard-web | `nav.ts`,`NavItem`,`theme.css` |
| Page components | dashboard-web `src/pages`,`src/features` | `Shell`,`SideNav`,`TopBar`, states |
| Components | dashboard-web `src/components` | design tokens |
| Backend app/CORS/settings/errors | dashboard-api `app/main`,`settings`,`errors` | `Settings`,error envelope |
| API routers | dashboard-api `app/api/v1/*` | Pydantic schemas,`/api/v1` |
| Service adapters | dashboard-api `app/services/*` | call `brain`/`shared` read-only; no science re-impl |
| Schemas/DTOs | dashboard-api `app/schemas/*` | transport only; reuse `brain.models` |
| Tests web | `apps/dashboard-web/**/*.test`,`e2e` | no prod science |
| Tests api | `apps/dashboard-api/tests` | offline, no `.env`, no scientific |
| Scientific core | **not owned; untouched** | reuse `brain.*` contracts |
| PROJECT_MEMORY | **not owned; untouched** | read-only |
| docs | `docs/CORTEXX_DASHBOARD_*` | planning |

## Conflict resolution `[VERIFIED+PROPOSED]`
- **Circular router↔SideNav** resolved `src/nav.ts`. 
- **`app.deps` removed** (was unused). 
- **No duplicate docs dir; `PROJECT_MEMORY` not used.** 
- **No parallel ownership; sequential.** 
- **No shared mutable state; `@lru_cache get_settings`; FastAPI `Depends`.** 

## Shared component contracts `[PROPOSED]`
`Shell`,`SideNav`,`TopBar`,`navItems/NavItem`,`Skeleton`,`Table`,`Dialog`,`Notification`,`StatusChip`,`LoadingState`,`EmptyState`,`ErrorState`, `UNKNOWN`. 

## Shared API contracts `[VERIFIED+PROPOSED]`
`/api/v1`; `HealthResponse`; error `{"error":{code,message,retryable}}`; `QueryRequest/Result`,`ValidationResult`,`EvidenceDescriptor`,`ScientificClaim`,`BenchmarkReport`,`PrivacyLevel`; safe `Settings`; **no secrets**. 

## Sequencing/dependencies + blockers
`[VERIFIED M1]`→Sprints1-8. **No implementation authorized; `M2.4.18` separate.** 

## `CORTEXX_DASHBOARD_*` deliverables `[created planning only]`
`CORTEXX_DASHBOARD_ARCHITECTURE.md`,`CORTEXX_DASHBOARD_IMPLEMENTATION_PLAN.md`,`CORTEXX_DASHBOARD_FILE_SCOPE.md`,`CORTEXX_DASHBOARD_API_MATRIX.md`,`CORTEXX_DASHBOARD_AGENT_ASSIGNMENTS.md`,`CORTEXX_DASHBOARD_TEST_STRATEGY.md`,`CORTEXX_DASHBOARD_RISK_REGISTER.md`.

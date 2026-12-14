# CORTEXX Dashboard Agent Assignments (Manthan)

**Planning-only discovery.** 

## Conflict resolution `[VERIFIED]`
- **Repository `PROJECT_MEMORY`:** `parallel_execution_allowed=false`, strict sequential `antigravity → opencode → cline`, `active_lease=null`; **no parallel code-writing.** 
- **This task asks "Manthan parallel assignments"** (read-only discovery; "no agent may modify production files"). 
- **Resolution:** I did **not** spawn agents or run parallel code-writing. Discovery was performed read-only sequentially; the four Manthan sections below are **analytical**, clearly labeled. **Rule 8 "Do not fabricate agent execution": nothing claims a spawned agent ran.** 
- **Agent availability:** OpenCode harness supports subagents in general, **but repo governance forbids parallel + spawning in this phase; `Manthan` team name `[RECORDED]`.** **`agent-orchestration` skill exists but not invoked.** **OpenCode retains final architectural authority.** 

## Phase 4 — Four independent assignments `[analytical; not spawned; no production modification]`

### Agent 1 — Frontend Architecture and UX `[delivered analytically]`
- **Dashboard wireframe `[PROPOSED]`:** dark `Shell` `SideNav`+`TopBar`; `/` Overview + 9 reserved; KPI cards; status; keyboard; `UNKNOWN`. 
- **Navigation `[VERIFIED+PROPOSED]`:** `BrowserRouter`,`Routes`,`Route`,`NavLink`,`navItems`,`Shell`,`SideNav`,`TopBar`,`NotFound`,`ComingSoon`; `*`. no basename (local); proposed SPA-fallback. 
- **Component inventory `[VERIFIED]`:** `main/App/router`, `Shell`,`SideNav`,`TopBar`, `Overview`,`ComingSoon`,`NotFound`, `LoadingState`,`EmptyState`,`ErrorState`,`theme.css`,`nav.ts`,`vite-env.d.ts`. proposed `Skeleton/Table/Dialog/Notification/StatusChip`. 
- **Design system proposal `[PROPOSED]`:** see IMPLEMENTATION_PLAN; reuse `theme.css`. no new deps. 
- **Frontend file scope `[PROPOSED]`:** `apps/dashboard-web/src/...`. See FILE_SCOPE. 
- **Ownership:** dashboard-web. **No production modification.**

### Agent 2 — Backend and API Integration `[delivered analytically]`
- **API integration matrix `[VERIFIED+PROPOSED]`:** see `CORTEXX_DASHBOARD_API_MATRIX.md`. 
- **Existing service reuse `[VERIFIED]`.** **Missing APIs `[PROPOSED]`.** 
- **Data contracts `[VERIFIED+PROPOSED]`.** 
- **Backend file scope `[PROPOSED]`.** 
- **No DB; no auth; no scientific-core.** **Ownership:** dashboard-api. 

### Agent 3 — Dashboard Modules and Data Mapping `[delivered analytically]`
- **Module-to-service mapping `[VERIFIED+PROPOSED]`:** see ARCHITECTURE §3 (11 modules). 
- **Existing vs missing `[VERIFIED+PROPOSED]`.** 
- **Data availability `[VERIFIED]`:** offline scientific + PROJECT_MEMORY + registry; **no DB; live NASA UNVERIFIED; `UNKNOWN`.** 
- **Integration dependencies `[PROPOSED]`.** **Module scope.** 

### Agent 4 — Quality and Verification `[delivered analytically; no tests fabricated]`
- **Test strategy `[PROPOSED]`:** see `CORTEXX_DASHBOARD_TEST_STRATEGY.md`. 
- **Regression risks `[VERIFIED+PROPOSED]`.** **Integration tests.** **Acceptance.** 
- **Verification commands `[VERIFIED real]`:** `npm run typecheck`,`npm run build`, backend `pytest`,`ruff`,`git diff --check`,`npm audit`. **No test results claimed for proposed.** 
- **No production modification.** 

## Phase 5 — Integration & conflict resolution `[OpenCode authority]`
1. **Reconcile** recommendations (dark M1 reuse; no new deps; no DB/auth; no scientific change; read-only adapters; `apps/dashboard-api` boundary; `brain.api` not modified). 
2. **Overlapping files:** shared `Shell`,`nav`,`theme`,`schemas`,`settings`,`errors`. 
3. **Exclusive file ownership:** see `CORTEXX_DASHBOARD_FILE_SCOPE.md`. 
4. **Shared component contracts + API contracts.** 
5. **Sequencing & dependencies.** **6. Blockers + unresolved decisions** `[BLOCKED]`. 

## Unresolved decisions `[BLOCKED]`
`apps/dashboard-api` vs `brain.api` `[chosen apps/dashboard-api; `brain.api` not modified]`; **no DB; no auth; no agent exec; `M2.4.18`; `npm audit`; `vite@8`/`react-router@7`; no parallel; I001 `[proposed not applied]`.** 

**STOP. No implementation. No agent spawning. No production modification.**

# CORTEXX Dashboard Implementation Plan

**Planning ONLY. Not started. No implementation. No production modification. No commit.** `[VERIFIED]` repo baseline + `[PROPOSED]`. 

## Phase 2 module plan + Phase 3 design system + Phase 6 roadmap.

## Phase 3 — Design system `[PROPOSED; reuse existing dark tokens; no new deps]`
**Prefer existing `apps/dashboard-web/src/styles/theme.css` + components. Introduce new dependencies only with documented justification (none now).** 

**Color tokens `[VERIFIED current; proposed additions]`:** `--bg #0b0f17`,`--bg-elev #121826`,`--bg-elev-2 #1a2233`,`--border #60728f`,`--text #e6edf7`,`--text-dim #a7b4c9`,`--muted #7a8aa3`,`--accent #5db8ff`,`--accent-2 #7ee8c3`,`--ok #7ee8a0`,`--warn #ffd47e`,`--danger #ff8a8a`,`--focus #ffd47e`,`color-scheme:dark`. **WCAG `[computed]`** text AA+,`--text-dim` AA+,`--muted` AA,`--border`≥3. proposed `--info`,`--unknown`. **No light theme in M1.** 
**Typography:** system `ui-sans-serif/system-ui`, mono `ui-monospace`, scale, weights. 
**Spacing/layout:** `--radius 10px`, `--sidenav-w 248px`,`--topbar-h 56px`, flex shell; `content max-width`, grid `auto-fit`. **Breakpoints** `@media (max-width:768px)`; `prefers-reduced-motion`. 
**Sidebar/header `[VERIFIED]`:** `Shell`,`SideNav`,`TopBar`, skip-link, `NavLink`, `navItems`. **Cards/tables:** `.card`,`.grid`,`.notice`,`.badge`,`role=status/alert`; proposed `Table`. 
**Charts/data viz:** proposed minimal CSS/table + optional SVG; **no new chart lib without justification.** 
**Status indicators:** `PASS/FAIL/BLOCKED/NOT_RUN`,`UNKNOWN/UNVERIFIED`,`abstained`,`is_forecast`,`is_heuristic_assessment`,`offline`,`M1`,`ready`; `.badge`,`role=status`. 
**Dialogs/notifications:** `role=dialog`+`aria-modal`+focus trap; `Notification`, `role=status/alert`. `[MISSING]`. 
**Accessibility `[VERIFIED]`:** `:focus-visible`,skip-link,`aria-*`,`role`,native `<a>`,`lang=en`,`noscript`,`color-scheme`,reduced-motion,contrast. 
**Loading skeletons `[VERIFIED components; MISSING skeleton]`:** `LoadingState`+`.spinner`,`EmptyState`,`ErrorState`; proposed `Skeleton`. 

## Phase 6 — Ordered implementation roadmap (Sprints 1-8) `[PROPOSED]`
> Sequential within repo; no parallel code-writing; no M2.4.18; **M1 already partially done `[VERIFIED]`.** Sprint boundaries adjustable. 

### Sprint 1 — Dashboard foundation and design system
- Objective: stable shell + tokens. 
- **Reuse `[VERIFIED]`:** `apps/dashboard-web` `main/App/router/Shell/SideNav/TopBar/theme`, `apps/dashboard-api`. 
- New `[PROPOSED]`: token additions `--info/--unknown`,`Skeleton`,`Table`,`Dialog`,`Notification`,`StatusChip`. 
- Deps: none. **Verify:** `npm run typecheck`,`npm run build`, backend pytest. 

### Sprint 2 — Navigation and overview
- Persistent nav + `navItems`, keyboard, `NotFound`, `ComingSoon`, Overview `[VERIFIED]`. 
- New `GET /api/v1/overview`. **Dep:** Sprint1. 

### Sprint 3 — AI operations and agent management
- `/brain`,`/agents`; `GET /api/v1/brain/*`,`GET /api/v1/agents*`. 
- Reuse `ScientificBrain`. **No agent execution.** **Dep:** Sprint2 + backend adapter (M2). 

### Sprint 4 — Memory graph and orchestration
- `/memory`,`/tasks`. `PROJECT_MEMORY`,`TASK_GRAPH`,`brain.knowledge`. read-only. 
- `GET /api/v1/memory*`,`GET /api/v1/tasks*`. **Dep:** Sprint3. 

### Sprint 5 — Scientific pipeline and analytics
- `/data`,`/nasa`,`/neo`,`/benchmark`. `shared`,`SBDB/CAD`,`science.benchmark`. offline. **No live NASA `[BLOCKED]`.** 
- `GET /api/v1/datasets`,`/firms/offline`,`/neo/*`,`/benchmark*`. **Dep:** Sprint4. 

### Sprint 6 — Monitoring, notifications and settings
- `/monitoring`,`/notifications`,`/settings`. `GET /api/v1/health`,`/metrics`,`/notifications`,`/settings`. safe-`SecretStr`. 
- **Dep:** Sprint5. 

### Sprint 7 — Integration, responsiveness and accessibility
- E2E, responsive, a11y, SPA fallback, `vite base`, no console errors. **Dep:** Sprint6. 

### Sprint 8 — Full regression testing and release readiness
- 412 scientific `[recorded]` + dashboard + backend + Ruff + `tsc` + `vite` + security + browser. No scientific change. **Dep:** Sprint7. 

## Dependency map
M1 `[VERIFIED]`→Sprint2→3→4→5→6→7→8. Scientific core independent `[not modified]`. M2.4.18 separate. 

## Blockers `[BLOCKED]`
approval; no DB; no auth; no agent runtime; no live NASA; `brain.api` stub; `M2.4.18`; `npm audit`; I001; no browser-verified. 

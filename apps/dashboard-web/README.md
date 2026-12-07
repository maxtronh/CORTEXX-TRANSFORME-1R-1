# CORTEXX Dashboard Web (M1 + Sprint 2A — Honest Overview)

Isolated, greenfield React + TypeScript + Vite frontend for CORTEXX.

**Scope:** application shell, dark scientific theme, routing, persistent
sidebar, header, responsive layout, keyboard/focus accessibility, reusable
states, and a **Sprint 2A Overview that reads the local read-only Dashboard
API**. Overview is the only functional data page. The other destinations remain
labelled placeholders. **No scientific-engine integration, no agent execution,
no live NASA/JPL, no charts, no fabricated telemetry or scientific results.**

## Structure
- `src/main.tsx` — entry; mounts `<App/>`, imports `styles/theme.css`
- `src/App.tsx` — renders `<AppRouter/>`
- `src/router.tsx` — `<BrowserRouter>` + routes + `navItems`
- `src/layout/{Shell,SideNav,TopBar}.tsx`
- `src/pages/Overview.tsx` — container: resolves the API base URL and owns the hook
- `src/pages/OverviewView.tsx` — pure view: loading / error / success states
- `src/lib/api.ts` — typed GET, 5-second timeout, abort, safe error classification
- `src/lib/contracts.ts` — response types + runtime shape validation
- `src/hooks/useOverview.ts` — one request per load, abort on unmount, retry
- `src/pages/{ComingSoon,NotFound}.tsx`
- `src/components/` — Card, Table, Dialog, Notification, StatusChip, Skeleton, states
- `src/styles/theme.css` — dark design tokens + responsive + focus
- `test/` — `node:test` suites; `tsconfig.test.json` emits to `node_modules/.cache/s2a-test`

## Reserved navigation (only Overview + NotFound functional)
Overview `/`, Scientific Brain `/brain`, Evidence Explorer `/evidence`,
Claims `/claims`, NASA Data Center `/nasa`, NEO Analytics `/neo`,
Benchmark Lab `/benchmark`, Agent Control `/agents`, Settings `/settings`.
Sprint 2B will revisit this IA; Sprint 2A does not expand navigation.

## API integration
`VITE_API_BASE_URL` configures the Dashboard API origin; the default is
`http://127.0.0.1:8000` (prefer the literal IPv4 address on Windows to avoid
`localhost` → IPv6 ambiguity). The client calls exactly one endpoint,
`GET /api/v1/overview`, with `Accept: application/json`, no credentials, a
5-second timeout, and an `AbortController` owned by the hook. There is no
polling and no global state library.

`pushed` is `boolean | null`: explicit source `true`/`false` renders
“Yes”/“No”; absent or `null` renders “Unknown” and is never coerced to “No”.
The runtime contract rejects a null optional source unless a corresponding
warning is present. HTTP and contract failures use distinct error titles.

**States are distinct:** loading, connected, offline mode, unreachable,
degraded (source warning), stale snapshot, unknown, empty, and error. Offline
mode is an informational configuration state, never a green "live" success.
Unavailable sources render as unavailable/unknown; the view never substitutes
zero for a missing count.

`StatusChip` and `Notification` are static by default (`role` omitted /
`role="note"`); use `live` only for a value that changes after mount.

## Local setup
Dependencies are already installed in this workspace; this task did not install
any.
```sh
# from apps/dashboard-web
npm run dev            # vite — http://localhost:5173
npm run typecheck      # tsc -p tsconfig.json && tsc -p tsconfig.node.json
npm run build          # tsc … && vite build -> dist/
npm run preview        # vite preview — http://localhost:4173
```
Optional: copy `.env.example` to `.env` and set `VITE_API_BASE_URL`; `.env` is
gitignored. No secrets belong in the frontend. Start the backend separately
(`apps/dashboard-api`) before expecting Overview data.

## Tests
Uses the existing `node:test` + `react-dom/server` approach. No test framework
was added (G2 not granted).
```sh
# from apps/dashboard-web
Remove-Item -Recurse -Force node_modules/.cache/s2a-test -ErrorAction SilentlyContinue
node_modules\.bin\tsc.cmd -p tsconfig.test.json
Push-Location node_modules/.cache/s2a-test
node --test test/api.test.js test/components.test.js test/overview-view.test.js
Pop-Location
```
`test/node-shims.d.ts` supplies minimal types for the two Node built-ins used
by the suite because `@types/node` is not installed. Remove the shim if
`@types/node` is approved later.

## Verified limitations
- Dialog runtime keyboard/focus remains **NOT VERIFIED** (no DOM test
  environment; no production Dialog trigger).
- Mobile device rendering remains **NOT VERIFIED** here (no viewport tool in
  this session).
- Screenshot visual inspection is **NOT VERIFIED** by this model; screenshots
  require user review.
- `npm audit` findings and major upgrades are out of Sprint 2A scope.

## Scientific integrity
This app never computes scientific truth, invents citations, hides
`abstained`/`is_forecast`/limitations, or fabricates telemetry. Placeholder
pages are explicitly labelled. See `apps/dashboard-api` for the HTTP boundary.

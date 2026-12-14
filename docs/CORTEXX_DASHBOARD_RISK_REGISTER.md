# CORTEXX Dashboard Risk Register

**Planning ONLY. No implementation.** Priority `P0/P1/P2/P3`. 

| ID | Prio | Risk | Cause | Mitigation `[PROPOSED]` | Evidence |
|---|---|---|---|---|---|
| R-01 | P0 | Scientific-core modification | scope creep | **not modify `brain`/`shared`/`projects`/...; read-only adapters; `git diff` empty** | `[VERIFIED]` |
| R-02 | P0 | Fabricated science/agents | invention | **no invented APIs; `UNKNOWN`; not claim agents ran; no truth in FE; `is_heuristic_assessment`** | `[VERIFIED]` |
| R-03 | P0 | Secret exposure | `.env`,CORS,logs | `env_file=None`,no `.env`,`SecretStr`,no secrets FE,safe-500,local CORS,no `audit fix --force` | `[VERIFIED]` |
| R-04 | P1 | `npm audit` 4 (esbuild 2 mod,react-router 2 high) | deps | **not `audit fix --force`; no `vite@8`/`react-router@7` w/o separate approval; triage** | `[VERIFIED]` |
| R-05 | P1 | Ruff `I001` `tests/test_health.py` | import order | **proposed reorder; NOT applied; needs approval** | `[VERIFIED]` |
| R-06 | P1 | No DB | persistence need | **decision; not in M1; no DB added** | `[BLOCKED]` |
| R-07 | P1 | No authentication/authorization | — | **decision; M1 read-only local CORS; no auth added** | `[BLOCKED]` |
| R-08 | P1 | No agent execution | `brain.tools` stub | **read-only Agent Mgmt; no parallel; no spawn** | `[VERIFIED]` |
| R-09 | P1 | Live NASA unverified | `FIRMS_MAP_KEY`,network | offline; `UNKNOWN`; later authorized | `[BLOCKED]` |
| R-10 | P2 | `brain.api` stub | no HTTP | **`apps/dashboard-api` boundary; `brain.api` not modified** | `[VERIFIED]` |
| R-11 | P2 | No persistent retrieval | in-memory | `brain.knowledge` in-memory; persistent `[P2]` | `[VERIFIED]` |
| R-12 | P2 | `brain.memory/tools/evaluation` stubs | — | not use; no modify | `[VERIFIED]` |
| R-13 | P2 | `audit_event_ids=()`,`_emit` swallows | — | safe; no leak; read-only | `[VERIFIED]` |
| R-14 | P2 | `support_threshold` no-op; `is_forecast` not passed; `InsufficientEvidence` never raised | engine | not change scientific; `[noted]` | `[VERIFIED]` |
| R-15 | P2 | `PROJECT_MEMORY` recorded HEAD/"10" staleness | docs | not modify `PROJECT_MEMORY`; read-only `UNKNOWN` | `[VERIFIED]` |
| R-16 | P2 | `npm audit` esbuild postinstall allowScripts | esbuild | not `--ignore-scripts`; review | `[VERIFIED]` |
| R-17 | P2 | `__pycache__`/`dist`/`node_modules`/`package-lock` artifacts | — | gitignored; not cleaned; no commit | `[VERIFIED]` |
| R-18 | P2 | `result.py.tmp` untracked in `brain/models` | scratch | preserved; not imported; `[VERIFIED]` | `[VERIFIED]` |
| R-19 | P3 | No browser-render verified | — | `[NOT_RUN]`; proposed `Playwright` | `[NOT_RUN]` |
| R-20 | P3 | `pip-audit` not run | — | proposed authorized | `[NOT_RUN]` |
| R-21 | P3 | No CI | — | proposed later; no CI added | `[VERIFIED]` |
| R-22 | P3 | `JSX.Element`,`basename`,SPA-fallback,`base`,`LoadingState`/`ErrorState` unused | — | optional `[noted]`; no change | `[VERIFIED]` |

## Blocked `[BLOCKED]`
implementation approval; **`M2.4.18`; `npm audit` majors; I001; no DB/auth; no agent exec; no live NASA; no parallel; `brain.api` stub; browser NOT_RUN.** 

**STOP. No implementation. No commit/push.**

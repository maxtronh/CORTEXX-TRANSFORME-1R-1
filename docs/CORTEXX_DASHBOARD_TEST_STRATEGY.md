# CORTEXX Dashboard Test Strategy

**Planning ONLY. No tests added in this phase; no test results fabricated.** `[VERIFIED current]` + `[PROPOSED]`. 

## Current testing architecture `[VERIFIED]`
- **Repo scientific `[RECORDED/VERIFIED]`:** `tests/brain`,`tests/offline`,`projects/07-neo/tests`; **412 recorded (251+25+136)**; `pytest 9.2.0`; `PYTHONDONTWRITEBYTECODE=1`,`-p no:cacheprovider`,`--no-cache`; `mypy`,`ruff`,`compileall`; **412 `[recorded]`; not re-run in planning.** 
- **Dashboard-web `[VERIFIED]`:** `tsc` `npm run typecheck`,`npm run build`; **no frontend test runner installed** `[Vitest/Playwright NOT added]`. 
- **Dashboard-api `[VERIFIED]`:** `apps/dashboard-api/tests/test_health.py` **11 passed**; `ruff`; `TestClient`. 
- **No CI `[VERIFIED]`.** 

## Test strategy `[PROPOSED]`
**Unit:** web components (`React Testing Library`+`vitest` `[proposed]`), `nav`,`state`,`schema`; backend routers `TestClient`, services with **fakes**, `HealthResponse`, error envelope; **offline; no network; synthetic.** 
**Contract:** OpenAPI; `QueryRequest/Result`,`ValidationResult`,`EvidenceDescriptor`,`HealthResponse`; `science` invariants `[not re-tested for dashboard]`. 
**Integration:** dashboard-api→`brain`/`shared`/`07-neo` **read-only, no scientific-core change**; offline FIRMS fixtures; JPL mocked; no `.env`. 
**E2E `[proposed]`:** Playwright local offline; `vite preview`+uvicorn; `/`,`/settings`,SPA,CSS,console,CORS,**offline**,error/loading,**keyboard/a11y**,responsive. 
**Regression:** `npm run typecheck`,`npm run build`, backend pytest, `ruff`, `git diff --check`, `npm audit`, **scientific-core `git diff` empty**, **412 `[recorded]`.** 
**Security:** no secrets/`.env`,`env_file=None`,CORS local/no-wildcard/`allow_credentials=false`,safe-500 no-leak,`npm audit`,`pip-audit`. 
**Scientific integrity `[VERIFIED principles]`:** no truth in FE; `MODEL_INTERPRETATION` not promoted; `abstained`;`is_forecast`;limitations;`is_heuristic_assessment`;`UNKNOWN`;**author-derived not independent truth; `M2.4.18` no holdout.** 

## Regression risks `[PROPOSED]`
CORS breaking after restricting `GET`; TS strict; `react-router` vuln `[npm audit not fixed]`; SPA fallback; `vite base`; `noUnused*`; no DB; no scientific change; no fabricated. 

## Acceptance criteria `[PROPOSED + VERIFIED M1]`
- **M1 `[VERIFIED]`:** `tsc`,`vite build`,11 backend,`ruff`(1 proposed I001),health,CORS,safe-500,OpenAPI,live uvicorn+HTTP,**no scientific change**,**no `.env`**,**11 untracked**,**no commit**. 
- **Future `[PROPOSED]`:** per-sprint; no scientific re-implementation; no M2.4.18. 

## Verification commands `[VERIFIED real]`
```
# web (apps/dashboard-web)
npm install                     # authorized separately; node_modules/ + package-lock.json (not in planning)
npm run typecheck               # tsc -p… ; rc=0 [VERIFIED]
npm run build                   # tsc + vite build ; rc=0 [VERIFIED]
npm run preview                 # vite preview
npm audit                       # 4 [VERIFIED; not fixed]
# api (apps/dashboard-api)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python -m pytest -p no:cacheprovider -q   # 11 passed [VERIFIED]
ruff check --no-cache .         # + root `ruff check apps/dashboard-api`; I001 proposed not applied
# repo
git diff --check ; git diff HEAD --name-only -- brain shared projects data_registry tests PROJECT_MEMORY TASKS.md ; git status --short
# scientific regression (recorded; not run in planning)
python -m pytest tests/brain -q ; python -m pytest tests/offline -q ; python -m pytest projects/07-neo/tests -q ; python -m brain.science.benchmark --format json
```
**No test claimed for unproposed; `PASS/FAIL/BLOCKED/NOT_RUN`.** 

## Blocked `[BLOCKED]`
no `vitest`/`Playwright`; no CI; no DB; no auth; no live NASA; `M2.4.18`. 

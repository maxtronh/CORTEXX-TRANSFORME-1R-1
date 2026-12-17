# NEO Analytics Backend API

## Status

The first HTTP backend layer is a thin FastAPI adapter over the existing SBDB and CAD
clients. It is intentionally stateless: no database, cache, ingestion scheduler, or
scientific calculations are implied by this layer yet.

## Install and run

From this directory:

    pip install -e '.[backend,dev]'
    uvicorn neo_api.backend.app:app --reload

The interactive OpenAPI page is available at /docs when the service is running.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/v1/health | Process health; does not probe JPL |
| GET | /api/v1/sources | Source catalogue and documentation links |
| GET | /api/v1/objects/{designation} | SBDB lookup with physical and close-approach data requested |
| GET | /api/v1/approaches | Earth close approaches from CAD |
| GET | /api/v1/metadata | Scientific and provenance conventions |

## Scientific and operational guarantees

- JPL remains the upstream authority for returned observations and orbital data.
- Response models retain source signature/version, request timestamp, and request parameters.
- Missing measurements are not filled with invented values.
- Source uncertainty fields are preserved; this backend does not recompute or collapse them.
- Health reports local process health only; it does not claim JPL is reachable.
- Upstream client failures become HTTP 502 with a stable error code; raw upstream bodies are not returned.
- No impact probability, collision forecast, or independent risk classification is generated.

## Next backend milestones

1. Add persistence migrations and normalized tables for objects, orbital solutions, close
   approaches, source records, ingestion runs, and validation outcomes.
2. Add ingestion with idempotency, provenance, and bounded request scheduling.
3. Add cache and pagination contracts without changing JPL source-field meaning.
4. Add contract tests against recorded, versioned response fixtures before optional live tests.

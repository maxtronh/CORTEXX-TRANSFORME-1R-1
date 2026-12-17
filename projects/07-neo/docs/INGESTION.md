# JPL Data Ingestion

The ingestion service accepts typed `SBDBResponse` and `CADResponse` objects. It does not fetch over the network itself: use the existing clients, then pass the response and an open SQLAlchemy `Session` to the ingestion functions.

## Setup

```bash
pip install -e ".[backend,dev]"
export NEO_DATABASE_URL="sqlite:///./neo-analytics.db"
alembic upgrade head
```

For PostgreSQL, install a compatible DBAPI driver and configure a PostgreSQL SQLAlchemy URL. Never commit credentials or local database files.

## Data rules

- SBDB objects are identified by stable SPK-ID.
- Preserve source version, request parameters, raw payload and fetch timestamp.
- Preserve uncertainty values as published; missing values remain null.
- CAD rows must be associated with an already-known SBDB designation. Unmatched rows must be recorded as validation warnings, never guessed onto another object.
- No impact probability or risk score is calculated.

The first migration establishes the existing SQLAlchemy metadata as the initial schema baseline. Future schema changes should use explicit Alembic revisions.


## API integration

The FastAPI application exposes database-backed read endpoints:

- `GET /api/v1/database/objects` — stored object catalogue with SPK-ID and fetch provenance.
- `GET /api/v1/database/approaches` — stored close approaches; optional `designation` filter.
- `GET /api/v1/database/ingestion-runs` — ingestion history and record counts.
- `POST /api/v1/ingestion/sbdb/{designation}` — explicitly fetch and persist one SBDB object.
- `POST /api/v1/ingestion/approaches` — explicitly fetch and persist a bounded CAD result set.

Read endpoints require `NEO_DATABASE_URL`. Ingestion endpoints are disabled unless
`NEO_INGEST_TOKEN` is configured, and require that token in the
`x-ingest-token` request header. Keep the token private; never place it in frontend
code, query strings, logs, or committed files. These endpoints are an operational
foundation, not a substitute for deployment-grade identity, rate limiting, or audit
controls. Keep them off an untrusted public network until those controls are added.

Example:

```bash
export NEO_DATABASE_URL="sqlite:///./neo-analytics.db"
export NEO_INGEST_TOKEN="<store-this-outside-the-repository>"
curl -X POST -H "x-ingest-token: $NEO_INGEST_TOKEN" \
  http://127.0.0.1:8000/api/v1/ingestion/sbdb/433
curl http://127.0.0.1:8000/api/v1/database/objects
```

The initial Alembic baseline intentionally refuses downgrade because its original
schema creation uses SQLAlchemy metadata-wide creation; dropping all metadata tables
could destroy unrelated or user data. Take backups and write reviewed forward
migrations for schema evolution.


## Phase 2 verification checklist

Run these commands from `projects/07-neo` in a Python 3.11+ environment:

```bash
pip install -e ".[backend,dev]"
pytest tests/test_ingestion.py tests/test_backend_persistence.py tests/test_backend.py -q
ruff check src tests
NEO_DATABASE_URL="sqlite:///./phase2-verification.db" alembic upgrade head
```

Then start the API with the same database URL and verify the read endpoints against
the migrated database. Remove the temporary verification database only after
confirming it contains no user data. Do not run `alembic downgrade` against a
database containing data: the initial baseline deliberately blocks downgrade.

The repository connector can inspect GitHub source, commits, workflow runs and CI
statuses, but it does not execute this project's Python or frontend build locally.
A successful commit or empty GitHub status response is not a passing test result.

# NEO Analytics persistence schema

The initial SQLAlchemy 2.x schema separates object identity, time-versioned orbital
solutions, close-approach observations, source catalogue, ingestion execution, and
validation outcomes. It is designed for PostgreSQL while using portable SQLAlchemy
column types for local development.

## Tables

| Table | Purpose | Key integrity rules |
| --- | --- | --- |
| data_sources | Registry of authoritative providers and documentation | Unique source key |
| neo_objects | Canonical small-body identity and current descriptive fields | Unique JPL SPK-ID |
| orbital_solutions | Versioned orbital elements at a source epoch | Unique object/source-version/epoch; indexed by object and epoch |
| close_approaches | Individual published close-approach observations | Unique object/date/body/orbit identity; indexed by date and body |
| ingestion_runs | Auditable upstream fetch execution | Foreign key to source; counts and status |
| validation_results | Per-record quality checks | Foreign key to ingestion run; severity and pass/fail |

## Data integrity policy

- Preserve JPL identifiers as strings to avoid losing formatting or future identifier variants.
- Store orbital epoch as Julian Date (JD) in a floating-point field, matching the SBDB source
  convention; do not treat it as a Unix timestamp.
- Preserve raw source payloads alongside normalized columns so future model changes do not
  destroy source information.
- Keep source version and fetch timestamp on scientific records for traceability.
- Store close-approach source date text as returned; timezone interpretation belongs in a
  separately validated ingestion layer, not an implicit database conversion.
- Uncertainty values remain source fields and are not replaced with guessed estimates.
- This schema does not contain a calculated impact probability or a derived risk score.

## Configuration

Set NEO_DATABASE_URL in the runtime environment. Never commit credentials or .env files.
The session factory is lazy and raises a clear configuration error if the variable is absent.

## Migration plan

The ORM metadata is the schema contract for this phase. Alembic migrations, transactional
upserts, retention policy, and database integration tests are the next persistence tasks.

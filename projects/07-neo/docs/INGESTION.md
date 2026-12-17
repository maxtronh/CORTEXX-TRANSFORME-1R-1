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

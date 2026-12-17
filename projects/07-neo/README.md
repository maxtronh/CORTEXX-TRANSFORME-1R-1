# NEO Analytics (Project 07)

**Owner:** Manthan  
**Wave:** 1  
**Status:** API client implemented with offline tests

## Overview

NEO Analytics provides a Python client for querying JPL's Small-Body Database (SBDB) and Close Approach Data (CAD) APIs. The client is designed for reproducible scientific research with proper error handling, retries, and provenance tracking.

## Features

- **Pydantic v2 models** for request/response validation
- **httpx client** with configurable timeouts and bounded retries
- **Provenance metadata** (API version, request timestamp, parameters)
- **Offline mocked pytest tests** - no network calls in test suite
- **CLI query runner** for interactive exploration
- **Proper exception hierarchy** for HTTP, parsing, timeout, and rate-limit errors

## Installation

```bash
cd projects/07-neo
pip install -e .[dev]
```

## Quick Start

### Python API

```python
from neo_api.client.sbdb_client import SBDBClient
from neo_api.client.cad_client import CADClient

# Query SBDB for object data
with SBDBClient() as client:
    response = client.get_with_physical("433")  # Eros
    print(f"Object: {response.object.fullname}")
    print(f"Diameter: {response.object.phys_par.diam} km")
    print(f"Orbit class: {response.object.orbit.class_}")

# Query CAD for close approaches
with CADClient() as client:
    response = client.get_earth_approaches(dist_max="10LD", date_min="2024-01-01")
    for ca in response.close_approaches[:5]:
        print(f"{ca.cd}: {ca.des} at {ca.dist:.6f} au ({ca.v_rel:.2f} km/s)")
```

### CLI

```bash
# Query SBDB by designation
neo-api sbdb --des 433 --phys --ca

# Query SBDB by name
neo-api sbdb --name Eros --phys --sentry

# Get Earth close approaches (next 60 days)
neo-api cad-earth --dist-max 10LD

# Get close approaches for specific object
neo-api cad-object 433 --date-min 2020-01-01

# Custom CAD query
neo-api cad --des 433 --date-min 2020-01-01 --date-max 2025-01-01 --sort dist

# Request at most 25 results, beginning with result 51, sorted by descending distance
neo-api cad --limit 25 --sort=-dist
```

CAD `limit` is sent to the API; `limit-from` is a 1-based offset and requires `limit`.
Supported sort keys are `date`, `dist`, `dist-min`, `v-inf`, `v-rel`, `h`, and `object`;
prefix a key with `-` for descending order.
See the [JPL CAD API documentation](https://ssd-api.jpl.nasa.gov/doc/cad.html) for the
complete parameter reference.

For SBDB, designation `433` and SPK-ID `2000433` are distinct identifiers; the Eros
offline fixture and model assertions use this same pairing. SBDB `sigma_t` is the
numeric 3-sigma time uncertainty in minutes, while `sigma_tf` is its formatted
duration. CAD `t_sigma_f` is a formatted duration string; these source fields remain
separate so numeric and formatted uncertainties are not conflated.
See the [JPL SBDB API documentation](https://ssd-api.jpl.nasa.gov/doc/sbdb.html) for
field definitions and units.

## Backend and persistence foundation

The optional FastAPI service and SQLAlchemy persistence schema are available on the
feature branch. Install and start the API with:

    pip install -e '.[backend,dev]'
    uvicorn neo_api.backend.app:app --reload

See [Backend API](docs/BACKEND_API.md) for endpoint contracts and
[Database Schema](docs/DATABASE_SCHEMA.md) for the normalized persistence model.
The API is currently stateless; migrations, ingestion workers, and database-backed
read/write endpoints are not yet implemented.


## Database migrations and ingestion

Install the backend extras with `pip install -e ".[backend,dev]"`, configure `NEO_DATABASE_URL`, and run `alembic upgrade head` from this project directory. See [JPL ingestion and persistence](docs/INGESTION.md) for response ingestion, provenance, and data-linking rules.


## Visual dashboard

The React + TypeScript dashboard prototype lives in [`frontend/`](frontend/). See [frontend setup](frontend/README.md) for local development and build commands. Dashboard chart and catalog values are marked as illustrative preview data until connected to verified API responses.

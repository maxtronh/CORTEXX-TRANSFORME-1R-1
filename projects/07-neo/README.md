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

\`\`\`bash
cd projects/07-neo
pip install -e '.[dev]'
\`\`\`

## Quick Start

### Python API

\`\`\`python
from neo_api.client.sbdb_client import SBDBClient
from neo_api.client.cad_client import CADClient

with SBDBClient() as client:
    response = client.get_with_physical("433")
    print(f"Object: {response.object.fullname}")
    print(f"Diameter: {response.object.phys_par.diam} km")
    print(f"Orbit class: {response.object.orbit.class_}")

with CADClient() as client:
    response = client.get_earth_approaches(dist_max="10LD", date_min="2024-01-01")
    for ca in response.close_approaches[:5]:
        print(f"{ca.cd}: {ca.des} at {ca.dist:.6f} au ({ca.v_rel:.2f} km/s)")
\`\`\`

### CLI

\`\`\`bash
neo-api sbdb --des 433 --phys --ca
neo-api sbdb --name Eros --phys --sentry
neo-api cad-earth --dist-max 10LD
neo-api cad-object 433 --date-min 2020-01-01
neo-api cad --des 433 --date-min 2020-01-01 --date-max 2025-01-01 --sort dist
neo-api cad --limit 25 --sort=-dist
\`\`\`

CAD \`limit\` is sent to the API; \`limit-from\` is a 1-based offset and requires \`limit\`.
Supported sort keys are \`date\`, \`dist\`, \`dist-min\`, \`v-inf\`, \`v-rel\`, \`h\`, and \`object\`;
prefix a key with \`-\` for descending order. See the [JPL CAD API documentation](https://ssd-api.jpl.nasa.gov/doc/cad.html).

For SBDB, designation \`433\` and SPK-ID \`2000433\` are distinct identifiers. SBDB \`sigma_t\` is the numeric 3-sigma time uncertainty in minutes, while \`sigma_tf\` is its formatted duration. CAD \`t_sigma_f\` is a formatted duration string; these source fields remain separate. See the [JPL SBDB API documentation](https://ssd-api.jpl.nasa.gov/doc/sbdb.html).

## Backend and persistence foundation

The optional FastAPI service and SQLAlchemy persistence schema are available on the feature branch. Install and start with:

\`\`\`bash
pip install -e '.[backend,dev]'
uvicorn neo_api.backend.app:app --reload
\`\`\`

See [Backend API](docs/BACKEND_API.md), [Database Schema](docs/DATABASE_SCHEMA.md), and [JPL ingestion and persistence](docs/INGESTION.md). The API is currently stateless; ingestion helpers persist responses when called by an application/service.

## Database migrations

Configure \`NEO_DATABASE_URL\` and run \`alembic upgrade head\` from this project directory. The initial migration is a schema baseline. Its downgrade is intentionally blocked to avoid dropping application tables/data; create a reviewed forward migration for schema changes.

## Visual dashboard

The React + TypeScript dashboard prototype lives in [\`frontend/\`](frontend/). See [frontend setup](frontend/README.md). Dashboard chart and catalog values are illustrative preview data until connected to verified API responses.

## ML training

The API, schemas, database models, and dashboard are not trained AI models. An experimental orbit-class research baseline and reproducible training workflow are documented in [MODEL_TRAINING_PLAN.md](docs/MODEL_TRAINING_PLAN.md). Install \`pip install -e '.[ml,dev]'\` and use the documented CSV schema to train locally. This classifier does not predict trajectories, collision probability, or impact risk. No trained model artifact or model-performance claim is committed.

# PROJECT 3 — FLOOD INTELLIGENCE ARCHITECTURE

## 1. High-Level Architecture

The project follows a modular, layered architecture with clear separation of concerns:

```
┌─────────────────────────────────────────────────────────────────┐
│                          FRONTEND LAYER                         │
│  Next.js + TypeScript Application                                │
│  - Interactive map (MapLibre GL)                                 │
│  - Flood extent visualization                                    │
│  - Historical analysis and charts                                │
│  - Data source information and reports                           │
│  - Model performance evaluation                                  │
│  - Alerts and notifications                                      │
└───────────────────────▲─────────────────────────────────────────┘

│                                                                  │
│ API calls (fetch flood data, maps, reports)                    │

│                                                                  ▼

┌─────────────────────────────────────────────────────────────────┐
│                          BACKEND LAYER                            │
│  FastAPI Service (Python 3.11+)                                  │
│  - REST API with OpenAPI/Swagger docs                            │
│  - Pydantic v2 request/response validation                       │
│  - Data ingestion services (MODIS, Landsat, GPM)                 │
│  - Geospatial processing services (CRS, resampling, crop)        │
│  - ML inference endpoint                                         │
│  - Baseline model (water-index rule)                             │
│  - Health-check and status endpoints                             │
│  - Structured logging                                            │
└───────────────────────▲─────────────────────────────────────────┘

│                                                                  │
│ PostgreSQL/PostGIS queries                                                                   │

│                                                                  ▼

┌─────────────────────────────────────────────────────────────────┐
│                          DATA LAYER                               │
│  - PostgreSQL with PostGIS extension                               │
│  - Object storage (S3/MinIO) for satellite data caches           │
│  - Dataset registry (CSV files)                                  │
└───────────────────────▲─────────────────────────────────────────┘

│                                                                  │
│ File system / artifact versioning                                │

│                                                                  ▼

┌─────────────────────────────────────────────────────────────────┐
│                          EXTERNAL DATA SOURCES                   │
│  - NASA LP DAAC (MODIS products)                                 │
│  - USGS EarthExplorer / Landsat API                              │
│  - NASA GSFC GPM/IMERG API                                       │
│  - NASA NSIDC (NASADEM, SRTM)                                    │
│  - Any SAR providers (Sentinel-1) — future                       │
└─────────────────────────────────────────────────────────────────┘

## 2. Component Diagram

```mermaid
graph TD
    UI[Next.js UI / MapLibre]
    UI -->|REST API calls| API[FastAPI Service]
    
    API -->|validates & routes| SCHED[Request Router]
    SCHED -->|data ingestion| ING[Data Connector]
    SCHED -->|geospatial processing| PRE[Preprocessor]
    SCHED -->|ML inference| MLA[Model Adapter]
    SCHED -->|evaluation| EVAL[Evaluator]
    
    ING -->|MODIS queries| MODIS_API[NASA MODIS API]
    ING -->|Landsat queries| LANDSAT_API[USGS Landsat API]
    ING -->|GPM queries| GPM_API[NASA IMERG API]
    
    PRE -->|CRS align| CRS[pyproj / rasterio]
    PRE -->|resample| RESAMPLE[rioxarray / rasterio]
    PRE -->|crop/crop| CROP[bounding box extraction]
    
    MLA -->|water-index rule| RULE[NDMI/NDWI threshold]
    MLA -->|ML model| UNET[U-Net / RF]
    
    EVAL -->|metrics| METRICS[IoU, F1, Precision, Recall]
    EVAL -->|comparison| COMP[vs reference perimeter]
    
    ING -->|caches| CACHE[(Object Storage)]
    PRE -->|writes| PG[(PostgreSQL/PostGIS)]
    EVAL -->|writes| PG
    MLA -->|results| PG
    
    OBS[Logs & Experiment Tracking] -->|records| ING
    OBS -->|records| PRE
    OBS -->|records| MLA
    OBS -->|records| EVAL
    
    style UI fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style API fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style DATA fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style EXT fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

## 3. Data Flow Diagrams

### End-to-End Data and Model Workflow

```mermaid
flowchart TD
    A[Select Study Region and Question] --> B[Resolve Dataset Product and Version]
    B --> C[Retrieve Small Sample with Provenance]
    C --> D[Validate Schema, Units, CRS, QA Flags]
    D --> E{Data Fit for Intended Use?}
    E -->|No| F[Record Gap and Narrow Scope]
    F --> B
    E -->|Yes| G[Preprocess and Align Observations]
    G --> H[Create Features / Labels / Reference Set]
    H --> I[Run Transparent Baseline]
    I --> J[Train or Configure Candidate Model]
    J --> K[Independent Evaluation]
    K --> L{Quality Gate Passed?}
    L -->|No| M[Error Analysis and Revision]
    M --> G
    L -->|Yes| N[Version Model and Results]
    N --> O[Expose via API and Dashboard]
    O --> P[Monitor Data Drift and Failures]
+
+```mermaid
+flowchart LR
+    USER[Project User] --> UI[Project Dashboard / Map]
+    UI --> API[Project API]
+    API --> SVC[Flood Intelligence AI Service]
+    SRC[Verified Data Sources] --> ING[Project Data Connector]
+    ING --> QA[Metadata and Quality Checks]
+    QA --> RAW[(Project Data Store)]
+    RAW --> PRE[Preprocessing and Feature Engineering]
+    PRE --> ENG[AI / Scientific Analytics Engine]
+    ENG --> VAL[Evaluation and Uncertainty Checks]
+    VAL --> RES[(Versioned Results)]
+    RES --> API
+    REG[(Shared Dataset / Model Registry)] --> SVC
+    OBS[Logs and Experiment Tracking] --> ING
+    OBS --> ENG
+```
```

## 4. Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | Next.js 14, TypeScript | Web application framework |
| Frontend | MapLibre GL JS | Interactive geographic map |
| Frontend | React Charts / D3 | Visualization charts |
| Backend | FastAPI | HTTP service framework |
| Backend | Pydantic v2 | Schema validation |
| Backend | Python 3.11+ | Runtime |
| Backend | httpx | Async HTTP client for APIs |

## 5. API Design Principles

1. Versioned endpoints - API v1 prefix for all endpoints
2. Consistent error format - JSON with `error`, `message`, `type`, `path` fields
3. Provenance in every response - every data object includes source/version/retrieval metadata
4. Explicit opt-in for ML - separate endpoints for baseline vs. ML model inference
5. Clear success/failure - HTTP 200 with data or appropriate error code, never ambiguous
6. Timeout-bounded - all external API calls have configurable timeouts
7. Bounded retries - maximum 3 retries with exponential backoff for transient errors
8. Rate-limit aware - respect provider rate limits, implement client-side caching

| Backend | respx | Mock/record HTTP interactions |

## 6. Security Architecture

- Input validation - Pydantic v2 schemas validate all request data
- CORS restrictions - configured to approved origins only
- Environment-based configuration - .env files for development, production secrets never in repo
- Structured logging - JSON format, no sensitive data (no API keys, passwords, PII)
- Rate limiting - per-endpoint limits, proxy-level limits for external APIs
- Safe file handling - uploaded files scanned, size limits, sandboxed processing
- Dependency security - regular `pip-compile` and `pip-audit` runs in CI
- No hardcoded secrets - all credentials from environment variables
- API error handling - generic messages to clients, detailed errors logged internally

| Geospatial | rasterio | Raster I/O and warping |
| Geospatial | geopandas | Vector operations |

## 7. Data Storage Model

### PostgreSQL/PostGIS Tables

```sql
-- Dataset metadata
CREATE TABLE datasets (
    dataset_id VARCHAR(20) PRIMARY KEY,
    project_id VARCHAR(20) REFERENCES projects(project_id),
    provider VARCHAR(100) NOT NULL,
    product VARCHAR(100) NOT NULL,
    version VARCHAR(50),
    official_url TEXT,
    access_method VARCHAR(50) NOT NULL,
    spatial_resolution VARCHAR(50),
    temporal_resolution VARCHAR(50),
    coverage_wkt TEXT,
    variables_json JSONB,
    format VARCHAR(20) NOT NULL,
    license VARCHAR(100) NOT NULL,
    access_status VARCHAR(20) NOT NULL DEFAULT 'unknown',

## 8. Error Handling Strategy

### HTTP Error Response Format

```json
{
  "error": "ERROR_TYPE",
  "message": "Human-readable explanation",
  "path": "request.path",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Error Categories

| Status | Category | When |
|--------|----------|------|
| 400 | Bad Request | Invalid input parameters, malformed JSON |
| 404 | Not Found | No data for selected region/temporal range |
| 422 | Validation Error | Pydantic schema validation failures |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Error | Unexpected processing failure |
| 503 | Unavailable | External service down, retry needed |

### Specific Error Cases

- **Invalid bbox**: "Bounding box must have west < east and south < north"
- **Date range too large**: "Date range cannot exceed 365 days for moderate-resolution data"
- **No satellite data**: "No MODIS overpass found for selected region and date range"
- **QA flag failure**: "73% of pixels failed QA flags; reducing scope or adjusting filters recommended"
- **Model not trained**: "Baseline model not yet trained for selected sensor; run preprocessing first"

    provenance_reference TEXT,
    date_accessed TIMESTAMP,
    last_verified TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'unknown'
);

-- Flood events
CREATE TABLE flood_events (
    event_id SERIAL PRIMARY KEY,
    dataset_id VARCHAR(20) REFERENCES datasets(dataset_id),
    bbox_wkt TEXT NOT NULL,
    date_start TIMESTAMP NOT NULL,
    date_end TIMESTAMP NOT NULL,
    sensor VARCHAR(20),
    retrieval_date TIMESTAMP NOT NULL,
    provenance_json JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
);

-- Flood extent results
CREATE TABLE flood_extents (
    extent_id SERIAL PRIMARY KEY,
    event_id INTEGER REFERENCES flood_events(event_id),
    polygon GeoJSON NOT NULL,
    confidence FLOAT NOT NULL,
    mask_path VARCHAR(255),
    created_at TIMESTAMP DEFAULT NOW(),
    model_version VARCHAR(50),
    evaluation_metrics JSONB
);

-- Evaluation results
CREATE TABLE evaluation_results (
    result_id SERIAL PRIMARY KEY,
    extent_id INTEGER REFERENCES flood_extents(extent_id),
    metric VARCHAR(20) NOT NULL,
    value FLOAT NOT NULL,
    reference_data_id INTEGER,
    notes TEXT
);
```

### Object Storage Layout

- Raw satellite data caches
- Processed masks and outputs
- Model checkpoints and configuration
- Provenance metadata archives

| Geospatial | pyproj | CRS transformation |
| Geospatial | xarray | Array metadata for rasters |
| Geospatial | shapely | Geometric operations |
| Geospatial | pyogrio / PostGIS | PostGIS integration |
| ML | scikit-learn | Random Forest baseline |
| ML | torch / torchgeo | U-Net (if labels available) |
| Database | PostgreSQL + PostGIS | Geospatial metadata store |
| packaging | Poetry / pip | Dependency management |
| CI | GitHub Actions | Testing and builds |
| Docs | MkDocs / MD | Documentation generation |

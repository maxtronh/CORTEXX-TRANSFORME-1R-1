# Urban Heat Intelligence AI — Architecture and Workflows

**Project ID:** 05<br>
**Owner:** Yugwardhan<br>
**Status:** Prototype implemented (offline multi-summer Nagpur fixture, NASA POWER client, FastAPI service on port 8005, interactive dashboard, and pytest suite; live Landsat/MODIS Earthdata granule download pending)

## 1. Problem and objective
Analyze land-surface temperature patterns and identify persistent urban thermal hotspots. Satellite LST is not identical to near-surface air temperature.

## 2. Candidate data inputs
Landsat thermal products for land-surface temperature; MODIS LST for temporal context; NASA POWER meteorological context; land-cover/vegetation layers.

Dataset product IDs, versions, access conditions, resolutions, units and coverage must be verified in the project dataset audit before implementation.

## 3. System architecture

```mermaid
flowchart LR
    USER[Project User] --> UI[Project Dashboard / Map]
    UI --> API[Project API]
    API --> SVC[Urban Heat Intelligence AI Service]
    SRC[Verified Data Sources] --> ING[Project Data Connector]
    ING --> QA[Metadata and Quality Checks]
    QA --> RAW[(Project Data Store)]
    RAW --> PRE[Preprocessing and Feature Engineering]
    PRE --> ENG[AI / Scientific Analytics Engine]
    ENG --> VAL[Evaluation and Uncertainty Checks]
    VAL --> RES[(Versioned Results)]
    RES --> API
    REG[(Shared Dataset / Model Registry)] --> SVC
    OBS[Logs and Experiment Tracking] --- ING
    OBS --- ENG
```

### Architecture explanation
- **Data connector:** retrieves only the verified products and records provenance.
- **Quality checks:** validates schema, units, geospatial reference, time coverage, missing values and source-specific quality flags.
- **Preprocessing:** aligns data to the project’s spatial and temporal analysis unit.
- **AI/analytics engine:** implements the project-specific functionality below.
- **Evaluation:** records independent reference data, metrics, uncertainty and limitations before results are exposed.
- **API/dashboard:** displays maps, tables, time series and downloadable reports.

## 4. End-to-end data and model workflow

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
```

## 5. Project-specific operational workflow

```mermaid
sequenceDiagram
    participant U as Analyst
    participant API as Project API
    participant D as Data Connector
    participant Q as Quality Validator
    participant M as Model/Analytics
    participant R as Results Store
    U->>API: Submit region, date range and analysis
    API->>D: Request verified source data
    D-->>API: Data + provenance metadata
    API->>Q: Validate schema, units, coverage and QA
    Q-->>API: Validation result and warnings
    alt Data passes required checks
        API->>M: Run project workflow
        M-->>API: Output + uncertainty + diagnostics
        API->>R: Save versioned result and provenance
        R-->>API: Result identifier
        API-->>U: Map, report and limitations
    else Data fails checks
        API-->>U: Explain blocker and do not produce unsupported result
    end
```

## 6. AI features — planned build vs technology used

### Features the team builds
LST mapping; hotspot detection; temporal comparisons; urban vegetation/built-up comparison; neighborhood summaries.

### Candidate models and algorithms
Thermal product analysis, spatial regression, Random Forest/XGBoost and time-series anomaly methods.

These are candidate methods, not a commitment to use all methods. Select models only after inspecting data, labels, scientific assumptions and compute constraints.

## 7. Tools and technology stack
Python, Rasterio, Xarray, GeoPandas, Scikit-learn, XGBoost, PostGIS, Plotly/MapLibre.

Shared platform conventions: Python services, FastAPI interfaces, PostgreSQL/PostGIS metadata and geospatial queries, versioned data artifacts, Pytest, Git feature branches and pull-request review. Select only tools required by this project.

## 8. Expected outputs
LST maps, hotspot clusters, time-series charts and urban heat exposure indicators.

## 9. Scientific and engineering quality gates
Verify units and scaling; distinguish LST from air temperature; account for overpass time, cloud masks, emissivity and spatial aggregation.

Every result must retain dataset source/version, retrieval date, preprocessing configuration, code/model version, evaluation split, metrics and limitations. Do not describe a planned capability as implemented until code and tests demonstrate it.

## 10. Project acceptance workflow
1. Project owner verifies source/product documentation.
2. A small sample retrieval is reproduced by another team member.
3. Data checks and preprocessing tests pass.
4. Baseline and candidate approach are compared on independent data where available.
5. Scientific claims and uncertainty are reviewed.
6. API and visualization contract is tested.
7. Documentation and diagrams are updated to match actual code.
8. Changes are submitted through a feature branch and peer-reviewed pull request.

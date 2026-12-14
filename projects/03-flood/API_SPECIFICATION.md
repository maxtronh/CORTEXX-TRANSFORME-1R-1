# PROJECT 3 — FLOOD INTELLIGENCE API SPECIFICATION

## 1. Overview

The Project 3 Flood Intelligence API is a FastAPI service with Pydantic v2 schemas. All endpoints are versioned under `/api/v1/` and provide OpenAPI/Swagger documentation at `/docs`.

**Base URL**: `http://localhost:8000/api/v1`

**Security**:
- Input validation via Pydantic v2
- CORS configured to approved origins
- Environment-based configuration (`.env` files)
- Rate-limiting on ingestion endpoints

**Provenance**: Every response includes provenance metadata (source, version, retrieval date, access method).

## 2. Error Response Format

All error responses follow a consistent JSON schema:

```json
{
  "error": "ERROR_TYPE",
  "message": "Human-readable explanation",
  "path": "request.path",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

HTTP status codes:
- **400** Bad Request — Invalid input parameters
- **404** Not Found — No data for selected region/temporal range
- **422** Validation Error — Pydantic schema validation failures
- **429** Too Many Requests — Rate limit exceeded
- **500** Internal Error — Unexpected processing failure
- **503** Unavailable — External service down, retry needed
```

## 3. Endpoints

### 3.1 Flood Event Endpoints

#### `GET /api/v1/flood/health`

Health check endpoint.

**Response**:

```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "version": "1.0.0"
}
```

#### `POST /api/v1/flood/query`

Query flood extent for a selected region and time period.

**Request Body (FloodEventRequest)**:

```json
{
  "bounding_box": {
    "west": -125.0,
    "east": -120.0,
    "south": 35.0,
    "north": 38.0
  },
  "date_range": {
    "start": "2024-06-01",
    "end": "2024-06-30"
  },
  "sensor": "MODIS",
  "reference_data_path": "/path/to/reference.geojson"
}
```

**Fields**:

| Field | Type | Description |
|-------|------|-------------|
| `bounding_box` | `BoundingBox` | West, east, south, north coordinates in EPSG:4326 |
| `date_range` | `DateRange` | Start and end dates (ISO 8601, inclusive) |
| `sensor` | `SensorType` | MODIS, LANDSAT, or GPM |
| `reference_data_path` | `Optional[str]` | Path to independent flood perimeter reference data |

**Response (FloodEventResponse)**:

```json
{
  "event_id": "auto-generated",
  "bounding_box": {"west": -125.0, "east": -120.0, "south": 35.0, "north": 38.0},
  "date_range": {"start": "2024-06-01", "end": "2024-06-30"},
  "sensor": "MODIS",
  "flood_extent": {
    "type": "Polygon",
    "coordinates": [[[...]]],
    "confidence": 0.85
  },
  "affected_area_km2": 1250.5,
  "precipitation_mm": 240.3,
  "provenance": {
    "source": "NASA MODIS",
    "product": "MODJSON",
    "version": "6.1",
    "retrieval_date": "2024-06-15T12:00:00Z",
    "access_method": "API",
    "query_date": "2024-01-15T10:30:00Z"
  },
  "evaluation": {
    "iou": 0.72,
    "f1": 0.78,
    "precision": 0.81,
    "recall": 0.74,
    "reference_data": "independent_perimeter_geojson"
  } if validation data available else null
```

**Error Responses**:

- 400: Invalid bounding box, invalid date range, unsupported sensor
- 404: No satellite overpass found for selected region/temporal range
- 422: Pydantic validation failure

#### `GET /api/v1/flood/events`

List flood events stored in the database.

**Query Parameters**:

| Parameter | Type | Description |
|-----------|------|-------------|
| `skip` | `int` | Number of records to skip (default: 0) |
| `limit` | `int` | Maximum records to return (default: 100) |
| `status` | `str` | Filter by status (pending, completed, failed) |

**Response**: JSON array of event summaries with event_id, sensor, date_range, status, retrieval_date, and provenance summary.

#### `GET /api/v1/flood/events/{event_id}`

Retrieve a specific flood event by ID.

**Response**: Full event details including bounding box, date range, sensor, flood extent polygon, affected area, provenance, and evaluation metrics.
```
#### Dataset Endpoints

#### `GET /api/v1/datasets/`

List registered datasets.

**Response**: JSON array of `DatasetRegisterEntry` objects from the DATASET_REGISTER.csv.

#### `GET /api/v1/datasets/{dataset_id}`

Retrieve dataset metadata by ID.

**Response**: Full dataset record including provider, product, version, access method, spatial/temporal resolution, format, license, and provenance.
```
#### Provenance Endpoint

#### `GET /api/v1/provenance/{query_id}`

Retrieve provenance metadata for a specific query.

**Parameters**:

| Parameter | Type | Description |
|-----------|------|-------------|
| `query_id` | `str` | Unique identifier for the query/provenance record |

**Response**: JSON object with source, product, version, retrieval date, access method, and query parameters.

## 4. Schema Definitions

### 4.1 BoundingBox

```pydantic
class BoundingBox(BaseModel):
    west: float  # must be < east, in EPSG:4326
    east: float  # must be > west, in EPSG:4326
    south: float  # must be < north, in EPSG:4326
    north: float  # must be > south, in EPSG:4326
```

### 4.2 DateRange

```pydantic
class DateRange(BaseModel):
    start: date  # ISO 8601 date, inclusive
    end: date  # ISO 8601 date, inclusive; cannot exceed 365 days from start for moderate-resolution data
```

### 4.3 SensorType

```pydantic
class SensorType(str, Enum):
    MODIS = "MODIS"
    LANDSAT = "LANDSAT"
    GPM = "GPM"
```

### 4.4 FloodExtentPolygon

```pydantic
class FloodExtentPolygon(BaseModel):
    type: Literal["Polygon"]
    coordinates: List[List[List[float]]]  # GeoJSON coordinate format
    confidence: float  # 0.0 to 1.0
```

### 4.5 FloodEventSummary

```pydantic
class FloodEventSummary(BaseModel):
    event_id: str
    sensor: SensorType
    date_range: DateRange
    status: str  # pending, completed, failed
    affected_area_km2: Optional[float]
    precipitation_mm: Optional[float]
    retrieval_date: datetime
```

### 4.6 EvaluationMetrics

```pydantic
class EvaluationMetrics(BaseModel):
    iou: float  # Intersection over Union, 0.0 to 1.0
    f1: float  # F1 score, 0.0 to 1.0
    precision: float  # 0.0 to 1.0
    recall: float  # 0.0 to 1.0
```

### 4.7 ProvenanceMetadata

```pydantic
class ProvenanceMetadata(BaseModel):
    source: str  # e.g., "NASA MODIS", "USGS Landsat", "NASA GPM"
    product: str  # product identifier
    version: str  # product version/collection
    retrieval_date: datetime
    access_method: str  # e.g., "API", "HTTP download"
    query_parameters: Dict[str, Any]  # stored query for reproducibility
```
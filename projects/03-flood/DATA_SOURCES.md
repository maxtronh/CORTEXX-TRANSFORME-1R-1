# PROJECT 3 — FLOOD INTELLIGENCE DATA SOURCES

## 1. Overview

This document documents external data sources considered for Project 3 Flood Intelligence. Each source includes official URLs, API documentation, authentication requirements, data format, spatial and temporal coverage, resolution and units, licensing, and rate limits.

## 2. Candidate Data Sources — Summary

| # | Source | Key Resolution | Coverage | Temporal | Primary Variable |
|---|--------|---------------|----------|----------|-----------------|
| 1 | NASA MODIS Flood Extent | 500 m – 1 km | Global | 2000–present, 16-day composite | Flood mask, QA flags |
| 2 | NASA Landsat 8/9 Level-2 | 30 m | Global (scene-based) | 1972–present, 8/16-day revisit | Multi-spectral bands |
| 3 | NASA GPM IMERG | ~10 km | Global (50°N–50°S) | 2014–present, half-hourly | Rainfall accumulation |
| 4 | NASA NASADEM | 30 m | Global (60°N–60°S) | 2015 (single epoch) | Elevation |
| 5 | Sentinel-1 SAR | 5 m × 20 m | Global (orbit-dependent) | 6-day revisit | Backscatter coefficient |

## 3. Detailed Source Documentation — MODIS

### NASA MODIS Flood Extent Products

- **Official URL**: https://lpdaac.usgs.gov/products/mod13q1v061/
- **API Documentation**: https://modis.gsfc.nasa.gov/data/, https://lpdaac.usgs.gov/documentation/data-access/
- **Authentication**: NASA Earthdata registration required (free)
- **Data Format**: HDF-EOS5, GeoTIFF, MODJSON (simplified JSON)
- **Spatial Coverage**: Global (sinusoidal tile grid)
- **Temporal Coverage**: 2000–present (product-dependent), 16-day composite
- **Spatial Resolution**: Product-specific (500 m to 1 km typical)
- **Temporal Resolution**: 16-day composite; daily overpasses with QC flags
- **Key Variables**: `MODIS_flood_mask`, `QC` quality control flags
- **Units**: Scaled integers (varies by product)
- **Licensing**: NASA open data policy; free use with proper citation
- **Rate Limits**: Earthdata API: 1 request/second per IP (throttled)
- **Notes**: Cloud contamination affects validity; QA flags must be checked; product versions change; verify before use

### NASA Landsat 8/9 Level-2

- **Official URL**: https://elevation.nasa.gov/landsat, https://www.usgs.gov/landsat-choice
- **API Documentation**: https://developers.google.com/earth-engine/datasets, https://www.usgs.gov/landsat-datasets
- **Authentication**: USGS EarthExplorer account (free), no auth for public data
- **Data Format**: GeoTIFF, IPL, HDF4 (older products)
- **Spatial Coverage**: Global (scene-based coverage)
- **Temporal Coverage**: 1972–present, 8-day revisit (two satellites), varies by latitude
- **Spatial Resolution**: 30 m (visible/NIR), 15 m (panchromatic), 60 m (thermal)
- **Temporal Resolution**: 8-day revisit (Landsat 8+9), 16-day (single satellite)
- **Key Variables**: Red, NIR, SWIR, Blue, Green, Coastal Aerosol bands; pixel quality assessment
- **Units**: Radiance scaled (per metadata); reflectance (calibrated products)
- **Licensing**: USGS Free Data Policy; no restrictions, required to cite USGS/NASA
- **Rate Limits**: N/A (direct download), EarthExplorer: reasonable use policy
- **Notes**: Atmospherically corrected (Level-2C) available; cloud-dependent in tropical regions; larger file sizes than MODIS; best for local detailed analysis

### NASA GPM IMERG Precipitation Data

- **Official URL**: https://pmm.nasa.gov/imerg, https://gpm.nasa.gov/data-access/imerg
- **API Documentation**: https://pmm.nasa.gov/docs/services/api/temporal/half-hourly, https://crem.larc.nasa.gov/
- **Authentication**: NASA Earthdata registration (free), some endpoints require MAP_KEY
- **Data Format**: JSON (half-hourly/daily), NetCDF (multi-day/monthly), HDF5 (ancillary)
- **Spatial Coverage**: Global (50°N–50°S), pole gaps exist
- **Temporal Coverage**: 2000-present (early release), full from 2014-present
- **Spatial Resolution**: ~10 km native, aggregable
- **Temporal Resolution**: Half-hourly (native), daily accumulation, monthly totals
- **Key Variables**: `precipitation` (mm), `quality_flag`, `raining` (binary), `snow` (if applicable)
- **Units**: millimeters (mm) - half-hourly or daily total
- **Licensing**: NASA open data policy; free use with proper citation
- **Rate Limits**: NASA POWER: 10 requests/minute, GES DISC: varies by endpoint
- **Notes**: Multiple early-run versions (early/final/late), half-hourly ideal for flood onset, daily for correlation, gap-filling may introduce artifacts, Earthdata registration required

### NASA NASADEM Elevation Data

- **Official URL**: https://nsidc.org/data/nasaDEM, https://eosda.nasa.gov/nasa-dem
- **API Documentation**: https://nsidc.org/data/nasaDEM/documentation, https://cmr.earthdata.nasa.gov/search/coupled/api/
- **Authentication**: NASA Earthdata registration (free)
- **Data Format**: GeoTIFF
- **Spatial Coverage**: Global (60°N–60°S), pole regions not covered
- **Temporal Coverage**: 2015 (single epoch, based on SRTM)
- **Spatial Resolution**: 30 m (1-arc-second grid)
- **Temporal Resolution**: Single epoch (2000 SRTM data), not a time series
- **Key Variables**: `elevation` (meters above mean sea level), `h_accuracy`, `quality_level`
- **Units**: meters (height above mean sea level)
- **Licensing**: NASA open data policy; free use with proper citation
- **Rate Limits**: N/A (direct download), Earthdata: reasonable use
- **Notes**: Replaces SRTM 30 m product; fill values at boundaries; vertical accuracy ±10 m (90% of points); limitations in mountainous/vegetation areas; essential for flood depth inference combined with extent data

### Sentinel-1 SAR (Future Consideration)

- **Official URL**: https://scihub.copernicus.eu, https://www.eo-window.org/sentinel1
- **API Documentation**: https://sentinel.esa.int/web/sentinel/missions/sentinel-1, https://docs.asf.alaska.edu/
- **Authentication**: Free Copernicus registration, token-based API
- **Data Format**: Ground Range Detected (GRD), complex IQ data
- **Spatial Coverage**: Global (orbit-dependent)
- **Temporal Resolution**: 6-day revisit (two satellites)
- **Spatial Resolution**: 5 m × 20 m (ground range)
- **Key Variables**: \(\sigma^0\) (backscatter), gamma nought, beta nought; terrain correction available
- **Units**: Decibel (dB)
- **Licensing**: Copernicus Open Access Licence (CC-BY 4.0)
- **Rate Limits**: Varies by endpoint, no strict download limits
- **Notes**: Penetrates clouds, day-night capability; sensitive to surface roughness/vegetation/moisture; excellent for flood mapping under cloud cover; requires radiometric terrain correction; may require paid access for large volumes; future integration consideration

## 4. Selected Sources for Project 3

Based on the project objectives (mapping observed flood extent), the following sources are selected for initial implementation:

| Priority | Source | Reason for Selection |
|----------|--------|----------------------|
| 1 | NASA MODIS Flood Extent | Broad temporal coverage (2000+), global coverage, frequent overpasses (16-day composite), established flood mask products |
| 2 | NASA Landsat 8/9 Level-2 | High spatial resolution (30 m), detailed analysis, optical data for clear conditions |
| 3 | NASA GPM IMERG | Precipitation analysis, flood onset correlation, complementary to satellite extent data |
| 4 | NASA NASADEM | Elevation reference for terrain analysis, flood depth inference bounds |
| 5 | Sentinel-1 SAR | Future consideration for cloudy regions, all-weather capability |

## 5. Access and Authentication Workflow

### 5.1 NASA Earthdata Registration

1. Register at https://urs.earthdata.nasa.gov/users/new
2. Obtain Earthdata Login credentials
3. Generate API key/token for programmatic access
4. Store credentials in `.env` file (never committed to repository)

```bash
# .env.example (never .env in repo)
NASA_EARTHDATA_USERNAME=your_username
NASA_EARTHDATA_PASSWORD=your_password
# or token-based
NASA_EARTHDATA_TOKEN=your_earthdata_token
```

### 5.2 MODIS Data Access

```python
# Example: Using Earthdata credentials with httpx
import httpx
from pathlib import Path

def get_modis_flood_data(bbox, date_range, username, password):
    """Retrieve MODIS flood data with authentication."""
    client = httpx.Client(
        auth=httpx.BasicAuth(username, password),
        timeout=30.0
    )
    # ... query MODIS APIs with bounding box and date range
```

### 5.3 GPM IMERG Access

```python
# Example: GPM data access with requests
import requests
import os

def get_gpm_precipitation(bbox, date_range):
    """Retrieve GPM IMERG precipitation data."""
    token = os.getenv("EARTHDATA_TOKEN")
    headers = {"Authorization": f"Bearer {token}"}
    
    params = {
        "bbox": ",".join(map(str, bbox)),
        "date_start": date_range["start"],
        "date_end": date_range["end"],
    }
    
    response = requests.get(
        "https://gpm1.gesdisc.eosdis.nasa.gov/opendap",
        params=params,
        headers=headers,
        timeout=60.0
    )
    return response
```

## 6. Data Provenance Tracking

Every data retrieval must record provenance metadata:

```python
provenance = {
    "source": "NASA MODIS",
    "product": "MODJSON_v6.1",  # exact product version
    "retrieval_date": datetime.utcnow().isoformat() + "Z",
    "access_method": "Earthdata API via httpx",
    "query_bbox": bbox,
    "query_date_range": date_range,
    "version": "6.1",  # MODIS collection version
    "download_url": response_url,
    "checksum": sha256_hash,  # optional integrity check
}
```

Provenance is stored alongside:
- Flood event records in PostgreSQL
- Flood extent result artifacts
- API response payloads
- Dashboard metadata panels
```

## 7. Rate-Limit Handling

```python
import time
import backoff

@backoff.on_exception(backoff.expo, requests.exceptions.HTTPError, max_tries=5)
def fetch_with_retry(client, method, *args, **kwargs):
    """Fetch data with exponential backoff retry."""
    try:
        response = await client.request(method, *args, **kwargs)
        response.raise_for_status()
        return response
    except requests.exceptions.HTTPError as e:
        if response.status_code in (429, 500, 502, 503, 504):
            # exponential backoff handled by decorator
            raise
        raise
```
```
```
```

## 8. Licensing and Attribution

All data sources require proper attribution:

### NASA Data Attribution
```
Dataset provided by NASA Earth Observing System (EOS).
Cite as: [Product Name], Collection [Version], NASA LP DAAC at USGS EROS Center.
Available online at: [URL]. Accessed [date].
```
```
```

## 9. Quality Control Flags

Each data source includes quality flags that must be checked:

### MODIS QA Flags (example)
- Bit 0: Land/water mask
- Bit 1: Cloud flag
- Bit 2: Cloud shadow flag
- Bit 3: Snow/ice flag
- Bit 4: Land flag
- Invalid pixels should be masked out before flood extent analysis
```
```

## 10. Spatial and Temporal Considerations

### 10.1 CRS Alignment
- All data must be aligned to EPSG:4326 (WGS84) for bbox queries
- Internal processing may use EPSG:3857 (Web Mercator) or local CRS
- Reproject using rasterio/geopandas with appropriate transformation
- Note: Web Mercator distorts area at high latitudes; use for display only

### 10.2 Temporal Alignment
- Match satellite overpass dates to flood event dates
- Allow tolerance window (e.g., ±3 days) for event detection
```
```

## 11. Known Limitations

| Source | Limitation | Mitigation |
|--------|-----------|------------|
| MODIS | 500 m / 1 km resolution - not suitable for local detail | Use Landsat for detailed areas; MODIS for regional overview |
| MODIS | Cloud cover obscures optical views | Consider SAR (Sentinel-1) for cloudy periods; document data gaps |
| MODIS | QA flags vary by product version | Verify product version; check release notes |
| Landsat | 16-day revisit, cloud-dependent | Use temporal stacking; combine with MODIS and GPM |
| GPM | 10 km native resolution, tropical only (50°N-50°S) | Acknowledge polar region gap; combine with other indicators |
| All Optical | Sun glint, terrain shadow, atmospheric conditions | Use QA flags; document conditions; consider SAR alternatives |
| DEM | 30 m resolution, single epoch | Not suitable for flood depth; use for bounding/inference only |
| Sentinel-1 | Requires radiometric terrain correction | Apply correction; may need paid access for large volumes |
| All | Co-registration errors between multi-sensor data | Rigorous CRS alignment; document residual misregistration |
- Multiple overpasses within event window can be stacked
- Document any gaps in coverage

### 10.3 Spatial Subsetting
- Crop to bounding box using rasterio WarpedVRT
- Apply mask for quality flags prior to cropping
- Resample to common resolution if merging multi-sensor data
- Record original resolution and any resampling parameters
```
```

### Landsat QA Flags
- See product-specific QA bit description
- Use `pixel_qa` band for cloud, shadow, snow assessment
- USGS provides quality assessment guidelines per product

### GPM IMERG Quality Flags
- `quality_flag`: 0-3 scale (0 = best quality)
- `raining`: binary indicator
- Data should be filtered by quality before flood analysis

### NASADEM Quality
- `h_accuracy`: vertical accuracy estimate
- Areas over water, coastlines, and mountains have higher uncertainty
- Mask accordingly for flood extent analysis
```
```

### USGS Landsat Attribution
```
Landsat images are provided by USGS. 
Cite as: Landsat [Collection Number] [Product Type]. USGS/NASA.
Available online at: https://www.usgs.gov/landsat. Accessed [date].
```

### GPM Data Attribution
```
GPM precipitation data provided by NASA.
Cite as: GPM IMERG [Product Version]. NASA Goddard Space Flight Center.
Available online at: https://pmm.nasa.gov/data-access/imerg. Accessed [date].
```

### NASADEM Attribution
```
NASADEM derived from SRTM data.
Cite as: NASADEM-HGT. NASA NSIDC/USGS.
Available online at: https://nsidc.org/data/nasaDEM. Accessed [date].
```

### Copernicus Sentinel-1 Attribution
```
Sentinel-1 data provided by European Space Agency (ESA).
Cite as: Sentinel-1 [Product Type]. ESA.
Available online at: https://scihub.copernicus.eu. Accessed [date].
```
```
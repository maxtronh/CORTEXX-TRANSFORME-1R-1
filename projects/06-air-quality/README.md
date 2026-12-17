# 06 — Air Quality Intelligence

CORTEXX NASA 20X | Wave 1

**Project Owner:** Manthan Wankhede (`@maxtronh`)
**Project Lead:** Manthan Wankhede (`@maxtronh`)
**Previous data-audit contributor:** Manoj (historical audit attribution retained)

This implementation provides a live-source explorer for NASA atmospheric satellite catalogue records and independent ground-monitor observations. It does not display invented pollutant values or claim satellite column measurements are surface concentrations.

## Data sources

- NASA Aura/OMI OMNO2 V004: tropospheric NO2 vertical-column product. The service searches granule metadata through NASA CMR; it does not yet download or decode science files.
- NASA MODIS MAIAC MCD19A2 V061: daily aerosol optical depth product. The service searches granule metadata through NASA CMR. AOD is not direct surface PM2.5.
- OpenAQ API v3: ground-level sensor locations and latest reported readings. An API key is required and is read only by the backend from OPENAQ_API_KEY.

## Scientific boundaries

1. NO2 vertical column, AOD, and near-surface pollutant concentration are different physical quantities.
2. Satellite granule discovery is not equivalent to successful science-file download, QA screening, reprojection, or analysis.
3. OpenAQ coverage is incomplete and varies by pollutant, location, provider, and time.
4. A station's latest values may refer to different timestamps; the UI preserves each observation time.
5. No synthetic readings are shipped or shown as real observations.

## Local setup (PowerShell)

    cd projects/06-air-quality
    py -3.11 -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"
    $env:OPENAQ_API_KEY = "YOUR_OPENAQ_KEY"
    uvicorn air_quality_intelligence.api:app --app-dir src --reload --port 8006

Open http://127.0.0.1:8006. API documentation is at http://127.0.0.1:8006/docs.

## API

- GET /api/health
- GET /api/products
- GET /api/satellite/granules?product=OMNO2&west=...&south=...&east=...&north=...&start=YYYY-MM-DD&end=YYYY-MM-DD
- GET /api/ground/locations?lat=...&lon=...&radius=...
- GET /api/ground/locations/{location_id}/latest

## Preview behavior

The dashboard starts empty. Users enter a study-area coordinate, then explicitly request live data. If a source is unavailable, the interface reports the error and does not substitute demo values. The interface is hand-authored HTML, CSS, and JavaScript and uses Leaflet for map rendering.

## Verification and current limitations

The code has been committed to an isolated feature branch. A successful local run and live-source verification have not yet been performed. NASA CMR metadata search is public. Downloading protected Earthdata science files requires NASA Earthdata authentication and is not included in this catalogue-only milestone. No validated surface-concentration model is claimed.

## References

- NASA CMR: https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html
- NASA OMNO2 catalogue: https://catalog.data.gov/dataset/omi-aura-nitrogen-dioxide-no2-total-and-tropospheric-column-1-orbit-l2-swath-13x24-km-v004
- NASA MCD19A2 V061: https://data.nasa.gov/dataset/modis-terraaqua-land-aerosol-optical-depth-daily-l2g-global-1km-sin-grid-v061-c3a26
- OpenAQ API v3: https://docs.openaq.org/

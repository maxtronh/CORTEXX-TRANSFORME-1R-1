from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient

from air_quality_intelligence.api import CMR_URL, app


def test_health_reports_live_only_policy():
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project_id"] == "06"
    assert payload["data_policy"] == "live-source-only; no synthetic observations"


def test_product_catalogue_is_explicit_about_measurements():
    with TestClient(app) as client:
        response = client.get("/api/products")
    assert response.status_code == 200
    products = {item["short_name"]: item for item in response.json()["products"]}
    assert products["OMNO2"]["measurement"] == "Vertical column density"
    assert "not" in products["OMNO2"]["warning"]
    assert products["MCD19A2"]["measurement"] == "Aerosol optical depth (AOD)"


def test_invalid_bounding_box_is_rejected_before_network_call():
    with TestClient(app) as client:
        response = client.get("/api/satellite/granules?west=10&south=0&east=-10&north=5")
    assert response.status_code == 422


def test_invalid_date_range_is_rejected_before_network_call():
    with TestClient(app) as client:
        response = client.get("/api/satellite/granules?start=2026-12-20&end=2026-12-01")
    assert response.status_code == 422


def test_dashboard_shell_and_assets_are_served():
    with TestClient(app) as client:
        page = client.get("/")
        script = client.get("/static/app.js")
        stylesheet = client.get("/static/styles.css")
    assert page.status_code == 200 and "Air Quality Intelligence" in page.text
    assert script.status_code == 200 and "fetch(" in script.text
    assert "api/satellite/granules" in script.text
    assert stylesheet.status_code == 200


def test_nasa_granule_response_maps_source_metadata(monkeypatch):
    nasa_payload = {"feed": {"entry": [{
        "id": "G123", "title": "OMI-Aura_L2-OMNO2_2026m1201",
        "producer_granule_id": "OMI-Aura_L2-OMNO2_2026m1201t0000",
        "time_start": "2026-12-01T00:00:00.000Z",
        "time_end": "2026-12-01T00:01:00.000Z",
        "links": [{"href": "https://example.nasa.gov/granule", "inherited": False}],
    }]}}
    response = Mock()
    response.json.return_value = nasa_payload
    response.raise_for_status.return_value = None
    fake_http = Mock()
    fake_http.get = AsyncMock(return_value=response)
    fake_http.aclose = AsyncMock()
    with TestClient(app) as client:
        monkeypatch.setattr(app.state, "http", fake_http)
        result = client.get("/api/satellite/granules?west=70&south=10&east=90&north=30")
    assert result.status_code == 200
    payload = result.json()
    assert payload["source"] == "NASA Common Metadata Repository"
    assert payload["retrieved_from"] == CMR_URL
    assert payload["granule_count"] == 1
    assert payload["granules"][0]["id"] == "G123"


def test_openaq_fails_closed_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAQ_API_KEY", raising=False)
    with TestClient(app) as client:
        response = client.get("/api/ground/locations?lat=21.1458&lon=79.0882")
    assert response.status_code == 503
    assert "OPENAQ_API_KEY" in response.json()["detail"]

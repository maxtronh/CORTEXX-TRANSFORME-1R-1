from fastapi.testclient import TestClient

from air_quality_intelligence.api import app


def test_health_reports_live_only_policy() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project_id"] == "06"
    assert payload["data_policy"] == "live-source-only; no synthetic observations"


def test_product_catalogue_is_explicit_about_measurements() -> None:
    with TestClient(app) as client:
        response = client.get("/api/products")
    assert response.status_code == 200
    products = {item["short_name"]: item for item in response.json()["products"]}
    assert products["OMNO2"]["measurement"] == "Vertical column density"
    assert "not" in products["OMNO2"]["warning"]
    assert products["MCD19A2"]["measurement"] == "Aerosol optical depth (AOD)"


def test_invalid_bounding_box_is_rejected_before_network_call() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/api/satellite/granules?west=10&south=0&east=-10&north=5"
        )
    assert response.status_code == 422

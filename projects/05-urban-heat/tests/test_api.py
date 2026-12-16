from __future__ import annotations

import json
from fastapi.testclient import TestClient
import httpx

from urban_heat_intelligence.api import create_app
from urban_heat_intelligence.connectors import NASAPowerClient


def _mock_power_transport(request: httpx.Request) -> httpx.Response:
    payload = {
        "properties": {
            "parameter": {
                "T2M": {"20250501": 34.8, "20250502": 35.2},
                "T2M_MAX": {"20250501": 41.5, "20250502": 42.1},
                "T2M_MIN": {"20250501": 27.4, "20250502": 28.0},
                "RH2M": {"20250501": 26.0, "20250502": 24.5},
                "ALLSKY_SFC_SW_DWN": {"20250501": 24.2, "20250502": 24.9},
            }
        }
    }
    return httpx.Response(200, json=payload)


def test_api_health_demo_and_exports() -> None:
    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_power_transport))
    app = create_app(power_client=NASAPowerClient(client=mock_client))
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["project_id"] == "05"

    demo = client.get("/api/demo/nagpur?uhi_threshold_c=2.5&ndvi_increase=0.15&ndbi_decrease=0.10")
    assert demo.status_code == 200
    body = demo.json()
    run_id = body["run_id"]
    assert body["provenance"]["data_mode"] == "synthetic_fixture"
    assert body["validation"]["quality_gate_passed"] is True

    csv_resp = client.get(f"/api/runs/{run_id}/export.csv")
    assert csv_resp.status_code == 200
    assert "Skin_LST_degC_is_not_2m_air_temp" in csv_resp.text

    geojson_resp = client.get(f"/api/runs/{run_id}/export.geojson")
    assert geojson_resp.status_code == 200
    fc = json.loads(geojson_resp.text)
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 63

    power_resp = client.get("/api/power/daily?lat=21.1458&lon=79.0882&start_date=2025-05-01&end_date=2025-05-02")
    assert power_resp.status_code == 200
    assert len(power_resp.json()["records"]) == 2

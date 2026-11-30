"""Pytest configuration and fixtures for NEO Analytics tests."""

import json
from pathlib import Path
from typing import Any
import pytest


@pytest.fixture
def sbdb_sample_response() -> dict[str, Any]:
    """Sample SBDB API response for testing."""
    return {
        "signature": {
            "version": "1.3",
            "source": "JPL SSD/CNEOS SBDB"
        },
        "count": 1,
        "fields": [
            "spkid", "full_name", "pdes", "name", "neo", "pha", "dtype",
            "orbit", "phys_par", "close_approach", "sentry", "discovery"
        ],
        "data": [{
            "spkid": "2000433",
            "full_name": "433 Eros",
            "pdes": "433",
            "name": "Eros",
            "neo": True,
            "pha": False,
            "dtype": "AST",
            "sats": 0,
            "orbit": {
                "epoch": 2459000.5,
                "epoch_cal": "2020-Jun-01 00:00:00.0000 TDB",
                "e": 0.2229,
                "a": 1.4583,
                "q": 1.1330,
                "i": 10.828,
                "om": 304.322,
                "w": 178.819,
                "ma": 114.234,
                "n": 0.5593,
                "tp": 2458985.5,
                "tp_cal": "2020-May-17 12:00:00.0000 TDB",
                "per": 643.3,
                "per_y": 1.76,
                "moid": 0.148,
                "moid_ld": 57.7,
                "class": "AMO",
                "not_valid_before": 2458000.5,
                "not_valid_after": 2460000.5
            },
            "phys_par": {
                "h": 10.8,
                "g": 0.39,
                "albedo": 0.25,
                "diam": 16.8,
                "diam_sigma": 0.5,
                "rot_per": 5.27,
                "gm": 0.000044,
                "bv": 0.88,
                "spec_b": "S",
                "spec_t": "S",
                "mass": 6.7e15,
                "density": 2.7
            },
            "close_approach": [
                {
                    "des": "433",
                    "cd": "2020-Jan-15",
                    "dist": 0.189,
                    "dist_min": 0.185,
                    "dist_max": 0.195,
                    "v_rel": 7.2,
                    "v_inf": 6.8,
                    "sigma_t": 0.1,
                    "sigma_tf": "0:00:06",
                    "body": "Earth"
                }
            ],
            "sentry": [],
            "discovery": {
                "date": "1898-Aug-13",
                "location": "Berlin",
                "site": "006",
                "who": "G. Witt",
                "ref": "1898AN....13...1W"
            }
        }]
    }


@pytest.fixture
def cad_sample_response() -> dict[str, Any]:
    """Synthetic CAD API response payload for testing (not captured from a live request)."""
    return {
        "signature": {
            "version": "1.5",
            "source": "JPL SSD/CNEOS CAD"
        },
        "count": 3,
        "fields": [
            "des", "cd", "dist", "dist_min", "dist_max",
            "v_rel", "v_inf", "t_sigma_f", "body", "h", "diameter",
            "diameter_sigma", "orbit_id", "class", "pha", "nea"
        ],
        "data": [
            {
                "des": "2023 BU",
                "cd": "2023-Jan-26 21:17",
                "dist": 0.0006,
                "dist_min": 0.0005,
                "dist_max": 0.0007,
                "v_rel": 9.3,
                "v_inf": 8.9,
                "t_sigma_f": "< 00:01",
                "body": "Earth",
                "h": 25.5,
                "diameter": 0.025,
                "diameter_sigma": 0.005,
                "orbit_id": "2023_BU",
                "class": "APO",
                "pha": "N",
                "nea": "Y"
            },
            {
                "des": "2023 BU",
                "cd": "2023-Jan-27 04:32",
                "dist": 0.0012,
                "dist_min": 0.0011,
                "dist_max": 0.0013,
                "v_rel": 9.1,
                "v_inf": 8.7,
                "t_sigma_f": "00:02",
                "body": "Earth",
                "h": 25.5,
                "diameter": 0.025,
                "diameter_sigma": 0.005,
                "orbit_id": "2023_BU",
                "class": "APO",
                "pha": "N",
                "nea": "Y"
            },
            {
                "des": "433",
                "cd": "2020-Jan-15 12:00",
                "dist": 0.189,
                "dist_min": 0.185,
                "dist_max": 0.195,
                "v_rel": 7.2,
                "v_inf": 6.8,
                "t_sigma_f": "13:02",
                "body": "Earth",
                "h": 10.8,
                "diameter": 16.8,
                "diameter_sigma": 0.5,
                "orbit_id": "433",
                "class": "AMO",
                "pha": "N",
                "nea": "Y"
            }
        ],
        "total": 3
    }


@pytest.fixture
def sbdb_error_response() -> dict[str, Any]:
    """Sample SBDB error response."""
    return {
        "signature": {"version": "1.3"},
        "error": "Object not found",
        "code": 400
    }


@pytest.fixture
def cad_error_response() -> dict[str, Any]:
    """Sample CAD error response."""
    return {
        "signature": {"version": "1.5"},
        "error": "Invalid parameter: date-min",
        "code": 400
    }


@pytest.fixture
def mock_sbdb_client(sbdb_sample_response):
    """Create a mocked SBDB client."""
    from unittest.mock import MagicMock
    from neo_api.client.sbdb_client import SBDBClient
    from neo_api.models.sbdb import SBDBResponse

    client = MagicMock(spec=SBDBClient)
    client.query.return_value = SBDBResponse.model_validate(sbdb_sample_response)
    client.get_object.return_value = SBDBResponse.model_validate(sbdb_sample_response).object
    return client


@pytest.fixture
def mock_cad_client(cad_sample_response):
    """Create a mocked CAD client."""
    from unittest.mock import MagicMock
    from neo_api.client.cad_client import CADClient
    from neo_api.models.cad import CADResponse

    client = MagicMock(spec=CADClient)
    client.query.return_value = CADResponse.model_validate(cad_sample_response)
    client.get_object_approaches.return_value = CADResponse.model_validate(cad_sample_response).close_approaches
    return client
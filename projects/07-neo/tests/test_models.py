"""Tests for NEO Analytics models."""

import json

import pytest
from neo_api.models.cad import CADRequest, CADResponse, CloseApproach
from pydantic import ValidationError

from neo_api.models.sbdb import SBDBRequest, SBDBResponse, SBDBObject, SBDBCloseApproach


@pytest.mark.offline
class TestSBDBModels:
    """Test SBDB models."""

    def test_sbdb_request_params(self):
        req = SBDBRequest(sstr="433", phys_par=True, ca=True)
        params = req.to_query_params()
        assert params["sstr"] == "433"
        assert params["phys-par"] == "1"
        assert params["ca-data"] == "1"
        assert "sentry" not in params

    def test_sbdb_request_strip_strings(self):
        req = SBDBRequest(sstr="  Apophis  ", des=" 99942 ")
        assert req.sstr == "Apophis"
        assert req.des == "99942"

    def test_sbdb_response_from_fixture(self, sbdb_sample_response):
        res = SBDBResponse.model_validate(sbdb_sample_response)
        assert res.api_version == "1.3"
        assert res.object is not None
        assert res.object.spkid == "2000433"
        assert res.object.fullname == "433 Eros"
        assert res.object.name == "Eros"
        assert res.object.neo is True
        assert res.object.pha is False
        assert res.object.orbit is not None
        assert res.object.orbit.a == 1.4583
        assert res.object.orbit.class_ == "AMO"
        assert res.object.phys_par is not None
        assert res.object.phys_par.diam == 16.8
        assert res.object.phys_par.albedo == 0.25
        assert len(res.object.close_approach) == 1
        assert res.object.close_approach[0].v_rel == 7.2

    def test_sbdb_t_sigma_f_numeric_backward_compat(self):
        ca = SBDBCloseApproach(t_sigma_f=0.1)
        assert isinstance(ca.t_sigma_f, float)
        assert ca.t_sigma_f == 0.1

    def test_sbdb_t_sigma_f_uncertainty_string(self):
        ca = SBDBCloseApproach(t_sigma_f="< 00:01")
        assert ca.t_sigma_f == "< 00:01"

    @pytest.mark.parametrize("raw", ["", "_", None])
    def test_sbdb_t_sigma_f_empty_becomes_none(self, raw):
        assert SBDBCloseApproach(t_sigma_f=raw).t_sigma_f is None

    @pytest.mark.parametrize("raw", [True, {"x": 1}, [], float("nan"), float("inf")])
    def test_sbdb_t_sigma_f_rejects_malformed(self, raw):
        with pytest.raises(ValidationError):
            SBDBCloseApproach(t_sigma_f=raw)

    def test_sbdb_t_sigma_f_serialization(self):
        numeric = SBDBCloseApproach(t_sigma_f=0.1)
        textual = SBDBCloseApproach(t_sigma_f="< 00:01")

        assert numeric.model_dump()["t_sigma_f"] == 0.1
        assert isinstance(numeric.model_dump()["t_sigma_f"], float)
        assert textual.model_dump()["t_sigma_f"] == "< 00:01"

        assert json.loads(numeric.model_dump_json())["t_sigma_f"] == 0.1
        assert json.loads(textual.model_dump_json())["t_sigma_f"] == "< 00:01"

    def test_sbdb_response_top_level_ca_data_uncertainty_string(self):
        payload = {
            "signature": {"version": "1.3"},
            "object": {"spkid": "2000433", "full_name": "433 Eros"},
            "ca_data": [
                {
                    "des": "433",
                    "cd": "2020-Jan-15",
                    "t_sigma_f": "< 00:01",
                    "body": "Earth",
                }
            ],
        }
        res = SBDBResponse.model_validate(payload)
        assert res.object is not None
        assert len(res.object.close_approach) == 1
        assert res.object.close_approach[0].t_sigma_f == "< 00:01"


@pytest.mark.offline
class TestCADModels:
    """Test CAD models."""

    def test_cad_request_params(self):
        req = CADRequest(
            body="Earth",
            date_min="now",
            date_max="+30",
            dist_max="10LD",
            pha=True,
            sort="dist",
        )
        params = req.to_query_params()
        assert params["body"] == "Earth"
        assert params["date-min"] == "now"
        assert params["date-max"] == "+30"
        assert params["dist-max"] == "10LD"
        assert params["pha"] == "1"
        assert params["sort"] == "dist"

    def test_cad_response_from_fixture(self, cad_sample_response):
        res = CADResponse.model_validate(cad_sample_response)
        assert res.api_version == "1.5"
        assert res.count == 3
        assert len(res.close_approaches) == 3

        first = res.close_approaches[0]
        assert first.des == "2023 BU"
        assert first.dist == 0.0006
        assert first.v_rel == 9.3
        assert first.body == "Earth"
        assert first.class_ == "APO"
        assert first.distance_ld is not None
        assert round(first.distance_ld, 2) == 0.23

    def test_cad_response_list_of_lists(self):
        raw = {
            "signature": {"version": "1.5"},
            "count": 1,
            "fields": ["des", "cd", "dist", "v_rel", "body"],
            "data": [
                ["99942", "2029-Apr-13 21:46", 0.00025, 7.43, "Earth"]
            ]
        }
        res = CADResponse.model_validate(raw)
        assert len(res.close_approaches) == 1
        assert res.close_approaches[0].des == "99942"
        assert res.close_approaches[0].dist == 0.00025

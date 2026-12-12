"""Tests for NEO Analytics models."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from neo_api.models.cad import CADRequest, CADResponse, CloseApproach
from neo_api.models.sbdb import SBDBOrbit, SBDBRequest, SBDBResponse


@pytest.mark.offline
class TestSBDBModels:
    """Test SBDB models."""

    def test_sbdb_orbit_class_mapping(self):
        result = SBDBOrbit.model_validate({"class": {"code": "AMO", "name": "Amor"}})

        assert result.class_ == "AMO"

    def test_sbdb_orbit_class_falls_back_to_name(self):
        result = SBDBOrbit.model_validate({"class": {"name": "Amor"}})

        assert result.class_ == "Amor"

    def test_sbdb_orbit_class_rejects_non_string_values(self):
        with pytest.raises(ValidationError, match="SBDB orbit class must be a string"):
            SBDBOrbit.model_validate({"class": 42})

    def test_sbdb_request_timestamp_is_aware_utc(self):
        timestamp = SBDBResponse().request_timestamp

        assert timestamp.tzinfo is not None
        assert timestamp.utcoffset() == timedelta(0)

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
        assert res.object.pdes == "433"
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

    def test_sbdb_ca_data_uncertainties_from_columnar_response(self):
        raw = {
            "object": {"spkid": "2000433", "pdes": "433", "name": "Eros"},
            "ca_data": {
                "fields": ["cd", "sigma_t", "sigma_tf", "body"],
                "data": [["2025-Jan-01 00:00", 12.5, "0_00:12", "Earth"]],
            },
        }

        response = SBDBResponse.model_validate(raw)

        assert response.object is not None
        approach = response.object.close_approach[0]
        assert approach.sigma_t == 12.5
        assert approach.sigma_tf == "0_00:12"
        assert approach.body == "Earth"

    def test_sbdb_ca_data_uncertainties_from_object_response(self):
        raw = {
            "object": {"spkid": "2000433", "pdes": "433", "name": "Eros"},
            "ca_data": [{"sigma_t": "2.5", "sigma_tf": "< 00:01"}],
        }

        response = SBDBResponse.model_validate(raw)

        assert response.object is not None
        approach = response.object.close_approach[0]
        assert approach.sigma_t == 2.5
        assert approach.sigma_tf == "< 00:01"


@pytest.mark.offline
class TestCADModels:
    """Test CAD models."""

    def test_cad_request_timestamp_is_aware_utc(self):
        timestamp = CADResponse().request_timestamp

        assert timestamp.tzinfo is not None
        assert timestamp.utcoffset() == timedelta(0)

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

    def test_cad_request_limit_and_pagination_params(self):
        req = CADRequest(limit=25, limit_from=51)

        assert req.to_query_params()["limit"] == "25"
        assert req.to_query_params()["limit-from"] == "51"

    @pytest.mark.parametrize("sort", ["date", "dist", "dist-min", "v-inf", "v-rel", "h", "object", "-dist"])
    def test_cad_request_accepts_documented_sort_keys(self, sort):
        assert CADRequest(sort=sort).to_query_params()["sort"] == sort

    def test_cad_request_rejects_invalid_sort_key(self):
        with pytest.raises(ValidationError, match="Unsupported CAD sort key"):
            CADRequest(sort="diameter")

    def test_cad_request_requires_limit_for_pagination(self):
        with pytest.raises(ValidationError, match="'limit' is required"):
            CADRequest(limit_from=1)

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
        assert first.t_sigma_f == "0.02"

    def test_cad_time_uncertainty_preserves_formatted_duration(self):
        approach = CloseApproach.model_validate({"t_sigma_f": "< 00:01"})
        assert approach.t_sigma_f == "< 00:01"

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

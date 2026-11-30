"""Tests for NEO Analytics models."""

import json
from datetime import timezone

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

    @pytest.mark.parametrize(
        "sort",
        ["date", "dist", "dist-min", "v-inf", "v-rel", "h", "object", "-dist"],
    )
    def test_cad_request_accepts_documented_sort_keys(self, sort):
        assert CADRequest(sort=sort).to_query_params()["sort"] == sort

    def test_cad_request_rejects_invalid_sort_key(self):
        with pytest.raises(ValidationError, match="Input should be"):
            CADRequest(sort="diameter")

    def test_cad_request_requires_limit_for_pagination(self):
        with pytest.raises(ValidationError, match="'limit' is required"):
            CADRequest(limit_from=1)

    def test_cad_time_uncertainty_preserves_formatted_duration(self):
        approach = CloseApproach.model_validate({"t_sigma_f": "< 00:01"})
        assert approach.t_sigma_f == "< 00:01"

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


@pytest.mark.offline
class TestSBDBUncertaintyFields:
    """Regression tests for documented SBDB close-approach uncertainty fields."""

    def test_sbdb_sigma_fields_remain_separate(self):
        ca = SBDBCloseApproach.model_validate(
            {"des": "433", "sigma_t": 0.1, "sigma_tf": "< 00:01"}
        )
        assert ca.sigma_t == 0.1
        assert isinstance(ca.sigma_t, float)
        assert ca.sigma_tf == "< 00:01"
        assert ca.t_sigma_f is None

    def test_ca_tunc_both_populates_both_fields(self):
        payload = {
            "signature": {"version": "1.3"},
            "object": {"spkid": "2000433", "full_name": "433 Eros"},
            "ca_data": [
                {
                    "des": "433",
                    "cd": "2020-Jan-15",
                    "sigma_t": 0.1,
                    "sigma_tf": "0:00:06",
                    "body": "Earth",
                }
            ],
        }
        res = SBDBResponse.model_validate(payload)
        assert res.object is not None
        assert len(res.object.close_approach) == 1
        approach = res.object.close_approach[0]
        assert approach.sigma_t == 0.1
        assert approach.sigma_tf == "0:00:06"
        assert approach.t_sigma_f is None

    @pytest.mark.parametrize("raw", ["", "_", None])
    def test_sbdb_sigma_fields_empty_become_none(self, raw):
        ca = SBDBCloseApproach(sigma_t=raw, sigma_tf=raw)
        assert ca.sigma_t is None
        assert ca.sigma_tf is None

    @pytest.mark.parametrize(
        "bad", [True, float("nan"), float("inf"), "not-a-number", {"x": 1}]
    )
    def test_sbdb_sigma_t_rejects_malformed(self, bad):
        with pytest.raises(ValidationError):
            SBDBCloseApproach(sigma_t=bad)

    @pytest.mark.parametrize("bad", [1, 0.1, True])
    def test_sbdb_sigma_tf_rejects_non_string(self, bad):
        with pytest.raises(ValidationError):
            SBDBCloseApproach(sigma_tf=bad)

    def test_top_level_ca_data_sigma_tf_preserved(self):
        payload = {
            "signature": {"version": "1.3"},
            "object": {"spkid": "2000433", "full_name": "433 Eros"},
            "ca_data": [
                {"des": "433", "cd": "2020-Jan-15", "sigma_tf": "13:02", "body": "Earth"}
            ],
        }
        res = SBDBResponse.model_validate(payload)
        assert res.object is not None
        assert len(res.object.close_approach) == 1
        assert res.object.close_approach[0].sigma_tf == "13:02"
        assert res.object.close_approach[0].t_sigma_f is None

    def test_ca_tunc_emitted(self):
        params = SBDBRequest(ca=True, ca_tunc="both").to_query_params()
        assert params["ca-data"] == "1"
        assert params["ca-tunc"] == "both"
        assert "ca-tunc" not in SBDBRequest().to_query_params()

    @pytest.mark.parametrize("bad", ["fmt-num", 1, True])
    def test_ca_tunc_rejects_undocumented(self, bad):
        with pytest.raises(ValidationError):
            SBDBRequest(ca_tunc=bad)

    def test_sbdb_request_timestamp_timezone_aware(self):
        res = SBDBResponse.model_validate({"signature": {"version": "1.3"}})
        assert res.request_timestamp.tzinfo is timezone.utc


@pytest.mark.offline
class TestCADOptionsRegression:
    """Regression tests for documented CAD request options and strict t_sigma_f."""

    def test_limit_emitted_server_side(self):
        assert CADRequest(limit=10).to_query_params()["limit"] == "10"

    def test_limit_omitted_when_unset(self):
        assert "limit" not in CADRequest().to_query_params()

    @pytest.mark.parametrize("bad", [0, -1])
    def test_limit_rejects_non_positive(self, bad):
        with pytest.raises(ValidationError):
            CADRequest(limit=bad)

    @pytest.mark.parametrize(
        "value",
        [
            "date", "dist", "dist-min", "v-inf", "v-rel", "h", "object",
            "-date", "-dist", "-dist-min", "-v-inf", "-v-rel", "-h", "-object",
        ],
    )
    def test_sort_accepts_documented_forms(self, value):
        req = CADRequest(sort=value)
        assert req.sort == value
        assert req.to_query_params()["sort"] == value

    def test_sort_rejects_diameter(self):
        with pytest.raises(ValidationError):
            CADRequest(sort="diameter")

    @pytest.mark.parametrize("value", ["< 00:01", "00:02", "13:02"])
    def test_t_sigma_f_formatted_strings_preserved(self, value):
        ca = CloseApproach(t_sigma_f=value)
        assert ca.t_sigma_f == value
        assert ca.model_dump()["t_sigma_f"] == value

    @pytest.mark.parametrize("empty", [None, "", "_"])
    def test_t_sigma_f_empty_becomes_none(self, empty):
        assert CloseApproach(t_sigma_f=empty).t_sigma_f is None

    @pytest.mark.parametrize("bad", [True, 0.02, 3])
    def test_cad_t_sigma_f_rejects_numeric(self, bad):
        with pytest.raises(ValidationError, match="documented formatted string"):
            CloseApproach(t_sigma_f=bad)

    @pytest.mark.parametrize("bad", [{"x": 1}, ["00:02"]])
    def test_t_sigma_f_rejects_malformed(self, bad):
        with pytest.raises(ValidationError, match="documented formatted string"):
            CloseApproach(t_sigma_f=bad)

    @pytest.mark.parametrize("bad", [0, -1])
    def test_limit_from_rejects_zero(self, bad):
        with pytest.raises(ValidationError, match="greater than or equal to 1"):
            CADRequest(limit=10, limit_from=bad)

    def test_limit_from_requires_limit(self):
        with pytest.raises(ValidationError, match="'limit' is required"):
            CADRequest(limit_from=51)
        assert CADRequest(limit=25, limit_from=51).to_query_params()["limit-from"] == "51"

    def test_empty_response_stays_empty(self):
        res = CADResponse.model_validate(
            {"signature": {"version": "1.5"}, "count": 0, "data": [], "fields": []}
        )
        assert res.close_approaches == []
        assert res.total == 0

    def test_cad_request_timestamp_timezone_aware(self):
        res = CADResponse.model_validate({"signature": {"version": "1.5"}})
        assert res.request_timestamp.tzinfo is timezone.utc

    def test_timestamps_are_utc_aware(self):
        cad = CADResponse.model_validate({"signature": {"version": "1.5"}})
        sbdb = SBDBResponse.model_validate({"signature": {"version": "1.3"}})
        assert cad.request_timestamp.tzinfo is timezone.utc
        assert sbdb.request_timestamp.tzinfo is timezone.utc

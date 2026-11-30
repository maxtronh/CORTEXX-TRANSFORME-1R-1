"""Unit tests for CAD client."""

import pytest
from unittest.mock import patch, MagicMock
import httpx
from pydantic import ValidationError

from neo_api.client.cad_client import CADClient
from neo_api.client.exceptions import NEOAPIHTTPError
from neo_api.models.cad import CADResponse, CADRequest


@pytest.mark.offline
class TestCADClient:
    """Test CAD client operations."""

    def test_query_success(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        req = CADRequest(dist_max="10LD")
        with patch.object(client._client, "request", return_value=mock_response):
            res = client.query(req)
            assert isinstance(res, CADResponse)
            assert res.count == 3
            assert len(res.close_approaches) == 3

    def test_query_sends_limit_parameter(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            client.query(CADRequest(limit=5))

        _, kwargs = mock_req.call_args
        assert kwargs["params"]["limit"] == "5"

    def test_query_validates_raw_dict_sort_before_request(self):
        client = CADClient()

        with patch.object(client._client, "request") as mock_req:
            with pytest.raises(ValidationError, match="Input should be"):
                client.query({"sort": "not-a-field"})

        mock_req.assert_not_called()

    def test_query_normalizes_alias_keys(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            client.query({"limit_from": 51, "limit": 25})

        _, kwargs = mock_req.call_args
        assert kwargs["params"]["limit-from"] == "51"
        assert kwargs["params"]["limit"] == "25"
        assert "limit_from" not in kwargs["params"]

    def test_query_drops_unknown_keys(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            client.query({"foo": "bar", "limit": 5})

        _, kwargs = mock_req.call_args
        assert "foo" not in kwargs["params"]
        assert kwargs["params"]["limit"] == "5"

    def test_get_earth_approaches(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            res = client.get_earth_approaches(date_min="now", date_max="+30", dist_max="5LD")
            assert len(res.close_approaches) == 3
            mock_req.assert_called_once()
            _, kwargs = mock_req.call_args
            assert kwargs["params"]["body"] == "Earth"
            assert kwargs["params"]["dist-max"] == "5LD"

    def test_get_object_approaches(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            res = client.get_object_approaches("433", date_min="2020-01-01", dist_max="0.3")
            mock_req.assert_called_once()
            _, kwargs = mock_req.call_args
            assert kwargs["params"]["des"] == "433"
            assert kwargs["params"]["dist-max"] == "0.3"

    def test_get_pha_approaches(self, cad_sample_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = cad_sample_response
        mock_response.text = "{}"

        with patch.object(client._client, "request", return_value=mock_response) as mock_req:
            res = client.get_pha_approaches(date_min="now", dist_max="0.05")
            mock_req.assert_called_once()
            _, kwargs = mock_req.call_args
            assert kwargs["params"]["pha"] == "1"

    def test_cad_400_error(self, cad_error_response):
        client = CADClient()
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 400
        mock_response.json.return_value = cad_error_response
        mock_response.text = "Invalid parameter"

        with patch.object(client._client, "request", return_value=mock_response):
            with pytest.raises(NEOAPIHTTPError) as exc_info:
                client.query(CADRequest())
            assert exc_info.value.status_code == 400

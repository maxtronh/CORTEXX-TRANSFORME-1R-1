"""Tests for NEO Analytics CLI commands."""

import pytest
from unittest.mock import patch, MagicMock
from typer.testing import CliRunner

from neo_api.cli.main import app
from neo_api.models.sbdb import SBDBResponse
from neo_api.models.cad import CADResponse

runner = CliRunner()


@pytest.mark.offline
class TestCLI:
    """Test CLI commands."""

    def test_cli_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "NEO Analytics" in result.stdout
        assert "sbdb" in result.stdout
        assert "cad" in result.stdout

    def test_sbdb_help(self):
        result = runner.invoke(app, ["sbdb", "--help"])
        assert result.exit_code == 0
        assert "--des" in result.stdout
        assert "--name" in result.stdout

    def test_sbdb_missing_args(self):
        result = runner.invoke(app, ["sbdb"])
        assert result.exit_code != 0
        assert "Error" in result.stdout

    def test_sbdb_query_success(self, sbdb_sample_response):
        parsed = SBDBResponse.model_validate(sbdb_sample_response)
        with patch("neo_api.cli.main.SBDBClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.query.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["sbdb", "--des", "433"])
            assert result.exit_code == 0
            assert "433 Eros" in result.stdout

    def test_cad_earth_query(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.get_earth_approaches.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad-earth", "--dist-max", "10LD"])
            assert result.exit_code == 0
            assert "2023 BU" in result.stdout

    def test_cad_object_query(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.get_object_approaches.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad-object", "433"])
            assert result.exit_code == 0
            assert "Close Approaches for 433" in result.stdout


@pytest.mark.offline
class TestCLILimitAndSort:
    """Regression tests for server-side --limit and validated --sort."""

    def _mock_cad_client(self, parsed):
        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.query.return_value = parsed
        mock_client.get_earth_approaches.return_value = parsed
        mock_client.get_object_approaches.return_value = parsed
        return patch("neo_api.cli.main.CADClient", return_value=mock_client), mock_client

    def test_explicit_limit_sent_server_side(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad", "--limit", "5"])
        assert result.exit_code == 0
        req = mock_client.query.call_args.args[0]
        assert req.to_query_params()["limit"] == "5"

    def test_default_limit_not_sent(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad"])
        assert result.exit_code == 0
        req = mock_client.query.call_args.args[0]
        assert "limit" not in req.to_query_params()

    @pytest.mark.parametrize(
        ("command", "method"),
        [
            (["cad-earth"], "get_earth_approaches"),
            (["cad-object", "433"], "get_object_approaches"),
        ],
    )
    def test_explicit_limit_sent_to_convenience_calls(self, cad_sample_response, command, method):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, [*command, "--limit", "5"])
        assert result.exit_code == 0
        _, kwargs = getattr(mock_client, method).call_args
        assert kwargs["limit"] == 5

    def test_valid_sort_passed_to_request(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad", "--sort", "dist-min"])
        assert result.exit_code == 0
        req = mock_client.query.call_args.args[0]
        assert req.sort == "dist-min"

    def test_invalid_sort_rejected(self):
        result = runner.invoke(app, ["cad", "--sort", "diameter"])
        assert result.exit_code != 0

    def test_cad_query_forwards_limit_and_sort(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad", "--limit", "3", "--sort=-dist"])
        assert result.exit_code == 0
        request = mock_client.query.call_args.args[0]
        assert request.to_query_params()["limit"] == "3"
        assert request.to_query_params()["sort"] == "-dist"

    def test_cad_query_rejects_invalid_sort(self):
        result = runner.invoke(app, ["cad", "--sort", "not-a-sort-key"])
        assert result.exit_code != 0
        assert "Invalid value for '--sort'" in result.output

    def test_json_output_not_truncated_by_default(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad", "--json"])
        assert result.exit_code == 0
        request = mock_client.query.call_args.args[0]
        assert "limit" not in request.to_query_params()

    def test_limit_from_forwarded(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad", "--limit", "25", "--limit-from", "51"])
        assert result.exit_code == 0
        params = mock_client.query.call_args.args[0].to_query_params()
        assert params["limit"] == "25"
        assert params["limit-from"] == "51"

    def test_limit_from_without_limit_rejected_before_request(self):
        with patch("neo_api.cli.main.CADClient") as MockClient:
            result = runner.invoke(app, ["cad", "--limit-from", "51"])
        assert result.exit_code != 0
        assert "'limit' is required" in result.output
        MockClient.assert_not_called()

    @pytest.mark.parametrize("bad_limit", ["0", "-1"])
    def test_cad_earth_rejects_nonpositive_limit(self, bad_limit):
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.get_earth_approaches.return_value = None
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad-earth", "--limit", bad_limit])
        assert result.exit_code != 0
        MockClient.assert_not_called()
        assert mock_inst.get_earth_approaches.call_count == 0

    @pytest.mark.parametrize("bad_limit", ["0", "-1"])
    def test_cad_object_rejects_nonpositive_limit(self, bad_limit):
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.get_object_approaches.return_value = None
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad-object", "433", "--limit", bad_limit])
        assert result.exit_code != 0
        MockClient.assert_not_called()
        assert mock_inst.get_object_approaches.call_count == 0

    def test_cad_earth_valid_limit_forwarded(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad-earth", "--limit", "3"])
        assert result.exit_code == 0
        _, kwargs = mock_client.get_earth_approaches.call_args
        assert kwargs["limit"] == 3

    def test_cad_object_valid_limit_forwarded(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        patcher, mock_client = self._mock_cad_client(parsed)
        with patcher:
            result = runner.invoke(app, ["cad-object", "433", "--limit", "3"])
        assert result.exit_code == 0
        _, kwargs = mock_client.get_object_approaches.call_args
        assert kwargs["limit"] == 3

"""Tests for NEO Analytics CLI commands."""

from unittest.mock import MagicMock, patch

from click.termui import unstyle

import pytest
from typer.testing import CliRunner

from neo_api.cli.main import app
from neo_api.models.cad import CADResponse
from neo_api.models.sbdb import SBDBResponse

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
        plain_output = unstyle(result.stdout)
        assert "--des" in plain_output
        assert "--name" in plain_output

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

            result = runner.invoke(app, ["cad-earth", "--dist-max", "10LD", "--limit", "3"])
            assert result.exit_code == 0
            assert "2023 BU" in result.stdout
            assert mock_inst.get_earth_approaches.call_args.kwargs["limit"] == 3

    def test_cad_object_query(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.get_object_approaches.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad-object", "433", "--limit", "3"])
            assert result.exit_code == 0
            assert "Close Approaches for 433" in result.stdout
            assert mock_inst.get_object_approaches.call_args.kwargs["limit"] == 3

    def test_cad_query_forwards_limit_and_sort(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.query.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad", "--limit", "3", "--sort=-dist"])

        assert result.exit_code == 0
        request = mock_inst.query.call_args.args[0]
        assert request.to_query_params()["limit"] == "3"
        assert request.to_query_params()["sort"] == "-dist"

    def test_cad_query_forwards_pagination_offset(self, cad_sample_response):
        parsed = CADResponse.model_validate(cad_sample_response)
        with patch("neo_api.cli.main.CADClient") as MockClient:
            mock_inst = MagicMock()
            mock_inst.__enter__.return_value = mock_inst
            mock_inst.query.return_value = parsed
            MockClient.return_value = mock_inst

            result = runner.invoke(app, ["cad", "--limit", "25", "--limit-from", "26"])

        assert result.exit_code == 0
        request = mock_inst.query.call_args.args[0]
        assert request.to_query_params()["limit"] == "25"
        assert request.to_query_params()["limit-from"] == "26"

    def test_cad_query_rejects_zero_pagination_offset(self):
        result = runner.invoke(app, ["cad", "--limit", "25", "--limit-from", "0"])
        assert result.exit_code != 0

    def test_cad_query_rejects_invalid_sort(self):
        result = runner.invoke(app, ["cad", "--sort", "not-a-sort-key"])
        assert result.exit_code != 0
        assert "Unsupported CAD sort key" in result.output

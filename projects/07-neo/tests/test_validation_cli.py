"""Offline tests for the validation command-line entry point."""
import pandas as pd
import pytest

from neo_api.ml.features import FEATURE_COLUMNS
from neo_api.ml.validation_cli import main


@pytest.mark.offline
def test_validation_cli_writes_report_and_returns_success(tmp_path, monkeypatch, capsys):
    row = {column: 1.0 for column in FEATURE_COLUMNS}
    row.update({"spkid": "2000433", "orbit_class": "Amor"})
    source = tmp_path / "dataset.csv"
    pd.DataFrame([row]).to_csv(source, index=False)
    report = tmp_path / "quality.json"
    monkeypatch.setattr("sys.argv", ["neo-validate-jpl-dataset", "--input", str(source), "--output", str(report)])
    main()
    assert '"status": "passed_with_warnings"' in capsys.readouterr().out
    assert report.exists()


@pytest.mark.offline
def test_validation_cli_exits_nonzero_for_duplicate_ids(tmp_path, monkeypatch):
    row = {column: 1.0 for column in FEATURE_COLUMNS}
    row.update({"spkid": "2000433", "orbit_class": "Amor"})
    source = tmp_path / "dataset.csv"
    pd.DataFrame([row, row]).to_csv(source, index=False)
    monkeypatch.setattr("sys.argv", ["neo-validate-jpl-dataset", "--input", str(source)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1

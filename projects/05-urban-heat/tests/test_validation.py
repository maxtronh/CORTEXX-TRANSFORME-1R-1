from __future__ import annotations

from urban_heat_intelligence.connectors import load_nagpur_pilot_fixture
from urban_heat_intelligence.preprocessing import preprocess_scenes
from urban_heat_intelligence.validation import validate_lst_against_stations


def test_validation_with_matched_stations() -> None:
    _, _, scenes, stations = load_nagpur_pilot_fixture()
    screened, _ = preprocess_scenes(scenes)
    report = validate_lst_against_stations(screened, stations)

    assert report.quality_gate_passed is True
    assert report.matched_pairs == 6
    assert report.mean_skin_minus_air_bias_c is not None
    # Daytime skin LST exceeds 2 m air temp in urban/suburban settings
    assert report.mean_skin_minus_air_bias_c > 3.0


def test_validation_without_stations_fails_gate_explicitly() -> None:
    _, _, scenes, _ = load_nagpur_pilot_fixture()
    screened, _ = preprocess_scenes(scenes)
    report = validate_lst_against_stations(screened, None)

    assert report.quality_gate_passed is False
    assert report.matched_pairs == 0
    assert any("not be interpreted as 2 m air temperature" in n for n in report.gate_notes)

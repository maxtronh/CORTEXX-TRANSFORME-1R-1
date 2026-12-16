from __future__ import annotations

from urban_heat_intelligence.connectors import load_nagpur_pilot_fixture
from urban_heat_intelligence.models import (
    estimate_cooling_counterfactual,
    fit_and_evaluate_downscaler,
    rank_persistent_hotspots,
)
from urban_heat_intelligence.preprocessing import preprocess_scenes
from urban_heat_intelligence.schemas import CoolingScenarioRequest


def test_hotspot_ranking_and_clustering() -> None:
    _, _, scenes, _ = load_nagpur_pilot_fixture()
    screened, _ = preprocess_scenes(scenes)
    cells, clusters = rank_persistent_hotspots(screened, uhi_threshold_c=2.5)

    assert len(cells) == 63  # 64 grid cells minus 1 permanent water cell
    assert len(clusters) >= 1
    top_cluster = clusters[0]
    assert top_cluster.priority_rank == 1
    assert top_cluster.mean_uhi_delta_c > 4.5
    assert top_cluster.mean_persistence_ratio == 1.0


def test_spatial_block_downscaling_improves_over_coarse_modis() -> None:
    _, _, scenes, _ = load_nagpur_pilot_fixture()
    screened, _ = preprocess_scenes(scenes)
    diag = fit_and_evaluate_downscaler(screened)

    assert diag.train_samples > 0
    assert diag.holdout_samples > 0
    assert diag.holdout_rmse_c < diag.baseline_coarse_rmse_c
    assert diag.skill_improvement_pct > 20.0


def test_cooling_counterfactual_reduces_surface_lst() -> None:
    _, _, scenes, _ = load_nagpur_pilot_fixture()
    screened, _ = preprocess_scenes(scenes)
    cells, _ = rank_persistent_hotspots(screened, uhi_threshold_c=2.5)
    diag = fit_and_evaluate_downscaler(screened)
    cf = estimate_cooling_counterfactual(
        cells,
        diag,
        CoolingScenarioRequest(ndvi_increase=0.20, ndbi_decrease=0.15),
    )
    assert cf.mean_cooling_delta_c < 0.0
    assert cf.counterfactual_mean_lst_c < cf.baseline_mean_lst_c
    assert "2 m air-temperature" in cf.scientific_caveat

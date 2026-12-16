from __future__ import annotations

from collections import Counter, defaultdict, deque
import math
import statistics

from .schemas import (
    CellHotspotSummary,
    CoolingCounterfactualSummary,
    CoolingScenarioRequest,
    DownscalingDiagnostics,
    HotspotClusterSummary,
    ScreenedPixelMetrics,
)


def rank_persistent_hotspots(
    screened_pixels: list[ScreenedPixelMetrics],
    uhi_threshold_c: float = 2.5,
    persistence_cutoff: float = 0.5,
) -> tuple[list[CellHotspotSummary], list[HotspotClusterSummary]]:
    """Aggregate multi-date UHI anomalies per cell and group persistent hotspots into spatial clusters."""
    by_cell: dict[str, list[ScreenedPixelMetrics]] = defaultdict(list)
    for item in screened_pixels:
        by_cell[item.cell_id].append(item)

    cell_summaries: list[CellHotspotSummary] = []
    for cell_id, records in by_cell.items():
        first = records[0]
        valid_scenes = len(records)
        hotspot_scenes = sum(1 for r in records if r.uhi_delta_c >= uhi_threshold_c and r.zone != "rural_buffer")
        persistence_ratio = hotspot_scenes / valid_scenes
        mean_lst = statistics.mean(r.lst_c for r in records)
        max_lst = max(r.lst_c for r in records)
        mean_uhi = statistics.mean(r.uhi_delta_c for r in records)
        mean_ndvi = statistics.mean(r.ndvi for r in records)
        mean_ndbi = statistics.mean(r.ndbi for r in records)
        hotspot_score = max(0.0, mean_uhi) * (0.5 + 0.5 * persistence_ratio)
        is_persistent = first.zone != "rural_buffer" and persistence_ratio >= persistence_cutoff and mean_uhi >= uhi_threshold_c

        cell_summaries.append(
            CellHotspotSummary(
                cell_id=cell_id,
                row=first.row,
                col=first.col,
                lat=first.lat,
                lon=first.lon,
                zone=first.zone,
                neighborhood=first.neighborhood,
                valid_scenes=valid_scenes,
                hotspot_scenes=hotspot_scenes,
                persistence_ratio=round(persistence_ratio, 3),
                mean_lst_c=round(mean_lst, 3),
                max_lst_c=round(max_lst, 3),
                mean_uhi_delta_c=round(mean_uhi, 3),
                mean_ndvi=round(mean_ndvi, 4),
                mean_ndbi=round(mean_ndbi, 4),
                hotspot_score=round(hotspot_score, 3),
                is_persistent_hotspot=is_persistent,
            )
        )

    hotspot_by_coord: dict[tuple[int, int], CellHotspotSummary] = {
        (c.row, c.col): c for c in cell_summaries if c.is_persistent_hotspot
    }
    visited: set[tuple[int, int]] = set()
    raw_clusters: list[list[CellHotspotSummary]] = []

    for coord in sorted(hotspot_by_coord.keys()):
        if coord in visited:
            continue
        queue: deque[tuple[int, int]] = deque([coord])
        visited.add(coord)
        component: list[CellHotspotSummary] = []
        while queue:
            r, c = queue.popleft()
            component.append(hotspot_by_coord[(r, c)])
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nxt = (r + dr, c + dc)
                    current_cell = hotspot_by_coord[(r, c)]
                    neighbor_cell = hotspot_by_coord.get(nxt)
                    if (
                        neighbor_cell is not None
                        and nxt not in visited
                        and neighbor_cell.neighborhood == current_cell.neighborhood
                    ):
                        visited.add(nxt)
                        queue.append(nxt)
        raw_clusters.append(component)

    raw_clusters.sort(
        key=lambda comp: (statistics.mean(c.mean_uhi_delta_c for c in comp), len(comp)),
        reverse=True,
    )

    cluster_summaries: list[HotspotClusterSummary] = []
    for idx, comp in enumerate(raw_clusters, start=1):
        for cell in comp:
            cell.cluster_id = idx
        primary_neighborhood = Counter(c.neighborhood for c in comp).most_common(1)[0][0]
        cluster_summaries.append(
            HotspotClusterSummary(
                cluster_id=idx,
                cell_count=len(comp),
                primary_neighborhood=primary_neighborhood,
                centroid_lat=round(statistics.mean(c.lat for c in comp), 5),
                centroid_lon=round(statistics.mean(c.lon for c in comp), 5),
                mean_lst_c=round(statistics.mean(c.mean_lst_c for c in comp), 3),
                mean_uhi_delta_c=round(statistics.mean(c.mean_uhi_delta_c for c in comp), 3),
                mean_persistence_ratio=round(statistics.mean(c.persistence_ratio for c in comp), 3),
                mean_ndvi=round(statistics.mean(c.mean_ndvi for c in comp), 4),
                mean_ndbi=round(statistics.mean(c.mean_ndbi for c in comp), 4),
                priority_rank=idx,
            )
        )

    return cell_summaries, cluster_summaries

def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot_row] = aug[pivot_row], aug[col]
        pivot = aug[col][col]
        if abs(pivot) < 1e-12:
            continue
        for j in range(col, n + 1):
            aug[col][j] /= pivot
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                factor = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def _fit_ridge_regression(
    features: list[list[float]],
    targets: list[float],
    alpha: float = 1.0,
) -> tuple[float, list[float]]:
    """Fit y = b0 + sum(bj * xj) with L2 penalty on slope weights (intercept unpenalized)."""
    p = len(features[0])
    dim = p + 1
    xtx = [[0.0] * dim for _ in range(dim)]
    xty = [0.0] * dim

    for x_row, y_val in zip(features, targets):
        row = [1.0] + x_row
        for i in range(dim):
            xty[i] += row[i] * y_val
            for j in range(dim):
                xtx[i][j] += row[i] * row[j]

    for j in range(1, dim):
        xtx[j][j] += alpha

    weights = _solve_linear_system(xtx, xty)
    return weights[0], weights[1:]


def fit_and_evaluate_downscaler(
    screened_pixels: list[ScreenedPixelMetrics],
    alpha: float = 1.0,
) -> DownscalingDiagnostics:
    """Train 1 km MODIS -> 30 m Landsat LST Ridge downscaler with spatial-block holdout validation."""
    usable = [p for p in screened_pixels if p.modis_lst_c is not None]
    if len(usable) < 8:
        raise ValueError("Insufficient paired MODIS/Landsat observations for thermal downscaling.")

    cols = sorted(set(p.col for p in usable))
    split_col = cols[max(1, int(len(cols) * 0.7))] if len(cols) > 1 else cols[0]
    train = [p for p in usable if p.col < split_col]
    holdout = [p for p in usable if p.col >= split_col]
    if len(train) < 4 or len(holdout) < 2:
        midpoint = max(4, int(len(usable) * 0.75))
        train = usable[:midpoint]
        holdout = usable[midpoint:]

    x_train = [[p.modis_lst_c, p.ndvi, p.ndbi] for p in train]  # type: ignore[list-item]
    y_train = [p.lst_c for p in train]
    intercept, betas = _fit_ridge_regression(x_train, y_train, alpha=alpha)

    sq_errors: list[float] = []
    abs_errors: list[float] = []
    coarse_sq_errors: list[float] = []

    for p in holdout:
        assert p.modis_lst_c is not None
        pred = intercept + betas[0] * p.modis_lst_c + betas[1] * p.ndvi + betas[2] * p.ndbi
        err = pred - p.lst_c
        sq_errors.append(err * err)
        abs_errors.append(abs(err))
        coarse_err = p.modis_lst_c - p.lst_c
        coarse_sq_errors.append(coarse_err * coarse_err)

    rmse = math.sqrt(statistics.mean(sq_errors))
    mae = statistics.mean(abs_errors)
    coarse_rmse = math.sqrt(statistics.mean(coarse_sq_errors))
    improvement = ((coarse_rmse - rmse) / coarse_rmse * 100.0) if coarse_rmse > 1e-9 else 0.0

    return DownscalingDiagnostics(
        model_type=f"RidgeRegression(alpha={alpha})",
        coefficients={
            "modis_lst_c": round(betas[0], 4),
            "ndvi": round(betas[1], 4),
            "ndbi": round(betas[2], 4),
        },
        intercept=round(intercept, 4),
        train_samples=len(train),
        holdout_samples=len(holdout),
        holdout_split_rule=f"Spatial eastern block holdout (col >= {split_col})",
        holdout_rmse_c=round(rmse, 3),
        holdout_mae_c=round(mae, 3),
        baseline_coarse_rmse_c=round(coarse_rmse, 3),
        skill_improvement_pct=round(improvement, 2),
    )


def estimate_cooling_counterfactual(
    cell_summaries: list[CellHotspotSummary],
    downscaling: DownscalingDiagnostics,
    scenario: CoolingScenarioRequest,
) -> CoolingCounterfactualSummary:
    """Estimate surface cooling under tree-canopy greening (+NDVI) and cool-roof (-NDBI) scenarios."""
    beta_ndvi = min(-2.5, downscaling.coefficients.get("ndvi", -6.5))
    beta_ndbi = max(2.0, downscaling.coefficients.get("ndbi", 5.5))

    target_cells = [c for c in cell_summaries if c.zone in scenario.target_zones]
    if not target_cells:
        target_cells = cell_summaries

    baseline_temps: list[float] = []
    counterfactual_temps: list[float] = []
    deltas: list[float] = []

    for cell in target_cells:
        eff_ndvi_gain = min(scenario.ndvi_increase, max(0.0, 0.90 - cell.mean_ndvi))
        eff_ndbi_drop = min(scenario.ndbi_decrease, max(0.0, cell.mean_ndbi - (-0.50)))
        delta_lst = beta_ndvi * eff_ndvi_gain - beta_ndbi * eff_ndbi_drop
        cf_temp = cell.mean_lst_c + delta_lst
        baseline_temps.append(cell.mean_lst_c)
        counterfactual_temps.append(cf_temp)
        deltas.append(delta_lst)

    mean_base = statistics.mean(baseline_temps)
    mean_cf = statistics.mean(counterfactual_temps)
    mean_delta = statistics.mean(deltas)
    max_cooling = abs(min(deltas)) if deltas else 0.0
    uncertainty = round(max(0.45, downscaling.holdout_rmse_c * 0.85), 3)

    return CoolingCounterfactualSummary(
        scenario=scenario,
        affected_cells=len(target_cells),
        baseline_mean_lst_c=round(mean_base, 3),
        counterfactual_mean_lst_c=round(mean_cf, 3),
        mean_cooling_delta_c=round(mean_delta, 3),
        max_cell_cooling_c=round(max_cooling, 3),
        uncertainty_plus_minus_c=uncertainty,
        scientific_caveat=(
            "Model-estimated skin LST sensitivity from empirical NDVI/NDBI slopes; "
            "not a coupled 3D canopy energy-balance model or 2 m air-temperature guarantee."
        ),
    )

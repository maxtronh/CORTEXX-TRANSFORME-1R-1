const thresholdInput = document.getElementById("uhiThreshold");
const ndviInput = document.getElementById("ndviIncrease");
const ndbiInput = document.getElementById("ndbiDecrease");
const runBtn = document.getElementById("runAnalysisBtn");

thresholdInput.addEventListener("input", () => {
  document.getElementById("threshVal").textContent = parseFloat(thresholdInput.value).toFixed(1);
});
ndviInput.addEventListener("input", () => {
  document.getElementById("ndviVal").textContent = parseFloat(ndviInput.value).toFixed(2);
});
ndbiInput.addEventListener("input", () => {
  document.getElementById("ndbiVal").textContent = parseFloat(ndbiInput.value).toFixed(2);
});

function uhiColor(delta) {
  if (delta <= 0) return "#7dd3fc";
  if (delta < 1.5) return "#bae6fd";
  if (delta < 2.5) return "#fde047";
  if (delta < 4.0) return "#fb923c";
  return "#f87171";
}

async function loadDashboard() {
  const params = new URLSearchParams({
    uhi_threshold_c: thresholdInput.value,
    ndvi_increase: ndviInput.value,
    ndbi_decrease: ndbiInput.value,
  });
  const res = await fetch(`/api/demo/nagpur?${params.toString()}`);
  const data = await res.json();

  document.getElementById("dataModePill").textContent = `Mode: ${data.provenance.data_mode}`;
  document.getElementById("exportCsvBtn").href = `/api/runs/${data.run_id}/export.csv`;
  document.getElementById("exportGeojsonBtn").href = `/api/runs/${data.run_id}/export.geojson`;

  const m = data.summary_metrics;
  const kpis = [
    { label: "Urban Core Skin LST", value: `${m.mean_urban_core_lst_c ?? "N/A"} °C`, sub: "Radiative surface temp" },
    { label: "Rural Buffer Skin LST", value: `${m.mean_rural_buffer_lst_c ?? "N/A"} °C`, sub: "Vegetated baseline" },
    { label: "Mean SUHI Intensity (ΔT)", value: `+${m.mean_suhi_intensity_c ?? "N/A"} °C`, sub: "Urban minus rural skin LST" },
    { label: "Persistent Hotspots", value: `${m.persistent_hotspot_cells} / ${m.total_cells}`, sub: `${m.hotspot_clusters} spatial clusters` },
    { label: "Downscaling Holdout RMSE", value: `${m.downscaling_holdout_rmse_c} °C`, sub: "1 km → 30 m spatial block" },
  ];
  document.getElementById("kpiGrid").innerHTML = kpis
    .map(
      (k) => `
      <div class="kpi-card">
        <div class="kpi-label">${k.label}</div>
        <div class="kpi-value">${k.value}</div>
        <div class="kpi-sub">${k.sub}</div>
      </div>`
    )
    .join("");

  // Render 8x8 spatial grid
  const sortedCells = [...data.cell_summaries].sort((a, b) => a.row - b.row || a.col - b.col);
  document.getElementById("heatGrid").innerHTML = sortedCells
    .map(
      (c) => `
      <div class="heat-cell ${c.is_persistent_hotspot ? "hotspot" : ""}"
           style="background:${uhiColor(c.mean_uhi_delta_c)}"
           title="${c.cell_id} (${c.neighborhood}) | Zone: ${c.zone} | Mean LST: ${c.mean_lst_c}°C | ΔT: ${c.mean_uhi_delta_c}°C">
        <span>${c.mean_lst_c.toFixed(1)}°</span>
        <span>${c.mean_uhi_delta_c >= 0 ? "+" : ""}${c.mean_uhi_delta_c.toFixed(1)}</span>
      </div>`
    )
    .join("");

  const cf = data.cooling_counterfactual;
  document.getElementById("counterfactualBox").innerHTML = `
    <div class="diag-row"><span>Affected Urban/Suburban Cells</span><strong>${cf.affected_cells}</strong></div>
    <div class="diag-row"><span>Baseline Mean Skin LST</span><strong>${cf.baseline_mean_lst_c} °C</strong></div>
    <div class="diag-row"><span>Counterfactual Mean Skin LST</span><strong>${cf.counterfactual_mean_lst_c} °C</strong></div>
    <div class="diag-row"><span>Estimated Mean Cooling (ΔLST)</span><strong>${cf.mean_cooling_delta_c} ± ${cf.uncertainty_plus_minus_c} °C</strong></div>
    <div class="diag-row"><span>Peak Cell Cooling</span><strong>-${cf.max_cell_cooling_c} °C</strong></div>
  `;

  const ds = data.downscaling;
  document.getElementById("downscalingBox").innerHTML = `
    <div class="diag-row"><span>Holdout Split</span><strong>${ds.holdout_split_rule}</strong></div>
    <div class="diag-row"><span>Coarse 1 km Baseline RMSE</span><strong>${ds.baseline_coarse_rmse_c} °C</strong></div>
    <div class="diag-row"><span>Downscaled 30 m Holdout RMSE</span><strong>${ds.holdout_rmse_c} °C (${ds.skill_improvement_pct}% gain)</strong></div>
    <div class="diag-row"><span>Slopes (MODIS / NDVI / NDBI)</span><strong>${ds.coefficients.modis_lst_c} / ${ds.coefficients.ndvi} / ${ds.coefficients.ndbi}</strong></div>
  `;

  document.getElementById("clustersTableBody").innerHTML = data.hotspot_clusters
    .map(
      (cl) => `
      <tr>
        <td>#${cl.priority_rank}</td>
        <td>${cl.primary_neighborhood}</td>
        <td>${cl.cell_count}</td>
        <td>${cl.mean_lst_c} °C</td>
        <td>+${cl.mean_uhi_delta_c} °C</td>
        <td>${Math.round(cl.mean_persistence_ratio * 100)}%</td>
      </tr>`
    )
    .join("");

  const val = data.validation;
  document.getElementById("validationSummary").textContent = val.gate_notes.join(" ");
  document.getElementById("validationTableBody").innerHTML = val.comparisons
    .map(
      (row) => `
      <tr>
        <td>${row.station_name}</td>
        <td>${row.acquisition_date}</td>
        <td>${row.satellite_skin_lst_c} °C</td>
        <td>${row.station_air_temp_2m_c} °C</td>
        <td>${row.skin_minus_air_diff_c >= 0 ? "+" : ""}${row.skin_minus_air_diff_c} °C</td>
      </tr>`
    )
    .join("");
}

runBtn.addEventListener("click", loadDashboard);
loadDashboard();

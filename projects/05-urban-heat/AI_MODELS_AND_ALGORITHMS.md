# AI Models and Algorithms — 05 Urban Heat Intelligence AI

## 1. Multi-Summer Hotspot Persistence & Connected-Component Clustering
- **Persistence Score:** For each grid cell $i$ across $T_i$ valid clear-sky summer acquisitions, let $I_{i,t} = \mathbb{I}(\Delta T_{\text{UHI}, i, t} \ge \tau_{\text{UHI}})$. Persistence ratio is $P_i = \frac{1}{T_i}\sum_{t=1}^{T_i} I_{i,t}$, and composite hotspot score combines persistence frequency with mean anomaly intensity.
- **Spatial Clustering:** 8-connected grid neighborhood clustering groups adjacent persistent hotspot cells ($P_i \ge 0.5$) into interpretable neighborhood priority zones.

## 2. Ridge Regression Thermal Downscaling (`1 km -> 30 m`)
- **Formulation:** Models fine-scale surface temperature as a linear function of coarse MODIS background temperature and fine-scale land-cover indices:
  $$\hat{T}_{30\text{m}}(x) = \beta_0 + \beta_1 T_{\text{MODIS}, 1\text{km}}(x) + \beta_2 \text{NDVI}_{30\text{m}}(x) + \beta_3 \text{NDBI}_{30\text{m}}(x)$$
  fitted via $L_2$-regularized normal equations $(\mathbf{X}^\top \mathbf{X} + \lambda \mathbf{I})^{-1} \mathbf{X}^\top \mathbf{y}$ with zero external C-extension dependencies.
- **Validation:** Evaluated on a strict spatial-block holdout (e.g., eastern longitude holdout) so spatial autocorrelation does not inflate $R^2$ or deflate RMSE.

## 3. Cooling Intervention Counterfactual Estimator
- **Formulation:** Given user-requested intervention deltas $\Delta \text{NDVI} \ge 0$ (tree canopy expansion) and $\Delta \text{NDBI} \le 0$ (cool-roof / high-albedo conversion) within target urban zones:
  $$\Delta \hat{T}_{\text{cool}}(x) = \hat{\beta}_2 \cdot \Delta \text{NDVI}(x) + \hat{\beta}_3 \cdot \Delta \text{NDBI}(x)$$
  constrained so physical bounds ($\text{NDVI} \le 0.95$, $\text{NDBI} \ge -0.60$) are respected and reported with $\pm 1\sigma$ residual uncertainty intervals.
- **Caveat:** Counterfactual estimates represent statistical surface-temperature sensitivity, not coupled 3D urban canopy energy-balance simulations.

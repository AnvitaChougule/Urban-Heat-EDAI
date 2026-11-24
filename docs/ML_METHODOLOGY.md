# Machine Learning & Biophysical Methodology

> **Current model: EDAI v6 (section 0).** Sections 1–5 describe the earlier CatBoost pipeline, which the app keeps
> for comparison only (Prediction Engine "legacy", SHAP pages).

## 0. EDAI v6 physics-informed model (current)

**Prediction.** For a cell on a Landsat date:

$$\text{LST} = \underbrace{L_d}_{\text{date level}} + \underbrace{\left(T_{s,\text{phys}} - \overline{T_{s,\text{phys}}}^{\,d}\right)}_{\text{energy-balance anomaly}} + \underbrace{\Delta T_s}_{\text{monotone XGBoost residual}}$$

- $T_{s,\text{phys}} = T_a + \dfrac{(1-EF)\,R_n^*}{4\varepsilon\sigma T_a^3 + \rho c_p / r_a}$, with
  $R_n^* = (1-\alpha)S_\downarrow + \varepsilon L_\downarrow - \varepsilon\sigma T_a^4$,
  $EF = e_{tree}\,f_{tree} + e_{grass}\,f_{grass} + e_{water}\,f_{water}$,
  $r_a = a\,(1 + b\,(H/W + \lambda_f)) / u$ (ERA5-Land weather at the overpass hour).
- Fitted on within-date differences: $e_{tree} \approx 1.0$, $e_{grass} \approx 0$, $e_{water} \approx 1.0$,
  $a = 20.5$, $b \approx 0$ (several coefficients sit at their bounds — see Model Validation).
- $L_d$: the measured city mean when Landsat saw the date; for unseen dates (e.g. the 2025 hold-out) a ridge model on
  that date's ERA5 weather (`date_level_model.pkl`).
- The residual model (47 features: weather, surface indices, land-cover fractions and their 300 / 600 m
  neighbourhoods, morphology, terrain, physics terms) is an XGBoost regressor with **monotone constraints**: more
  tree / grass / water cover, NDVI, MNDWI, wind or evaporative fraction can only lower LST; more absorbed sunlight,
  air temperature, built / impervious / road / building fraction can only raise it.
- Uncertainty: q10 / q90 quantile models, scaled by a conformal factor (1.18) from spatial CV.

**Validation** (`data/v6/model/cv_metrics.csv`, `cv_predictions.parquet`):

| Test | What is held out | Main model |
|---|---|---|
| Temporal | all of 2025 (trained 2020–2024) | MAE 1.22 °C, RMSE 1.54 °C, R² 0.926, bias −0.05 °C; P90 45.3 vs 45.7 °C measured |
| Spatio-temporal | 2025 and the cell's 2 km block | MAE 1.36 °C, R² 0.907 |
| Spatial block CV | 2 km × 2 km blocks, 5-fold GroupKFold (2020–2024) | within-date pattern R² 0.83, RMSE 1.29 °C |
| Ablation (spatial pattern R²) | — | physics only 0.20 · constrained XGBoost 0.833 · physics + residual 0.832 · free v5-style XGBoost 0.852 |

The free XGBoost is slightly better on unseen blocks but worse on the unseen year (R² 0.903 vs 0.926) and has no
physical guarantees; the constrained model is used because the cooling simulator relies on correct signs.

**Drivers** (`drivers_by_*.csv`): per cell, exact TreeSHAP of the residual plus the energy-balance terms evaluated
with each input set to the reference cells' value (tree-covered LCZ A/B), summed into groups; 90 % ranges from a
block bootstrap. ALE and grouped permutation importance (spatial CV) are given as robustness checks.

**Cooling simulator.** An intervention edits a cell's land-cover fractions (keeping their sum), albedo / emissivity
and morphology; surface indices follow land cover through fitted relations (`scenario_config.json`); 300 / 600 m
neighbourhood features and distance to parks / water are recomputed so neighbours cool too. Edited albedo and
emissivity reach the energy balance only (the residual sees measured values, so roof estimates are conservative).
ΔLST = edited − baseline prediction on each season date; 80 % range from the five CV fold models; edits outside the
0.5–99.5 % training range are flagged.

**Limits.** LST at ~10:30, not air temperature or felt heat (UTCI is not modelled); a year whose weather is unknown
cannot be forecast; scenario effects are model estimates not yet cross-checked with InVEST or SOLWEIG.

---

**Platform**: Pune Urban Heat Prediction, Analysis & Mitigation Platform  
**Target City**: Pune, Maharashtra, India  
**Target**: Land Surface Temperature (LST, °C)  

---

## 1. Two-Stage Residual Modeling Framework

The core predictive methodology operates on a coupled hybrid structure:
$$\text{Final Predicted LST } (^\circ\text{C}) = T_{s,\text{phys}} + \Delta T_s$$

Where:
- $T_{s,\text{phys}}$ is the **first-principles physics-based baseline** derived from a linearized surface energy balance.
- $\Delta T_s$ is the **empirical microclimatic residual correction** predicted by a pre-trained CatBoost gradient boosted decision tree model (`cb_res_mean.cbm`).

### Why This Hybrid Approach?
1. **Physical Soundness**: Under climate change or extreme heatwave extrapolation, the physics baseline grounds predictions within thermodynamic boundary constraints (Stefan-Boltzmann radiation law, latent cooling bounds, aerodynamic resistance).
2. **Empirical Precision**: Physical models struggle to parameterize sub-grid building geometry, street canyon aspect ratios, localized surface materials, and microclimatic air stagnation. The CatBoost residual model learns these complex non-linear corrections from 68 high-resolution environmental features, elevating $R^2$ from $0.5428$ (physics-only) to $0.8903$ (physics + CatBoost).

---

## 2. Mathematical Formulation of Physics Baseline ($T_{s,\text{phys}}$)

The formulation is derived from the steady-state surface energy balance:
$$R_n - G - H - \lambda E = 0$$

Where $R_n$ is net radiation, $G$ is ground heat flux, $H$ is sensible heat flux, and $\lambda E$ is latent heat flux. Linearizing radiative emission around 2m air temperature $T_a$ yields:

$$T_{s,\text{phys}} = T_{a,\text{C}} + \frac{\text{absorbed\_sw} + \text{net\_lw} + \text{latent}}{\text{denom}}$$

### Mathematical Components:
1. **Air Temperature Conversion**:
   $$T_{a,\text{K}} = \text{era5\_t2m} + 273.15$$

2. **Aerodynamic Resistance ($r_a$, $\text{s}\cdot\text{m}^{-1}$)**:
   $$\text{wind} = \max(\text{wind\_speed}, 0.1)$$
   $$\text{morph} = 0.5 \cdot \max(\text{canyon\_hw}, 0) + 0.5 \cdot \max(\text{frontal\_area\_index}, 0)$$
   $$r_a = \max\left(\frac{a_{\text{drag}}}{\text{wind} \cdot (1 + c_{\text{morph}} \cdot \text{morph})}, 5.0\right)$$

3. **Vegetation and Water Evaporative Latent Fraction ($f_{\text{evap}}$)**:
   $$f_{\text{evap}} = \text{clip}(c_{\text{tree}} \cdot \text{wc\_tree} + c_{\text{grass}} \cdot \text{wc\_grass} + c_{\text{water}} \cdot \text{wc\_water}, 0.0, 0.95)$$

4. **Radiative Balances**:
   $$\text{absorbed\_sw} = (1 - \text{albedo}) \cdot \text{era5\_ssrd\_wm2}$$
   $$\text{net\_lw} = \text{emissivity} \cdot \text{era5\_strd\_wm2} - \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^4$$
   $$\text{latent} = -f_{\text{evap}} \cdot \max(\text{absorbed\_sw} + \text{net\_lw}, 0)$$

5. **Linearized Energy Balance Denominator**:
   $$\text{denom} = \max\left(4 \cdot \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^3 + \frac{\rho c_p}{r_a}, 10^{-6}\right)$$

### Physical Constants and Calibrated Parameters:
- Stefan-Boltzmann Constant ($\sigma$): $5.670374419 \times 10^{-8} \ \text{W}\cdot\text{m}^{-2}\cdot\text{K}^{-4}$
- Volumetric Heat Capacity of Air ($\rho c_p$): $1225.0 \ \text{J}\cdot\text{m}^{-3}\cdot\text{K}^{-1}$
- Calibrated Tree Cooling Coefficient ($c_{\text{tree}}$): $0.6903228$
- Calibrated Grassland Cooling Coefficient ($c_{\text{grass}}$): $0.2445503$
- Calibrated Water Heat Sink Coefficient ($c_{\text{water}}$): $0.9499999$
- Aerodynamic Drag Constant ($a_{\text{drag}}$): $59.161784$
- Morphological Aerodynamic Roughness Multiplier ($c_{\text{morph}}$): $1.143123$

---

## 3. CatBoost Residual Regression Model

- **Model Binary**: `data/cb_res_mean.cbm`
- **Training Algorithm**: CatBoost GPU Regressor
- **Trees**: 508 symmetric decision trees
- **Max Depth**: 7
- **Learning Rate**: 0.04
- **Loss Function**: RMSE
- **Target**: $\Delta T_s = LST_{\text{observed}} - T_{s,\text{phys}}$
- **Feature Schema**: 68 features matching `pune_v6_model_summary.json`
- **Categoricals** (3): `["season", "region_id", "lcz"]`

### Accuracy Benchmarks:
| Model Configuration | MAE (°C) | RMSE (°C) | $R^2$ Score | Bias (°C) |
|---|---|---|---|---|
| Physics Only ($T_{s,\text{phys}}$) | 3.1386 | 3.8947 | 0.5428 | -2.2307 |
| Physics + XGBoost | 2.4358 | 3.1558 | 0.6998 | -0.1035 |
| Physics + LightGBM | 2.4502 | 3.1695 | 0.6972 | -0.0903 |
| **Physics + CatBoost (Selected)** | **1.4776** | **1.9079** | **0.8903** | **+0.2691** |
| 3-Model Ensemble | 1.9330 | 2.4888 | 0.8133 | +0.0251 |

---

## 4. Vectorized 2025 Trend Extrapolation (legacy)

> **Known limitation.** The extrapolation starts from each 2024 Landsat date with that date's weather (2024 included a hot 2 May; 2025's Pre-Monsoon dates were all in March) and adds per-cell trends, so it describes "2025 with 2024's weather". On 2025 its P90 comes out ~50.5 °C vs 45.7 °C measured. Quick runs now sample whole cells, not random rows (a row sample produced unstable per-cell slopes).

Features are forecast from historical observations (2020–2024) with 2024 as the anchor year:
1. For each feature in the 30 dynamic variables, compute cell-season ordinary least squares drift slope:
   $$\text{slope} = \frac{n \sum (t \cdot Y) - (\sum t)(\sum Y)}{n \sum t^2 - (\sum t)^2}$$
2. For groups with $n < 2$, apply fallback:
   $$\text{fallback} = \text{median}(\text{slopes})$$
3. Dynamic projection:
   $$Y_{2025} = Y_{2024} + \text{slope}$$

---

## 5. TreeSHAP Additive Explainability

TreeSHAP decomposes each predicted residual into additive feature contributions:
$$\Delta T_s(x) = \phi_0 + \sum_{j=1}^{68} \phi_j(x)$$

- $\phi_0$: Base expected residual value city-wide ($\approx -0.35^\circ\text{C}$).
- $\phi_j(x)$: Localized attribution of feature $j$.
- **Validation**: Strict mathematical additivity check:
  $$\left|\phi_0 + \sum \phi_j(x) - \Delta T_s(x)\right| < 10^{-5} \ ^\circ\text{C}$$

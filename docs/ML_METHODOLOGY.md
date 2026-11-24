# Machine Learning & Biophysical Methodology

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

## 4. Vectorized 2025 Trend Extrapolation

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

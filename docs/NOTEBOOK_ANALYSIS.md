# Technical Notebook Analysis & ML Methodology Report

**Notebook File**: `reference/EDAI_Pune_2025_Forecast_CatBoost_SHAP_LangGraph_Gradio_FIXED_v2.ipynb`  
**Target City**: Pune, Maharashtra, India  
**Target Prediction**: Land Surface Temperature (LST, °C) for 2025  
**Core Modeling Strategy**: Two-Stage Physics-ML Residual Correction  
$$\text{Final Predicted LST} = \text{Physics-Based LST } (T_{s,\text{phys}}) + \text{CatBoost-Predicted Residual } (\Delta T_s)$$

---

## 1. Overall Notebook Workflow

The notebook implements an end-to-end urban heat modeling, explainability, and mitigation pipeline:
1. **Historical Trend Analysis (2020–2024)**: Loads high-resolution geospatial raster-extracted tabular records for Pune, filters to usable pixels ($\ge 60\%$ valid fraction), and computes pixel-level Ordinary Least Squares (OLS) feature drift slopes across 2020–2024 per `(cell_id, season)`.
2. **2025 Dynamic Feature Forecasting**: Extrapolates dynamic meteorological, vegetation, and surface variables from the 2024 anchor year using calculated local slopes (falling back to global median slopes).
3. **Physical Baseline Estimation ($T_{s,\text{phys}}$)**: Computes a linearized surface energy balance temperature combining aerodynamic resistance, downward shortwave absorption, net longwave radiation, and vegetation/water latent heat attenuation.
4. **CatBoost Residual Correction ($\Delta T_s$)**: Executes a pre-trained gradient boosted decision tree model (`cb_res_mean.cbm`) trained on physics residuals ($LST_{\text{observed}} - T_{s,\text{phys}}$) using 68 multi-source environmental and morphological features.
5. **Exact TreeSHAP Explainability**: Calculates feature contributions and base expected value for every predicted point using native CatBoost TreeSHAP, verifying mathematical additivity.
6. **Spatial & Regional Aggregation**: Partitions Pune into an 8-region spatial grid ($R_1 \dots R_8$) and overlays administrative ward boundaries from `pune-admin-wards_2017.geojson`. Aggregates mean, median, standard deviation, and percentiles ($P_{10}, P_{90}$).
7. **Evidence Synthesis & LangGraph Agentic Pipeline**: Synthesizes localized thermal anomalies, top positive/negative SHAP feature drivers, and historical trend slopes into structured evidence packets, feeding a multi-stage LangGraph workflow for Phase 1 (diagnostic reasoning) and Phase 2 (targeted cooling interventions).
8. **Interactive UI**: Legacy Gradio interface for visual review, which is refactored into modern React + Leaflet + Tailwind.

---

## 2. Cell-by-Cell Architecture & Section Breakdown

| Cell Index | Type | Logical Section | Execution Scope & Implementation |
|---|---|---|---|
| **0** | Markdown | Overview & Metadata | Documents Mode A (2025 forecasting from 2020–2024 without 2025 data leakage). |
| **1–3** | Code | Dependencies & Setup | Installs `catboost`, `pyarrow`, `geopandas`, `shap`, `gradio`, `langgraph`, `scipy`. Mounts Google Drive, imports dependencies. |
| **4** | Code | Configuration & Paths | Defines input paths (`pune_dataset.parquet`, `cb_res_mean.cbm`, `pune_v6_model_summary.json`, `pune-admin-wards_2017.geojson`) and outputs. Loads summary JSON metadata (`FEATURES`, `CAT_COLS`, `PHYS`). |
| **5–6** | Markdown | API & Methodology | Details API key routing (Groq primary, OpenRouter fallback, Serper news) and trend methodology. |
| **7** | Code | Parquet Filtering & 2025 Trend Forecast | Reads needed columns from `pune_dataset.parquet`. Filters `year.between(2020, 2024)`, `usable == True`, `valid_frac >= 0.60`. Computes OLS slopes on 30 dynamic features per `(cell_id, season)`: $\text{slope} = \frac{n \sum xy - \sum x \sum y}{n \sum x^2 - (\sum x)^2}$. Merges onto 2024 anchor: $X_{2025} = X_{2024} + \text{slope}$. |
| **8–9** | Code | Preprocessing & Physics Baseline & CatBoost Prediction | Clips indices (`NDVI`, `NDBI`, `MNDWI` in $[-1, 1]$, `albedo` in $[0, 1]$). Imputes morphology (`ob_height`, `street_width_m=100`, `svf_ground=0.9715`). Computes $T_{s,\text{phys}}$ using Stefan-Boltzmann and aerodynamic resistance equations. Executes `model.predict(X)` in batches of 30,000. Computes final $LST_{2025} = T_{s,\text{phys}} + \text{resid}$. |
| **10–11** | Code | 8-Region Assignment & TreeSHAP | Computes coordinate grid $R_1 \dots R_8$. Runs `model.get_feature_importance(pool, type='ShapValues')` in 5,000-point batches. Verifies additivity: $\text{Base} + \sum \text{SHAP}_i = \text{Residual}$. |
| **12–13** | Code | Regional & Point Output Generation | Groups predictions and SHAP values by region; computes statistics and merges with 2024 baseline. Writes `pune_2025_regional_predictions.csv`, `pune_2025_regional_shap.csv`, and `pune_2025_predictions_and_shap.parquet`. |
| **14–15** | Code | Historical & Seasonal Baseline | Aggregates observed LST (2020–2024) by region and year; calculates linear slope per region. Generates seasonal comparison tables. |
| **16** | Code | Geospatial Boundary Interpolation | Loads `pune-admin-wards_2017.geojson`, reprojects to UTM zone 43N (`EPSG:32643`), clips grid, and renders heat contour using SciPy `griddata`. |
| **17–22** | Code | News Search & LLM Configuration | Queries Serper API for Pune infrastructure/heat events. Sets up Groq/OpenRouter fallback client. |
| **23–24** | Code | Robust LangGraph Agentic Workflow | Defines `ReportState`, `phase1_node` (thermal diagnosis), and `phase2_node` (cooling interventions) with JSON schema validation, automatic regex recovery, and retry routines. |
| **25–26** | Code | Gradio Dashboard | Creates multi-tab Gradio UI. |
| **27** | Markdown | Validation Checklist | Outlines accuracy criteria, SHAP sanity checks, and residual additivity verification. |

---

## 3. Dataset Loading & Column Specification

- **File**: `data/pune_dataset.parquet` (compressed size ~547 MB, uncompressed ~2.13 GB, ~3.58M rows, 91 columns).
- **Optimal Read Strategy**:
  - Parquet metadata read with column projection: NEVER read all 91 columns.
  - Required column sets:
    - **Target & Metadata**: `LST`, `year`, `season`, `usable`, `valid_frac`, `cell_id`, `x`, `y`, `lon`, `lat`, `row`, `col`, `city`, `region_id`.
    - **Physics Variables**: `era5_t2m`, `era5_ssrd_wm2`, `era5_strd_wm2`, `albedo`, `emissivity`, `wind_speed`, `wc_tree`, `wc_grass`, `wc_water`, `canyon_hw`, `frontal_area_index`.
    - **Dynamic Forecast Features**: 30 temporal features including ERA5 climate, satellite spectral indices, and WorldCover land classification.
    - **Model Static Features**: Building heights (`ghsl_height`, `ob_height`), morphology (`svf_ground`, `street_width_m`, `bldg_frac`, `canyon_hw`), topography (`elevation`, `slope`), population, and distances (`dist_park_m`, `dist_water_m`).

---

## 4. 2025 Trend-Based Feature Forecasting Methodology

1. **Filtering**:
   - Filter `year` $\in [2020, 2024]$.
   - `usable == True`
   - `valid_frac >= 0.60`
   - Valid string `season` (e.g. `'summer'`, `'winter'`, `'monsoon'`, `'post-monsoon'`).
2. **Anchor Year**:
   - Year 2024 serves as the spatial and structural anchor ($X_{\text{anchor}} = X_{2024}$).
3. **Vectorized Groupby OLS Trend**:
   For each feature $Y$ in the 30 dynamic features:
   $$\text{slope} = \frac{n \sum (\text{year} \cdot Y) - \left(\sum \text{year}\right)\left(\sum Y\right)}{n \sum \text{year}^2 - \left(\sum \text{year}\right)^2}$$
   - Computed for groups with $n \ge 2$ historical years.
   - For cells with $n < 2$ or non-finite slope, impute using the **global median slope** for that feature across the entire city:
     $$\text{fallback} = \text{median}(\text{slopes})$$
4. **Forecast Projection**:
   $$Y_{2025} = Y_{2024} + \text{slope}_{\text{cell, season}}$$

---

## 5. Physical LST Formula & Exact Constants

The notebook implements a physics-based linearized surface energy balance equation for $T_{s,\text{phys}}$ (°C).

### Physical Constants:
- Stefan-Boltzmann Constant ($\sigma$): $5.670374419 \times 10^{-8} \ \text{W}\cdot\text{m}^{-2}\cdot\text{K}^{-4}$
- Volumetric Heat Capacity of Air ($\rho c_p$): $1225.0 \ \text{J}\cdot\text{m}^{-3}\cdot\text{K}^{-1}$

### Learned Physics Parameters (from `pune_v6_model_summary.json`):
- `c_tree`: $0.6903228202423147$
- `c_grass`: $0.24455025810166736$
- `c_water`: $0.9499999880719012$
- `a_drag`: $59.1617844729534$
- `c_morph`: $1.1431231629170735$

### Mathematical Formulation:
1. **Air Temperature**:
   $$T_{a,\text{C}} = \text{era5\_t2m}, \quad T_{a,\text{K}} = T_{a,\text{C}} + 273.15$$
2. **Surface Aerodynamic Resistance ($r_a$, $\text{s}\cdot\text{m}^{-1}$)**:
   $$\text{wind} = \max(\text{wind\_speed}, 0.1)$$
   $$\text{morph} = 0.5 \cdot \max(\text{canyon\_hw}, 0) + 0.5 \cdot \max(\text{frontal\_area\_index}, 0)$$
   $$r_a = \max\left(\frac{a_{\text{drag}}}{\text{wind} \cdot (1 + c_{\text{morph}} \cdot \text{morph})}, 5.0\right)$$
3. **Evaporative Fraction ($f_{\text{evap}}$)**:
   $$f_{\text{evap}} = \text{clip}\left(c_{\text{tree}} \cdot \text{wc\_tree} + c_{\text{grass}} \cdot \text{wc\_grass} + c_{\text{water}} \cdot \text{wc\_water}, 0.0, 0.95\right)$$
4. **Radiation Balance**:
   $$\text{absorbed\_sw} = (1 - \text{albedo}) \cdot \text{era5\_ssrd\_wm2}$$
   $$\text{net\_lw} = \text{emissivity} \cdot \text{era5\_strd\_wm2} - \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^4$$
   $$\text{latent} = -f_{\text{evap}} \cdot \max(\text{absorbed\_sw} + \text{net\_lw}, 0)$$
5. **Linearized Energy Balance Denominator**:
   $$\text{denom} = \max\left(4 \cdot \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^3 + \frac{\rho c_p}{r_a}, 10^{-6}\right)$$
6. **Physics Baseline Temperature**:
   $$T_{s,\text{phys}} = T_{a,\text{C}} + \frac{\text{absorbed\_sw} + \text{net\_lw} + \text{latent}}{\text{denom}}$$

---

## 6. Preprocessing & CatBoost Model Specifications

- **Model File**: `data/cb_res_mean.cbm`
- **Model Type**: CatBoost Regressor (Objective: RMSE / Residual Regression)
- **Feature Count**: 68 features
- **Categorical Columns** (3): `["season", "region_id", "lcz"]`
- **Numerical Imputations**:
  - `ob_height`: if `ob_height.isna()` and `ob_bldg_frac <= 1e-6` $\rightarrow 0.0$
  - `ob_height_std`: if `no_ob` and `isna()` $\rightarrow 0.0$
  - `h_std` $\rightarrow 0.0$
  - `canyon_hw` $\rightarrow 0.0$
  - `street_width_m` $\rightarrow 100.0$
  - `svf_ground` $\rightarrow 0.9715$
  - `share_height_ob25d`, `share_height_measured` $\rightarrow 0.0$
  - `lcz` $\rightarrow$ fillna(-1), cast as string / categorical
  - `NDVI`, `NDBI`, `MNDWI` $\rightarrow$ set to NaN if $<-1$ or $>1$
  - `albedo` $\rightarrow$ clipped to $[0.0, 1.0]$
  - Categoricals: filled with `"MISSING"` string, cast to object/str
- **Row Filtering**: Drop any record missing required numeric features or physics inputs.

---

## 7. Final Prediction Formula

$$\Delta T_s = \text{CatBoost.predict}(X_{68})$$
$$\text{LST}_{2025,\text{pred}} = T_{s,\text{phys}} + \Delta T_s$$

---

## 8. SHAP Explainability Architecture

- **Engine**: Native CatBoost TreeSHAP (`model.get_feature_importance(pool, type="ShapValues")`).
- **Batch Processing**: Batches of 5,000 samples.
- **Output Structure**:
  - Matrix of shape $(N, 69)$: 68 feature SHAP values + 1 base value ($\phi_0$).
  - Additivity Check:
    $$\left| \phi_0 + \sum_{j=1}^{68} \phi_{i,j} - \Delta T_{s,i} \right| \le 10^{-4}$$
- **Interpretation Safeguard**: SHAP explains the **CatBoost residual correction** ($\Delta T_s$), NOT raw observed LST or causal mechanisms.

---

## 9. Spatial Partitioning & Boundary Handling

- **8-Region Spatial Grid**:
  $$a = \text{clip}\left(\frac{\text{lat} - \text{lat}_{\min}}{\text{lat}_{\max} - \text{lat}_{\min}}, 0, 0.999999\right), \quad b = \text{clip}\left(\frac{\text{lon} - \text{lon}_{\min}}{\text{lon}_{\max} - \text{lon}_{\min}}, 0, 0.999999\right)$$
  $$\text{region\_id} = \min(\lfloor 4a \rfloor, 3) + 1 + \min(\lfloor 2b \rfloor, 1) \cdot 4 \quad \in [1, 8] \ (R_1 \dots R_8)$$
- **Admin Wards**: Loaded from `data/pune-admin-wards_2017.geojson` containing 15 municipal wards. Spatial point-in-polygon assignment maps points to respective wards for administrative dashboard filtering.

---

## 10. LangGraph Architecture & Recommendations

- **State Graph Schema**:
  ```python
  class ReportState(TypedDict, total=False):
      regions: list[str]
      evidence: dict[str, dict]
      phase1_diagnoses: dict[str, dict]
      phase2_recommendations: dict[str, dict]
      markdown_report: str
      errors: list[str]
  ```
- **Phase 1 (Diagnosis)**: Analyzes dominant heating drivers from SHAP rankings (e.g. high impervious fraction, built volume density, vegetation deficit).
- **Phase 2 (Cooling Interventions)**: Selects domain interventions (cool roofs, urban forestry, high-albedo pavements, ventilation corridors) paired with expected direction and confidence levels.
- **Resilient Fallback**: If LLM API keys (Groq/OpenRouter) are omitted or offline, a rule-based deterministic expert generator creates full evidence-based reports directly from the data.

---

## 11. Notebook to Web App Refactoring Plan

| Notebook Cell / Script | Modular Service Destination | Responsibilities |
|---|---|---|
| Cell 4, 7 | `ml-service/app/data_loader.py` & `forecasting.py` | Efficient Parquet loading, column pruning, caching, 2025 OLS slope forecasting. |
| Cell 9 | `ml-service/app/physics_model.py` & `preprocessing.py` | Energy balance calculation, feature cleaning, categorical encoding. |
| Cell 9 | `ml-service/app/model_loader.py` & `prediction.py` | Loading `cb_res_mean.cbm` once at startup, batch prediction, hybrid summation. |
| Cell 11 | `ml-service/app/shap_analysis.py` | Native TreeSHAP computation, global/local feature importance, caching. |
| Cell 11, 14, 16 | `ml-service/app/regional_analysis.py` & `geospatial.py` | Spatial point-in-polygon for 15 wards + 8-region grid, heat raster/sample generation. |
| Cell 21, 24 | `ml-service/app/recommendations.py` & `langgraph_workflow.py` | Evidence generation, LangGraph execution, deterministic fallback recommendations. |
| Cell 24 | `ml-service/app/report_generator.py` | Structured markdown and CSV report export. |
| Gradio UI (Cell 26) | `frontend/` (React + Tailwind + Leaflet) | Modern responsive single-page web application with interactive controls. |
| Notebook Global State | `backend/` (Node.js + MySQL) | User authentication, run persistence, job status tracking, API routing. |

---

## v6 analysis notebook → app modules

The v6 notebook (`EDAI v6 — Unified Urban Heat Analyzer`) and the *EDAI v6 Implementation Plan* were ported as follows.

| Notebook section | App module | Page |
|---|---|---|
| 1a v6 data finder | `ml-service/app/v6/paths.py` | — |
| 1c-v6 physics-informed model (energy balance, monotone XGBoost, quantiles, folds) | `app/v6/model.py` | Model Validation |
| 1e evidence: heat stress & exposure, drivers, scenarios, optimal plan | `app/v6/evidence.py` | Hotspots, Heat Drivers, Optimal Plan |
| 1f cooling simulator | `app/v6/simulator.py` | Cooling Simulator |
| 1b seasonal hot / cold zones, 1d multi-year trends (Theil–Sen, jump flags) | `app/v6/trends.py` | Trends & Seasonal Zones |
| 2025 out-of-sample results (`cv_predictions.parquet`) | `app/v6/holdout.py` | Dashboard, Prediction Engine, Model Validation |
| Raster LST figures (100 m, ward outline) | `app/v6/heatmaps.py` | Interactive Heat Map |
| 2–3 news + analysis prompts (OpenRouter with fallback) | `app/news_extractor.py`, `app/llm_client.py`, `app/langgraph_workflow.py` | Cooling Strategies |

Not ported: UTCI / air-temperature downscaling (needs CPCB stations), InVEST and SOLWEIG cross-checks, the Gradio UI.

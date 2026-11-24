# Quality Assurance & Testing Report

**Date of Execution**: 2026-11-23  
**Target Environment**: Windows 11 / PowerShell  
**Python Runtime**: 3.12.0  
**Node.js Runtime**: v22.19.0  

---

## 1. Executive Summary
A comprehensive testing suite was executed across all components of the Pune Urban Heat Web Application:
1. **Data Asset Verification**: Parquet schema, 3.58M record count, historical years coverage.
2. **Machine Learning Pipeline Validation**: Physics formula calculations, CatBoost residual predictions, and TreeSHAP additivity.
3. **Frontend Compilation**: React + Tailwind + Vite production bundling.
4. **End-to-End Integration**: Full HTTP API test suite validating Node.js and FastAPI communication.

**Result**: 100% of executed validation and integration tests PASSED.

---

## 2. Test Execution Breakdown

### Suite A: Data Asset & Model Verification (`inspect_files.py`)
- **Parquet Row Count**: 3,584,448 rows (597,408 records/year across 2020–2025). **[PASS]**
- **Parquet Attributes**: 91 columns verified, zero missing core metadata columns. **[PASS]**
- **CatBoost Model Binary**: Loaded `cb_res_mean.cbm` (508 symmetric decision trees, depth 7). **[PASS]**
- **Feature Alignment**: All 68 features in `cb_res_mean.cbm` match `pune_v6_model_summary.json` exactly. **[PASS]**
- **Categorical Columns**: `["season", "region_id", "lcz"]` identified and verified. **[PASS]**
- **Municipal Boundaries**: Loaded `pune-admin-wards_2017.geojson` (15 official PMC administrative wards). **[PASS]**

---

### Suite B: Machine Learning Pipeline Validation (`validate_ml_service.py`)

| Test Case | Description | Verification Criterion | Status |
|---|---|---|---|
| **TC-ML-01** | Model & Summary Loader | 508 trees, 68 features, 3 categoricals | **PASS** |
| **TC-ML-02** | Data Loader & Quality Masking | Filtered `usable == True` & `valid_frac >= 0.60` | **PASS** |
| **TC-ML-03** | 2025 OLS Trend Forecasting | Extrapolated 29 dynamic features from 2024 anchor | **PASS** |
| **TC-ML-04** | Feature Cleaning & Imputation | All 68 input features finite, bounds clamped | **PASS** |
| **TC-ML-05** | Physics Baseline ($T_{s,\text{phys}}$) | Stefan-Boltzmann energy balance: Mean $39.16^\circ\text{C}$ | **PASS** |
| **TC-ML-06** | CatBoost Residual Prediction | Residuals predicted (Mean $-0.35^\circ\text{C}$), Final LST = $T_{s,\text{phys}} + \text{Residual}$ | **PASS** |
| **TC-ML-07** | Spatial Partitioning | Grid assignment into R1–R8 and 16 ward categories | **PASS** |
| **TC-ML-08** | TreeSHAP Mathematical Additivity | $\left\|\phi_0 + \sum \phi_j - \Delta T_s\right\| < 10^{-5}$: MAE $= 0.00000036^\circ\text{C}$ | **PASS** |
| **TC-ML-09** | Global SHAP Rankings | Top drivers identified: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`, `wc_tree` | **PASS** |
| **TC-ML-10** | Regional Aggregations | Mean LST, min, max, std computed for R1–R8 | **PASS** |

---

### Suite C: End-to-End API Integration Suite (`run_e2e_verification.py`)

Tested against live Node.js Express server (`:5000`) communicating with Python FastAPI microservice (`:8000`):

| Endpoint Tested | Method | Payload / Parameters | HTTP Status | Response Verification | Result |
|---|---|---|---|---|---|
| `/api/auth/login` | POST | `{ emailOrUsername: 'admin', password: 'Admin@123' }` | 200 OK | JWT Token issued, role `'admin'` | **PASS** |
| `/api/auth/me` | GET | `Authorization: Bearer <TOKEN>` | 200 OK | Authenticated session verified | **PASS** |
| `/api/dashboard/overview` | GET | None | 200 OK | Obs: 3,584,448, Mean LST: 36.85°C | **PASS** |
| `/api/dataset/metadata` | GET | None | 200 OK | 91 columns, 4 row groups, ~522 MB | **PASS** |
| `/api/dataset/years` | GET | None | 200 OK | Historical years: 2020–2025 | **PASS** |
| `/api/predictions/:id/map-data` | GET | `max_points=100` | 200 OK | 101 points returned with coords & ward names | **PASS** |
| `/api/shap/global` | GET | None | 200 OK | 68 feature rankings, top driver `wind_speed` | **PASS** |
| `/api/environment/overview` | GET | None | 200 OK | 14 biophysical correlations calculated | **PASS** |
| `/api/recommendations/:id` | GET | None | 200 OK | Targeted interventions generated for 8 regions | **PASS** |
| `/api/reports/:id` | GET | None | 200 OK | Structured Markdown assessment (21,693 bytes) | **PASS** |

---

### Suite D: Frontend Production Build
- **Tool**: Vite 5.4.21
- **Command**: `npm run build`
- **Output**:
  - `dist/index.html` (0.84 kB)
  - `dist/assets/index-DmyRvXd6.css` (25.33 kB)
  - `dist/assets/index-Cm1nJPq_.js` (880.54 kB)
- **Status**: **PASS (Built in 9.61s with zero errors)**

---

## 3. EDAI v6 Self-Test (2026-11-25)

Run against the three running services (ML 8000, backend 5000, frontend 3000) after the v6 integration and the
move to `data/v6/`. Result: **64 / 64 checks passed** (59 at the v6 integration, plus 5 report / export checks).

| Area | Checks |
|---|---|
| Services | ML health (model + dataset loaded), backend health, frontend index |
| Auth | register, login, `/me`, wrong password rejected (401) |
| Legacy pipeline | dashboard, dataset metadata / years / regions / records, environment overview / correlation / features, SHAP global / local, heatmap data / metrics / 3 images, predictions list, a full 3 % prediction run (status → summary → map data → recommendations), report view + download, news |
| v6 evidence | status, heat stress (4 seasons), hotspot cells, heat index, drivers, trends, seasonal zones (2021, 2025), scenarios, plan, plan placement, 2025 hold-out (predicted P90 within 1 °C of measured), hold-out map, model vs actual, validation |
| Cooling simulator | options, status, each of 6 options on R4 at 30 % coverage (8–15 s each), trees + roofs on all dates (24 s), empty request rejected (422) |
| v6 heatmaps | info, PNG per season / kind (≈0.5–2 s first render, cached), invalid season rejected (400) |
| Reports & export | report JSON (≥ 9 sections), HTML with embedded maps, Markdown attachment, CSV ZIP, heatmap PNG |

Findings recorded during testing:
- Legacy CatBoost "2025 forecast" over-states P90 by ~5 °C (replays 2024 weather) — labelled legacy; 2025 numbers
  now come from the v6 model.
- The ventilation-corridor scenario predicts slight warming (+0.28 °C on R4) — marked experimental, not a cooling measure.
- OpenRouter's free tier allows 50 free-model requests per day; when exhausted the app falls back to the rule-based
  engine and curated news (reported in the API response).
- `inspect_files.py` (Suite A) was a one-off script and has been removed; `scripts/fetch_data.py --check` now
  verifies every data file against `data/v6/MANIFEST.json`.

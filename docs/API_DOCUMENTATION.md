# Pune Urban Heat Web Application - REST API Documentation

Base URLs:
- **Node.js Express Backend**: `http://localhost:5000/api`
- **Python FastAPI ML Microservice**: `http://localhost:8000`

---

## 1. Authentication Endpoints

### Register User
- **Method**: `POST`
- **Endpoint**: `/api/auth/register`
- **Request Body**:
  ```json
  {
    "username": "dr_patil",
    "email": "dr_patil@puneuniv.ac.in",
    "password": "Password@123",
    "full_name": "Dr. Rajesh Patil",
    "organization": "Savitribai Phule Pune University",
    "role": "researcher"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "user": {
      "id": 3,
      "username": "dr_patil",
      "email": "dr_patil@puneuniv.ac.in",
      "full_name": "Dr. Rajesh Patil",
      "role": "researcher"
    }
  }
  ```

### User Login
- **Method**: `POST`
- **Endpoint**: `/api/auth/login`
- **Request Body**:
  ```json
  {
    "emailOrUsername": "admin",
    "password": "Admin@123"
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "user": {
      "id": 1,
      "username": "admin",
      "email": "admin@puneheat.gov.in",
      "full_name": "PMC Urban Heat Administrator",
      "role": "admin",
      "organization": "Pune Municipal Corporation"
    }
  }
  ```

### Get Authenticated User Profile
- **Method**: `GET`
- **Endpoint**: `/api/auth/me`
- **Headers**: `Authorization: Bearer <TOKEN>`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "user": {
      "id": 1,
      "username": "admin",
      "email": "admin@puneheat.gov.in",
      "full_name": "PMC Urban Heat Administrator",
      "role": "admin"
    }
  }
  ```

---

## 2. Dashboard Endpoints

### Overview Metrics
- **Method**: `GET`
- **Endpoint**: `/api/dashboard/overview`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "metrics": {
      "total_observations": 3584448,
      "prediction_year": 2025,
      "anchor_year": 2024,
      "historical_years_covered": [2020, 2021, 2022, 2023, 2024, 2025],
      "city_name": "Pune, Maharashtra",
      "model_type": "Physics Ts_phys + CatBoost Residual Correction",
      "catboost_r2": 0.8903,
      "catboost_mae": 1.4776,
      "average_predicted_lst": 36.85,
      "maximum_predicted_lst": 48.95,
      "minimum_predicted_lst": 24.12
    },
    "regional_distribution": [
      { "region_id": "R1", "name": "R1 (NW)", "mean_lst": 34.62, "observed_2024": 33.91, "anomaly": 0.71 },
      { "region_id": "R3", "name": "R3 (Core)", "mean_lst": 37.28, "observed_2024": 36.21, "anomaly": 1.07 }
    ]
  }
  ```

---

## 3. Dataset Endpoints

### Metadata Inspection
- **Method**: `GET`
- **Endpoint**: `/api/dataset/metadata`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "metadata": {
      "total_rows": 3584448,
      "num_row_groups": 4,
      "total_columns": 91,
      "historical_years": [2020, 2021, 2022, 2023, 2024, 2025],
      "file_size_mb": 521.69
    }
  }
  ```

### Filtered Historical Records (Pagination)
- **Method**: `GET`
- **Endpoint**: `/api/dataset/records?year=2024&limit=50&offset=0`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "year": 2024,
    "total_records": 597408,
    "limit": 50,
    "offset": 0,
    "records": [
      {
        "cell_id": 100001,
        "year": 2024,
        "season": "summer",
        "lat": 18.5204,
        "lon": 73.8567,
        "LST": 36.42,
        "NDVI": 0.24,
        "NDBI": 0.38,
        "albedo": 0.15,
        "wind_speed": 2.8
      }
    ]
  }
  ```

---

## 4. Prediction Endpoints

### Trigger Prediction
- **Method**: `POST`
- **Endpoint**: `/api/predictions/run`
- **Request Body**:
  ```json
  {
    "target_year": 2025,
    "anchor_year": 2024,
    "sample_frac": 0.10,
    "compute_shap": true
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "job_id": "run_2025_9b7a4d1f",
    "status": "pending",
    "message": "Prediction job run_2025_9b7a4d1f launched in background for year 2025"
  }
  ```

### Map Data Points
- **Method**: `GET`
- **Endpoint**: `/api/predictions/:id/map-data?max_points=2500&region_id=R3`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "total_available_points": 18411,
    "returned_points": 2500,
    "points": [
      {
        "lat": 18.5204,
        "lon": 73.8567,
        "lst": 37.30,
        "physics_lst": 36.42,
        "residual": 0.88,
        "region_id": "R3",
        "ward": "Admin Ward 08 KasbaVishrambaugwada",
        "ndvi": 0.21,
        "ndbi": 0.42,
        "albedo": 0.14
      }
    ]
  }
  ```

---

## 5. SHAP Explainability Endpoints

### Global Feature Importance
- **Method**: `GET`
- **Endpoint**: `/api/shap/global`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "model": "CatBoost Residual Regressor",
    "feature_importance": [
      { "rank": 1, "feature": "wind_speed", "mean_abs_shap": 3.4899, "mean_signed_shap": -1.6008 },
      { "rank": 2, "feature": "era5_u10", "mean_abs_shap": 1.3113, "mean_signed_shap": -0.6025 },
      { "rank": 3, "feature": "NDBI", "mean_abs_shap": 0.8085, "mean_signed_shap": 0.1334 }
    ]
  }
  ```

### Local Coordinate Explanation
- **Method**: `POST`
- **Endpoint**: `/api/shap/local`
- **Request Body**:
  ```json
  {
    "lat": 18.5204,
    "lon": 73.8567
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "explanation": {
      "physics_lst_C": 36.42,
      "base_residual_C": -0.354,
      "predicted_residual_C": 0.882,
      "final_predicted_lst_C": 37.302,
      "ward": "Admin Ward 08 KasbaVishrambaugwada",
      "region_id": "R3",
      "top_heating_drivers": [
        { "feature": "NDBI", "value": "0.42", "shap_value": 0.72, "direction": "heating" }
      ],
      "top_cooling_buffers": [
        { "feature": "wind_speed", "value": "2.8", "shap_value": -0.38, "direction": "cooling" }
      ]
    }
  }
  ```

---

## 6. Reports & Policy Recommendations

### Regional Recommendations
- **Method**: `GET`
- **Endpoint**: `/api/recommendations/:id`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "recommendation_list": [
      {
        "region_id": "R3",
        "severity_level": "Critical Hotspot",
        "mean_predicted_lst_C": 37.28,
        "forecast_minus_2024_C": 1.07,
        "key_drivers": ["NDBI", "impervious_frac", "canyon_hw"],
        "recommended_interventions": [
          {
            "category": "Cool Roofs & High-Albedo Surface Coatings",
            "suggested_intervention": "Apply certified SRI > 78 cool roof coatings.",
            "why_it_helps": "Decreases shortwave solar heat absorption.",
            "expected_direction": "Cooling: 2.0°C - 4.5°C roof surface reduction",
            "confidence": "Very High"
          }
        ]
      }
    ]
  }
  ```

### Markdown Report Download
- **Method**: `GET`
- **Endpoint**: `/api/reports/:id/download`
- **Response**: File attachment `pune_heat_report_<id>.md` (Content-Type: `text/markdown`)

---

## 7. EDAI v6 Endpoints

All are served by the ML service under `/v6/...` and proxied by the backend under `/api/v6/...`
(same path, same query parameters). Responses are JSON unless noted. When an input file is missing the response is
`{"available": false, "error": ...}` rather than an error status.

| Method & path | Parameters | Returns |
|---|---|---|
| `GET /api/v6/status` | — | data / model paths found, file inventory, simulator state |
| `GET /api/v6/holdout-2025` | — | 2025 out-of-sample v6 results: metrics, predicted vs measured percentiles, by season, by region, by date |
| `GET /api/v6/holdout-2025/map` | `max_points`, `season`, `region` | per-cell 2025 means `{lat, lon, pred, obs, err, region, dates}` (municipal area) |
| `GET /api/v6/heatmap/info` | — | per-season colour scale, means, P90, cell MAE / bias / R² |
| `GET /api/v6/heatmap/{season}/{kind}.png` | `season` ∈ Pre-Monsoon, Post-Monsoon, Winter, All; `kind` ∈ predicted, observed, error, comparison; `refresh=true` re-renders | **PNG** raster heatmap on the 100 m grid |
| `GET /api/v6/report` | — | the assessment report as content blocks + Markdown + export list (includes AI analysis / news only if already computed) |
| `GET /api/v6/report.html` | `download=true` for an attachment | **HTML** report, single file with embedded maps; print it to save as PDF |
| `GET /api/v6/report.md` | — | **Markdown** report (attachment) |
| `GET /api/v6/export/tables.zip` | — | **ZIP** of every report table as CSV, incl. 2025 values for each 100 m cell and the plan's treated cells |
| `GET /api/v6/model-vs-actual` | — | each model version vs measured LST on the spatial, temporal and spatio-temporal CV sets |
| `GET /api/v6/validation` | — | CV metrics + ablation, physics coefficients, monotone constraints, interval coverage, ALE, SHAP of the residual |
| `GET /api/v6/heat-stress` | `season` | Gi* hotspot summary, exposure by region / LCZ, clusters |
| `GET /api/v6/hotspot-cells` | `season`, `max_points`, `include_cold` | hotspot / coldspot class per cell |
| `GET /api/v6/heat-index` | `year` | NOAA heat index per Landsat date and per season |
| `GET /api/v6/drivers` | — | grouped driver contributions (°C vs green reference) by region, season, region × season; permutation importance |
| `GET /api/v6/trends` | `year` (optional upper bound) | Theil–Sen + least-squares slopes, year jumps, persistent hot / cool regions |
| `GET /api/v6/seasonal-zones` | `year` | hottest / coldest region per season vs previous year, with history |
| `GET /api/v6/scenarios` | — | blanket scenarios (each option on every suitable cell) |
| `GET /api/v6/plan` | — | optimised plan: cost-vs-cooling curve, chosen budget, plan by region, effect on hotspots |
| `GET /api/v6/plan/placement` | `max_points`, `option`, `region` | intervention placed in each treated cell + single-option estimates |
| `GET /api/v6/simulator/options` | — | options, default parameters, costs, what each idea can / cannot simulate |
| `GET /api/v6/simulator/status` | — | whether the simulator data is loaded |
| `POST /api/v6/simulator/run` | JSON body below | summary, by region, ΔLST histogram, map cells |

**Cooling simulator request** (first call after start-up may wait ~1 min while the model loads):
```json
{
  "options": ["street_trees", "cool_roofs"],
  "overrides": {"cool_roofs": {"albedo_cool": 0.65}},
  "region": "All",
  "priority": "people",
  "coverage_pct": 30,
  "mode": "joint",
  "max_dates": 3
}
```
`options`: street_trees, cool_roofs, green_roofs, parks, water_restore, cool_pavements, ventilation (experimental —
currently predicts slight warming). `priority`: people | hottest | all. `mode`: joint (neighbour spill-over) | own.
`max_dates`: 3 for a fast run, `null` for all season dates. Invalid input returns 422.

### LLM reasoning and news (existing endpoints, behaviour updated)
- `GET /api/recommendations/{run_id}` — cards from the rule-based engine; when an LLM key is set each card also
  gets `llm_diagnosis`, `llm_key_findings`, `llm_priority`, `llm_recommendations`, `llm_model`. The LLM answer is
  cached per prediction (first call 1–3 min on free models; `?refresh=true` to redo).
- `POST /api/news/refresh` — Serper search + LLM extraction in parallel batches; returns `extraction_status`
  (model, batches, failures) and `errors`. Without keys, or on failure, curated events are returned and reported.

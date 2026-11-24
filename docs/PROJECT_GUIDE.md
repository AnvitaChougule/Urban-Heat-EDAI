# Comprehensive Project Guide: Pune Urban Heat Prediction, Analysis & Mitigation Platform

**Project Title**: Optimizing Urban Heat Mitigation and Cooling Strategies via AI/ML  
**Target City**: Pune, Maharashtra, India  
**Target Variable**: Land Surface Temperature (LST, °C)  
**Primary Framework**: Two-Stage Physics-Based Surface Energy Balance + CatBoost Gradient Boosted Residual Correction + TreeSHAP Attribution  

---

> **Update (v6, November 2026).** The app's main engine is now the EDAI v6 physics-informed model; the CatBoost
> pipeline described in much of this guide is kept as a legacy comparison. Data lives in `data/v6/` and is fetched
> with `python scripts/fetch_data.py`; MySQL is optional. See the README (setup, v6 pages),
> `docs/ML_METHODOLOGY.md` §0 (model) and `docs/API_DOCUMENTATION.md` §7 (v6 endpoints).

## 1. Project Introduction
Urban Heat Islands (UHIs) present an escalating public health, ecological, and economic challenge in rapidly expanding metropolitan regions such as Pune, India. Dense urban morphology, extensive non-porous impervious cover, high thermal mass building materials, and the systemic depletion of vegetative canopy significantly elevate surface temperatures relative to rural peripheries.

This project delivers an end-to-end web application that converts an existing Jupyter Notebook-based predictive workflow into a robust, high-performance, full-stack climate intelligence system. The application couples a physical surface energy balance baseline with a trained CatBoost machine learning model to forecast Land Surface Temperature (LST) for **2025**, visualizes heat distribution across **15 PMC municipal wards** and an **8-region spatial grid**, explains localized heating drivers via native **TreeSHAP**, and synthesizes targeted urban heat mitigation strategies.

---

## 2. Problem Statement
Traditional urban heat modeling suffers from two primary limitations:
1. **Purely Empirical Black-Box Models**: Machine learning models trained directly on raw satellite LST often generate physically implausible outputs when extrapolating to future climatic scenarios and struggle to incorporate aerodynamic drag and radiative physics.
2. **Purely Theoretical Physical Models**: First-principles energy balance formulations capture broad radiative balances but under-predict or over-predict localized thermal anomalies caused by complex urban building geometry, street canyon aspect ratios, localized materials, and microclimatic air stagnation.

Furthermore, existing academic machine learning pipelines are confined to static Jupyter Notebooks, inaccessible to urban town planners, municipal corporations, and environmental engineers who require interactive spatial visualizations, instant scenario querying, and data-grounded policy recommendations.

---

## 3. Objectives
- **Preserve Verified ML Methodology**: Faithfully reproduce the two-stage predictive methodology without retraining, simplifying, or modifying the provided CatBoost model (`cb_res_mean.cbm`).
- **Dynamic 2025 Forecasting**: Extrapolate 30 environmental and meteorological features from the 2024 anchor year using vectorized Ordinary Least Squares (OLS) per-cell historical trends over 2020–2024.
- **Physical Surface Energy Balance**: Calculate theoretical Land Surface Temperature ($T_{s,\text{phys}}$) from solar irradiance, downward longwave radiation, aerodynamic resistance ($r_a$), and evaporative latent fractions ($f_{\text{evap}}$).
- **Residual Correction**: Predict the microclimatic residual ($\Delta T_s$) using CatBoost, achieving $R^2 = 0.8903$ and $\text{MAE} = 1.48^\circ\text{C}$ (vs $R^2 = 0.5428$ for physics-only).
- **Exact Explainability**: Compute native CatBoost TreeSHAP values for all features with verified mathematical additivity.
- **Full-Stack Architecture**: Implement a decoupled, high-performance system comprising a **React + Tailwind + Leaflet** frontend, a **Node.js + Express** API gateway with JWT security and MySQL persistence, and a **Python FastAPI** microservice for ML and Parquet querying.

---

## 4. System Architecture

```mermaid
flowchart TD
    User["User Browser / Client"] -->|"HTTPS / REST"| ReactApp["React 18 + Vite + Tailwind CSS Frontend"]
    ReactApp -->|"REST API / JWT"| ExpressBackend["Node.js + Express Backend Gateway (:5000)"]
    ExpressBackend -->|"mysql2 / Pool"| MySQLDB[("MySQL 8.0+ Database\n(Users, Runs, Summaries)")]
    ExpressBackend -->|"HTTP / Axios (:8000)"| FastAPIService["Python FastAPI ML Service (:8000)"]
    
    subgraph PythonMLService ["Python FastAPI Machine Learning Microservice"]
        FastAPIService --> DataLoader["Data Loader & Columnar Parquet Query"]
        FastAPIService --> Forecaster["2025 Trend Extrapolator (OLS Slope)"]
        FastAPIService --> PhysicsModel["Physics Energy Balance (Ts_phys)"]
        FastAPIService --> CatBoostModel["CatBoost Residual Inferrer (cb_res_mean.cbm)"]
        FastAPIService --> TreeSHAP["CatBoost TreeSHAP Engine"]
        FastAPIService --> GeoSpatial["Geospatial Ward & Regional Partitioning"]
        FastAPIService --> Recommendations["Targeted Mitigation Engine"]
    end
    
    DataLoader --> ParquetData[("data/v6/dataset/pune_dataset.parquet\n3.58M rows, 91 columns")]
    CatBoostModel --> ModelBinary[("data/cb_res_mean.cbm\n508 Trees, 68 Features")]
    GeoSpatial --> GeoJSON[("data/pune-admin-wards_2017.geojson\n15 PMC Municipal Wards")]
    PhysicsModel --> ModelSummary[("data/pune_v6_model_summary.json\nPhysics Params & Benchmark")]
```

---

## 5. Technology Stack

### Frontend
- **React.js 18.3**: Declarative UI component library
- **Vite 5.4**: Lightning-fast build and development tooling
- **Tailwind CSS 3.4**: Responsive, climate-intelligence design system
- **React Router 6.24**: Client-side routing and protected routes
- **Axios 1.7**: HTTP client with JWT interceptors
- **Leaflet & React Leaflet 4.2**: High-performance interactive maps with GeoJSON boundary clipping
- **Recharts 2.15**: Interactive charting for thermal distributions, historical trajectories, and SHAP rankings
- **Lucide React**: Modern iconography

### Backend
- **Node.js 22.x & Express.js 4.19**: REST API gateway, route orchestration, and proxying
- **JWT (`jsonwebtoken`)**: Stateless token-based user authentication
- **bcryptjs**: Salted password hashing (cost factor 10)
- **mysql2**: Asynchronous connection pooling with automatic fallback storage

### Machine Learning Service
- **Python 3.12**: Core execution runtime
- **FastAPI & Uvicorn**: High-concurrency ASGI web framework
- **CatBoost 1.2+**: Gradient boosted decision tree residual correction and TreeSHAP inference
- **PyArrow 26.0**: Columnar Parquet memory mapping and zero-copy slicing
- **Pandas 2.2 & NumPy 2.2**: Vectorized math and OLS group aggregations
- **Shapely 2.2 & GeoPandas 1.2**: Geospatial point-in-polygon assignment for 15 Pune wards

### Database
- **MySQL 8.0+**: Transactional persistence for application users, prediction run audit logs, regional summary statistics, saved user analyses, and preferences.

---

## 6. Complete Folder Structure

```
Pune_Urban_Heat_WebApp/
│
├── data/
│   ├── pune_dataset.parquet              # 3.58M rows x 91 columns (547 MB compressed)
│   ├── cb_res_mean.cbm                   # Trained CatBoost residual correction model (508 trees)
│   ├── pune_v6_model_summary.json        # Calibrated physics coefficients and benchmark metrics
│   └── pune-admin-wards_2017.geojson     # PMC 15 administrative municipal wards boundary
│
├── reference/
│   └── EDAI_Pune_2025_Forecast_CatBoost_SHAP_LangGraph_Gradio_FIXED_v2.ipynb
│
├── database/
│   ├── schema.sql                        # Complete DDL script (5 tables, indexes, constraints)
│   ├── seed.sql                          # Development seed records (users, baseline runs)
│   └── README.md                         # Database setup and execution instructions
│
├── docs/
│   ├── PROJECT_GUIDE.md                  # Comprehensive 36-section technical documentation
│   ├── NOTEBOOK_ANALYSIS.md              # Cell-by-cell notebook analysis & extraction report
│   ├── ML_METHODOLOGY.md                 # Complete mathematical and biophysical derivations
│   ├── API_DOCUMENTATION.md              # REST API endpoint reference and payloads
│   ├── DATABASE_DESIGN.md                # Relational schema architecture and data dictionary
│   └── TESTING_REPORT.md                 # Validation and integration test execution report
│
├── ml-service/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py                     # Environment variables and path resolution
│   │   ├── model_loader.py               # Singleton loader for CatBoost model and summary
│   │   ├── data_loader.py                # Zero-copy Parquet reader with quality filtering
│   │   ├── preprocessing.py              # Biophysical index bounds and morphological imputation
│   │   ├── physics_model.py              # Linearized surface energy balance (Ts_phys)
│   │   ├── forecasting.py                # Vectorized 2020-2024 OLS dynamic feature forecasting
│   │   ├── prediction.py                 # Hybrid pipeline orchestrator (Ts_phys + Residual)
│   │   ├── shap_analysis.py              # Native TreeSHAP computation and additivity validation
│   │   ├── environmental_analysis.py     # Pearson correlations and decile distribution curves
│   │   ├── regional_analysis.py          # 8-region spatial grid and 15 PMC ward aggregations
│   │   ├── recommendations.py            # Grounded urban cooling intervention engine
│   │   ├── langgraph_workflow.py         # Two-phase diagnostic and policy workflow
│   │   ├── report_generator.py           # Markdown and CSV report exporter
│   │   └── main.py                       # FastAPI application and route endpoints
│   ├── requirements.txt                  # Python dependencies
│   ├── .env.example                      # ML environment template
│   └── .env                              # ML local configuration
│
├── backend/
│   ├── src/
│   │   ├── config/
│   │   │   └── db.js                     # MySQL2 pool with resilient in-memory fallback
│   │   ├── middleware/
│   │   │   └── auth.js                   # JWT token verification and optional auth
│   │   ├── services/
│   │   │   └── mlClient.js               # Axios HTTP client connecting to FastAPI (:8000)
│   │   ├── controllers/
│   │   │   ├── authController.js         # Register, login, profile retrieval
│   │   │   ├── dashboardController.js    # Executive statistical aggregations
│   │   │   ├── datasetController.js      # Parquet metadata, years, regions, pagination
│   │   │   ├── predictionController.js   # Background run trigger, status, map data
│   │   │   ├── shapController.js         # Global rankings and local point explanations
│   │   │   ├── environmentController.js  # Correlations and decile curve queries
│   │   │   ├── recommendationController.js # Regional mitigation interventions
│   │   │   └── reportController.js       # Report markdown retrieval and file download
│   │   └── routes/
│   │       ├── authRoutes.js
│   │       ├── dashboardRoutes.js
│   │       ├── datasetRoutes.js
│   │       ├── predictionRoutes.js
│   │       ├── shapRoutes.js
│   │       ├── environmentRoutes.js
│   │       ├── recommendationRoutes.js
│   │       └── reportRoutes.js
│   ├── server.js                         # Express entrypoint
│   ├── package.json
│   ├── .env.example
│   └── .env
│
├── frontend/
│   ├── public/
│   │   └── data/
│   │       └── pune-admin-wards_2017.geojson # Static copy for Leaflet vector layer
│   ├── src/
│   │   ├── components/
│   │   │   ├── Sidebar.jsx               # Navigation bar with climate intelligence branding
│   │   │   ├── Navbar.jsx                # Top status bar, breadcrumb, and user pill
│   │   │   ├── StatCard.jsx              # Reusable metric card with icons and trends
│   │   │   └── HeatLegend.jsx            # Six-tier temperature scale (<28°C to >42°C)
│   │   ├── context/
│   │   │   └── AuthContext.jsx           # JWT session state and authentication hooks
│   │   ├── services/
│   │   │   └── api.js                    # Axios client connecting to Express (:5000)
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx             # Executive heat dashboard with Recharts
│   │   │   ├── HeatMap.jsx               # Interactive Leaflet map with 15 wards & points
│   │   │   ├── Predictions.jsx           # Prediction trigger with real-time progress bar
│   │   │   ├── HistoricalExplorer.jsx    # Parquet records table with pagination & CSV export
│   │   │   ├── ShapExplainability.jsx    # Global TreeSHAP bar chart & coordinate explainer
│   │   │   ├── EnvironmentalAnalysis.jsx # Pearson correlations & decile response curves
│   │   │   ├── MitigationRecommendations.jsx # Actionable cooling strategies by ward
│   │   │   ├── Reports.jsx               # Markdown report viewer & download center
│   │   │   ├── ModelInfo.jsx             # Architecture specs, parameters, & formulas
│   │   │   ├── UserProfile.jsx           # User credentials, role, & preferences
│   │   │   ├── Login.jsx                 # User sign-in with preset seed credentials
│   │   │   └── Register.jsx              # User registration
│   │   ├── App.jsx                       # React Router configuration & Protected Routes
│   │   ├── main.jsx                      # Vite entrypoint
│   │   └── index.css                     # Tailwind CSS and Leaflet overrides
│   ├── index.html
│   ├── vite.config.js                    # Vite configuration with /api reverse proxy
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── package.json
│
├── validate_ml_service.py                # Standalone validation test comparing ML with notebook
├── run_e2e_verification.py               # End-to-end integration test of all services and APIs
└── README.md                             # Root quickstart and execution manual
```

---

## 7. Description of Important Files
- `data/v6/dataset/pune_dataset.parquet`: Historical dataset containing 3,584,448 rows (597,408 rows/year across 2020–2025) and 91 variables derived from Sentinel-2, Landsat, ERA5 reanalysis, and WorldCover.
- `data/cb_res_mean.cbm`: CatBoost binary model trained on GPU (508 symmetric decision trees, depth 7, RMSE loss) predicting residual temperature deviations ($\Delta T_s$).
- `data/pune_v6_model_summary.json`: Metadata catalog specifying exact feature order, categorical column definitions, learned physics constants, and model accuracy benchmarks.
- `data/pune-admin-wards_2017.geojson`: PMC boundary polygons for the 15 official municipal wards of Pune.
- `ml-service/app/physics_model.py`: Implements the linearized surface energy balance equation calculating $T_{s,\text{phys}}$ in Celsius.
- `ml-service/app/forecasting.py`: Vectorized per-cell Ordinary Least Squares slope generator extrapolating 2025 conditions from 2024 anchor data.
- `ml-service/app/shap_analysis.py`: Native CatBoost TreeSHAP calculation executing in batches of 5,000 with exact additivity validation.

---

## 8. Dataset Description
- **Total Records**: 3,584,448 rows
- **Columns**: 91 attributes
- **Temporal Span**: 2020 through 2025 (597,408 records per annual cycle)
- **Coordinate System**: WGS84 (`lat`, `lon`) and Projected (`x`, `y`, `row`, `col`)
- **Spatial Resolution**: High-resolution raster extraction corresponding to Pune municipal boundary (~100m to 300m equivalent grid)
- **Target Variable**: `LST` (Land Surface Temperature in degrees Celsius)
- **Quality Flags**: `usable` (boolean mask) and `valid_frac` (fraction of cloud-free observations $\ge 0.60$)

---

## 9. Dataset Columns and Data Types

| Category | Representative Columns | Data Type | Description |
|---|---|---|---|
| **Target** | `LST` | float64 | Land Surface Temperature (°C) |
| **Spatiotemporal** | `cell_id`, `year`, `season`, `lat`, `lon` | int64, string, float64 | Pixel identifier, observation year, meteorological season, coordinates |
| **Quality** | `usable`, `valid_frac` | bool, float64 | Data quality filter mask, cloud-free fraction |
| **Meteorology (ERA5)** | `era5_t2m`, `era5_td2m`, `era5_u10`, `era5_v10`, `era5_ssrd_wm2`, `era5_strd_wm2`, `wind_speed`, `rh` | float64 | 2m air temp, dewpoint, 10m wind vectors, solar shortwave, downward longwave, wind speed, humidity |
| **Spectral Indices** | `NDVI`, `NDBI`, `MNDWI`, `albedo`, `s2_ndvi_dry` | float64 | Vegetation index, built-up index, water index, solar surface reflectance |
| **Land Cover (WorldCover)** | `wc_tree`, `wc_grass`, `wc_water`, `wc_built`, `wc_bare`, `wc_shrub` | float64 | Fractional canopy and ground cover |
| **Urban Morphology** | `canyon_hw`, `frontal_area_index`, `svf_ground`, `street_width_m`, `bldg_frac`, `h_mean`, `volume_density` | float64 | Street canyon aspect ratio, sky view factor, building height, density |
| **Categorical** | `season`, `region_id`, `lcz` | string / category | Season, spatial region, Local Climate Zone classification |

---

## 10. Data Preprocessing
Executed prior to inference:
1. **Spectral Bounds Clamping**: `NDVI`, `NDBI`, `MNDWI` values $<-1.0$ or $>1.0$ are replaced with `NaN`.
2. **Albedo Clipping**: `albedo` is clipped to the physical range $[0.0, 1.0]$.
3. **Morphology Imputation**:
   - `ob_height`: If missing and building fraction $\le 10^{-6}$, imputed to $0.0$.
   - `street_width_m`: Imputed to $100.0\text{ m}$.
   - `svf_ground`: Imputed to $0.9715$ (unobstructed sky view baseline).
   - `canyon_hw`, `h_std`: Imputed to $0.0$.
4. **Categorical Imputation**: Missing values in `lcz`, `region_id`, and `season` are mapped to the sentinel string `"MISSING"`.
5. **Quality Filtering**: Rows missing required numerical physics inputs or model features are eliminated from inference.

---

## 11. Physics-Based LST Methodology ($T_{s,\text{phys}}$)
The physics baseline solves a linearized surface energy balance equation:
$$T_{s,\text{phys}} = T_{a,\text{C}} + \frac{\text{absorbed\_sw} + \text{net\_lw} + \text{latent}}{\text{denom}}$$

### Core Equations:
1. **Air Temperature**:
   $$T_{a,\text{K}} = T_{a,\text{C}} + 273.15 \quad (\text{where } T_{a,\text{C}} = \text{era5\_t2m})$$
2. **Surface Aerodynamic Resistance ($r_a$, $\text{s}\cdot\text{m}^{-1}$)**:
   $$\text{wind} = \max(\text{wind\_speed}, 0.1)$$
   $$\text{morph} = 0.5 \cdot \max(\text{canyon\_hw}, 0) + 0.5 \cdot \max(\text{frontal\_area\_index}, 0)$$
   $$r_a = \max\left(\frac{a_{\text{drag}}}{\text{wind} \cdot (1 + c_{\text{morph}} \cdot \text{morph})}, 5.0\right)$$
3. **Evaporative Fraction ($f_{\text{evap}}$)**:
   $$f_{\text{evap}} = \text{clip}(c_{\text{tree}} \cdot \text{wc\_tree} + c_{\text{grass}} \cdot \text{wc\_grass} + c_{\text{water}} \cdot \text{wc\_water}, 0.0, 0.95)$$
4. **Radiative Fluxes ($\text{W}\cdot\text{m}^{-2}$)**:
   $$\text{absorbed\_sw} = (1 - \text{albedo}) \cdot \text{era5\_ssrd\_wm2}$$
   $$\text{net\_lw} = \text{emissivity} \cdot \text{era5\_strd\_wm2} - \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^4$$
   $$\text{latent} = -f_{\text{evap}} \cdot \max(\text{absorbed\_sw} + \text{net\_lw}, 0)$$
5. **Linearized Denominator**:
   $$\text{denom} = \max\left(4 \cdot \text{emissivity} \cdot \sigma \cdot T_{a,\text{K}}^3 + \frac{\rho c_p}{r_a}, 10^{-6}\right)$$

### Physical & Calibrated Constants:
- $\sigma = 5.670374419 \times 10^{-8} \ \text{W}\cdot\text{m}^{-2}\cdot\text{K}^{-4}$
- $\rho c_p = 1225.0 \ \text{J}\cdot\text{m}^{-3}\cdot\text{K}^{-1}$
- $c_{\text{tree}} = 0.6903228$
- $c_{\text{grass}} = 0.2445503$
- $c_{\text{water}} = 0.9499999$
- $a_{\text{drag}} = 59.161784$
- $c_{\text{morph}} = 1.143123$

---

## 12. CatBoost Residual Model
- **File**: `data/cb_res_mean.cbm`
- **Objective**: Predicts the residual temperature correction:
  $$\Delta T_s = LST_{\text{observed}} - T_{s,\text{phys}}$$
- **Trees**: 508 symmetric decision trees
- **Max Depth**: 7
- **Learning Rate**: 0.04
- **Loss Function**: RMSE
- **Input Features**: Exactly 68 features matching `pune_v6_model_summary.json`
- **Categoricals**: `["season", "region_id", "lcz"]`

---

## 13. Final Prediction Formula
$$\text{Final Predicted LST } (^\circ\text{C}) = T_{s,\text{phys}} + \Delta T_s$$

---

## 14. 2025 Forecasting Methodology
To predict 2025 conditions without future target leakage, the system operates in **Mode A**:
1. Filters historical observations from 2020 through 2024.
2. Extracts the **2024 anchor record** for all active spatial cells.
3. Computes pixel-level annual Ordinary Least Squares (OLS) drift slopes across the 30 dynamic features grouped by `(cell_id, season)`:
   $$\text{slope} = \frac{n \sum (t \cdot Y) - (\sum t)(\sum Y)}{n \sum t^2 - (\sum t)^2}$$
4. For cells with $n < 2$ historical observations, imputes the global median slope for that feature across Pune.
5. Extrapolates 2025 values:
   $$Y_{2025} = Y_{2024} + \text{slope}$$

---

## 15. SHAP Explainability
- **Algorithm**: Native CatBoost TreeSHAP (`get_feature_importance(type="ShapValues")`)
- **Additivity Property**:
  $$\phi_0 + \sum_{j=1}^{68} \phi_{i,j} = \Delta T_{s,i}$$
  Validated on test sets with Mean Absolute Error $< 10^{-6} \ ^\circ\text{C}$.
- **Attribution Interpretation**: SHAP quantifies how features alter the residual correction relative to the city-wide base expected residual ($\phi_0$). It represents model feature attribution, not physical causation.

---

## 16. Environmental Analysis
Evaluates empirical correlations and decile response curves between Land Surface Temperature and key biophysical indicators:
- **Cooling Buffers**: High negative correlation with `NDVI` ($r \approx -0.71$), `wc_tree` ($r \approx -0.64$), and `wind_speed` ($r \approx -0.52$).
- **Heating Drivers**: High positive correlation with `NDBI` ($r \approx +0.68$), `impervious_frac` ($r \approx +0.61$), and `bldg_frac` ($r \approx +0.49$).

---

## 17. Geographical Visualization
- **Leaflet Integration**: Uses CartoDB dark basemaps with high-contrast temperature color ramp:
  - $<28^\circ\text{C}$: Blue
  - $28^\circ\text{C} - 32^\circ\text{C}$: Cyan
  - $32^\circ\text{C} - 35^\circ\text{C}$: Emerald Green
  - $35^\circ\text{C} - 38^\circ\text{C}$: Amber Orange
  - $38^\circ\text{C} - 42^\circ\text{C}$: Bright Red
  - $>42^\circ\text{C}$: Deep Crimson
- **Administrative Overlay**: 15 Pune Municipal Corporation (PMC) ward polygons loaded from `pune-admin-wards_2017.geojson`.
- **Interactive Tooltips**: Click any point or ward boundary to inspect coordinates, final LST, physics baseline, residual, and biophysical indices (`NDVI`, `NDBI`, `albedo`).

---

## 18. Mitigation Recommendations
Structured into 6 actionable urban planning domains aligned with the PMC Climate Action Plan:
1. **Urban Greening & Tree Canopy Expansion** (Neem, Peepal, Banyan along roadways and pocket parks)
2. **Cool Roofs & High-Albedo Surfaces** (Certified high-SRI $>78$ reflective coatings on rooftops)
3. **Permeable Pavements & Water-Sensitive Urban Design** (Porous interlocking concrete pavers and bioswales)
4. **Urban Ventilation Corridors** (Preservation of natural wind channels from Western Ghats)
5. **Blue Infrastructure & Riparian Buffer Restoration** (Mula-Mutha river and urban lake rejuvenation)
6. **Heat Action Plan & Vulnerable Ward Shading** (Cooling centers and pedestrian shading)

---

## 19. React Frontend Architecture
Located in `frontend/`:
- `src/main.jsx`: Vite application mount.
- `src/App.jsx`: Main routing table with ProtectedRoute wrappers and global sidebar layout.
- `src/context/AuthContext.jsx`: Provides authenticated user profile and JWT token storage in `localStorage`.
- `src/services/api.js`: Centralized Axios API client configured with `/api` reverse proxy and authorization headers.
- `src/pages/`: 12 distinct pages covering all platform capabilities.

---

## 20. Node.js Backend Architecture
Located in `backend/`:
- `server.js`: Express HTTP server running on port `5000`.
- `src/config/db.js`: MySQL2 asynchronous connection pool with resilient in-memory fallback store.
- `src/middleware/auth.js`: JWT token verification middleware.
- `src/services/mlClient.js`: HTTP client communicating with Python FastAPI microservice on port `8000`.
- `src/controllers/`: Controllers handling authentication, dashboard metrics, dataset pagination, and predictions.
- `src/routes/`: Express route definitions.

---

## 21. Python ML Service Architecture
Located in `ml-service/`:
- `app/main.py`: FastAPI server running on ASGI port `8000`.
- `app/config.py`: Environment configuration and directory path resolution.
- `app/model_loader.py`: Singleton model manager caching CatBoost binary weights.
- `app/data_loader.py`: Parquet reader with zero-copy columnar selection.
- `app/physics_model.py`: Physics baseline equation calculator.
- `app/forecasting.py`: Vectorized OLS trend extrapolator.
- `app/prediction.py`: Full end-to-end inference coordinator.
- `app/shap_analysis.py`: Batch TreeSHAP calculator.
- `app/regional_analysis.py`: Spatial grid and ward aggregator.
- `app/recommendations.py`: Evidence-based cooling intervention engine.

---

## 22. MySQL Database Design
Designed for application state, users, and audit metadata without storing large multi-gigabyte geospatial datasets in relational tables.
- **Database Name**: `pune_urban_heat`
- **Charset**: `utf8mb4`
- **Engine**: `InnoDB`

---

## 23. Database Table Descriptions
1. `users`: Stores user credentials, hashed passwords (`bcrypt`), system roles (`admin`, `researcher`, `planner`, `viewer`), and organizations.
2. `prediction_runs`: Records prediction job lifecycle (`pending`, `processing`, `completed`, `failed`), progress percentage, execution time, and output file paths.
3. `prediction_summaries`: Stores aggregated statistics (mean, median, std, min, max, $P_{10}$, $P_{90}$, physics baseline, residual) per spatial region and ward.
4. `saved_analyses`: Allows users to persist custom dashboard filters, notes, and favorite regional configurations.
5. `user_preferences`: Stores UI theme, default map layers, and preferred temperature units.

---

## 24. API Endpoints

### Authentication
- `POST /api/auth/register`: Create user account
- `POST /api/auth/login`: Authenticate and receive JWT token
- `GET /api/auth/me`: Get current authenticated user profile

### Dashboard & Datasets
- `GET /api/dashboard/overview`: High-level metrics, regional distributions, and trajectory
- `GET /api/dataset/metadata`: Schema, column types, row counts
- `GET /api/dataset/years`: Historical year coverage and counts
- `GET /api/dataset/regions`: 8-region spatial list and 15 PMC wards
- `GET /api/dataset/records`: Filtered and paginated Parquet records

### Predictions & Spatial Maps
- `POST /api/predictions/run`: Start asynchronous prediction job
- `GET /api/predictions`: List previous prediction executions
- `GET /api/predictions/:id/status`: Check background job progress
- `GET /api/predictions/:id/summary`: Retrieve regional summary table
- `GET /api/predictions/:id/map-data`: Retrieve vector points for Leaflet map

### Explainability & Policy
- `GET /api/shap/global`: Global feature importance ranking
- `POST /api/shap/local`: Local waterfall breakdown for specific coordinate
- `GET /api/environment/overview`: Feature correlation matrix
- `GET /api/environment/correlation`: Decile response curves
- `GET /api/recommendations/:id`: Evidence-grounded cooling strategies
- `GET /api/reports/:id`: Markdown assessment report
- `GET /api/reports/:id/download`: Downloadable Markdown report file

---

## 25. Request and Response Examples

### Prediction Run Trigger
**Request**:
```http
POST /api/predictions/run HTTP/1.1
Content-Type: application/json
Authorization: Bearer <TOKEN>

{
  "target_year": 2025,
  "anchor_year": 2024,
  "sample_frac": 0.10,
  "compute_shap": true
}
```

**Response**:
```json
{
  "success": true,
  "job_id": "run_2025_a1b2c3d4",
  "status": "pending",
  "message": "Prediction job run_2025_a1b2c3d4 launched in background for year 2025"
}
```

### Local SHAP Coordinate Query
**Request**:
```http
POST /api/shap/local HTTP/1.1
Content-Type: application/json

{
  "lat": 18.5204,
  "lon": 73.8567
}
```

**Response**:
```json
{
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
    { "feature": "wind_speed", "value": "2.8 m/s", "shap_value": -0.38, "direction": "cooling" }
  ]
}
```

---

## 26. Authentication Mechanism
Authentication uses industry-standard stateless **JSON Web Tokens (JWT)**:
1. User supplies credentials (`emailOrUsername` and `password`).
2. Server validates password hash using `bcryptjs.compare`.
3. Server signs JWT token containing user ID, username, and role with HMAC SHA-256 (`JWT_SECRET`).
4. Frontend stores token in `localStorage` and automatically attaches `Authorization: Bearer <TOKEN>` to subsequent requests via Axios interceptors.

---

## 27. Environment Variables

### Backend (`backend/.env`)
```env
PORT=5000
NODE_ENV=development
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=pune_urban_heat
JWT_SECRET=super_secret_jwt_key_pune_urban_heat_2025_mitigation
JWT_EXPIRES_IN=7d
ML_SERVICE_URL=http://localhost:8000
```

### ML Service (`ml-service/.env`)
```env
HOST=127.0.0.1
PORT=8000
DEBUG=false
# DATASET_PATH=../data/v6/dataset/pune_dataset.parquet   (found automatically)
# MODEL_PATH=../data/cb_res_mean.cbm   (found automatically)
MODEL_SUMMARY_PATH=../data/pune_v6_model_summary.json
BOUNDARY_PATH=../data/pune-admin-wards_2017.geojson
ANCHOR_YEAR=2024
FORECAST_YEAR=2025
GROQ_API_KEY=
OPENROUTER_API_KEY=
SERPER_API_KEY=
```

---

## 28. Installation Instructions

### Step 1: Python Virtual Environment & ML Dependencies
Open PowerShell in the project root:
```powershell
python -m venv ml-service\venv
.\ml-service\venv\Scripts\pip install -r ml-service\requirements.txt
```

### Step 2: Node.js Backend Dependencies
```powershell
cd backend
npm install
cd ..
```

### Step 3: React Frontend Dependencies
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## 29. Running the Complete Application

To run the complete system locally, start the three services in separate terminals in this exact order:

### Terminal 1: Python ML Microservice
```powershell
$env:PYTHONPATH="ml-service"
.\ml-service\venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(Confirms online at `http://127.0.0.1:8000/health`)*

### Terminal 2: Node.js Express Backend
```powershell
cd backend
node server.js
```
*(Confirms online at `http://localhost:5000/api/health`)*

### Terminal 3: React Frontend Web App
```powershell
cd frontend
npm run dev
```
*(Open browser at `http://localhost:3000`)*

---

## 30. Prediction Execution
1. Navigate to **Prediction Engine** in the sidebar.
2. Select target horizon (**2025 Forecast**).
3. Select sampling density (**10% Standard** for evaluation or **100% Full**).
4. Click **Execute Prediction Pipeline**.
5. Observe real-time progress as dynamic features are trended, physics baselines are computed, and CatBoost residuals are predicted.
6. Inspect output percentiles ($P_{10}, P_{90}$) and regional summary tables.

---

## 31. SHAP Execution
1. Navigate to **SHAP Explainability** in the sidebar.
2. Review the **Global Feature Importance** bar chart to identify city-wide drivers of residual heat.
3. Use the **Local Point Explanation** tool to input specific coordinates or click on the map to see the exact additive feature waterfall.

---

## 32. Report Generation
1. Navigate to **Reports & Export** in the sidebar.
2. Review the structured Markdown assessment detailing executive metrics, regional heat distributions, and policy recommendations.
3. Click **Download Markdown Report** to export `pune_2025_heat_mitigation_report.md`.

---

## 33. Testing
Execute the automated test suites:
- **ML Validation Test**:
  ```powershell
  .\ml-service\venv\Scripts\python validate_ml_service.py
  ```
  Verifies CatBoost tree counts, physics calculations, CatBoost residual predictions, spatial mapping, and TreeSHAP additivity.
- **End-to-End Integration Suite**:
  ```powershell
  .\ml-service\venv\Scripts\python run_e2e_verification.py
  ```
  Launches services and validates all REST endpoints.

---

## 34. Known Limitations
- Predictions for 2025 represent model-derived trend forecasts, not measured radiometer observations.
- SHAP values quantify feature attribution within the residual model; they do not establish direct empirical causation.
- Point-in-polygon ward mapping is constrained by the 15 PMC ward geometry from 2017.

---

## 35. Future Improvements
- Vector tile server (e.g., Martin or Tegola) for rendering all 3.58M points simultaneously at 60 FPS.
- Scenario simulation sliders allowing users to simulate the thermal cooling impact of increasing tree canopy by $10\%$ or applying cool roofs to $30\%$ of building area.

---

## 36. Troubleshooting
- **Port In Use (5000 or 8000)**: Terminate any orphaned node/python processes via PowerShell:
  ```powershell
  Stop-Process -Name node -Force
  Stop-Process -Name python -Force
  ```
- **MySQL Connection Warning**: The backend automatically uses its resilient in-memory store if MySQL is not running locally.
- **Missing Module in Python**: Ensure `PYTHONPATH="ml-service"` is set before launching Uvicorn.

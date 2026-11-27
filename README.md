# Pune Urban Heat Prediction, Analysis & Mitigation Web Application

A full-stack climate intelligence platform for Pune, Maharashtra: 100 m land-surface temperature (LST) maps, heat
hotspots and exposure, quantified heat drivers, a physics-informed ML model, a live cooling simulator and a
budget-constrained cooling plan, with LLM reasoning and live news on top.

The core is the **EDAI v6 physics-informed model**:
$$\text{LST} = \text{date level} + \underbrace{(T_{s,\text{phys}} - \overline{T_{s,\text{phys}}})}_{\text{energy balance}} + \underbrace{\Delta T_s}_{\text{monotone XGBoost residual}}$$

---

## 🚀 Key Features

- **Physics-informed v6 model** — fitted surface energy balance plus a monotone-constrained XGBoost residual
  (more trees, water or wind can never predict warmer). **2025 out-of-sample** (trained 2020–2024): MAE 1.22 °C,
  R² 0.926, P90 45.3 °C vs 45.7 °C measured; strict test with unseen 2 km blocks R² 0.907.
- **Heat Map** — exact 100 m raster heatmaps per season (predicted, measured, error), interactive cell map clipped
  to the 15 PMC wards.
- **Hotspots & Exposure** — Getis-Ord Gi* persistent hotspots, residents exposed by region and climate zone,
  hotspot clusters, NOAA heat index per Landsat date.
- **Heat Drivers (°C)** — grouped contributions (vegetation, land cover, surface radiation, water, morphology…)
  versus tree-covered reference cells, with 90 % ranges.
- **Cooling Simulator** — edit land cover, roofs, pavements or building form on chosen cells and re-run the model:
  ΔLST map with 80 % range, extrapolation flags, neighbour spill-over, placeholder costs.
- **Optimal Plan** — cost vs cooling curve, per-cell placement map, plan by region, effect on hotspots.
- **Trends & Seasonal Zones** — Theil–Sen trends 2020–2025, year-jump flags, hottest / coldest regions per season.
- **Model Validation** — temporal and spatial-block CV, ablation, interval coverage, ALE, model vs actual.
- **Reports & export** — the full assessment as a printable report (HTML / PDF, Markdown), all tables as a CSV ZIP
  (including every 100 m cell) and every heatmap as PNG.
- **LLM reasoning & live news** — OpenRouter (free models, with fallback) or Groq; Serper news search. Optional:
  without keys the app uses a rule-based engine and curated events.
- **Legacy CatBoost pipeline** — kept for comparison (Prediction Engine, SHAP pages). Its "2025 forecast" replays
  2024's weather and over-states the hottest 10 % by ~5 °C, so 2025 numbers come from v6.
- **Authentication** — JWT + bcrypt. Runs on a built-in in-memory store; **MySQL is optional**.

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS, React Router, React Leaflet, Recharts, Lucide Icons |
| **Backend** | Node.js 22, Express.js, JWT, bcryptjs, Axios (mysql2 only if MySQL is enabled) |
| **ML Service** | Python 3.12, FastAPI, XGBoost (v6), CatBoost (legacy), SciPy, PyArrow, Pandas, GeoPandas, Matplotlib |
| **Storage** | Parquet / JSON files in `data/` (fetched with `scripts/fetch_data.py`); optional MySQL 8 |

---

## 📁 Project Structure

```
Pune_Urban_Heat_WebApp/
│
├── data/                                 # Data (large files come from scripts/fetch_data.py)
│   ├── cb_res_mean.cbm                   # Legacy CatBoost residual model (508 trees)        [fetched]
│   ├── pune_v6_model_summary.json        # Legacy model physics parameters & metrics
│   ├── pune-admin-wards_2017.geojson     # 15 PMC administrative wards
│   └── v6/
│       ├── MANIFEST.json                 # file list + SHA-256 of every data file (in git)
│       ├── dataset/                      # pune_dataset.parquet (3.58M cell x date rows), static layer, scenes [fetched]
│       ├── model/                        # v6 physics + monotone XGBoost (q10/q50/q90, 5 CV folds), CV metrics, drivers, cv_predictions [fetched]
│       └── outputs/                      # hotspots, exposure, scenarios, optimised plan, cell options, heat index [fetched]
│
├── scripts/
│   ├── fetch_data.py                     # download + verify + unpack the data (GitHub Release)
│   └── package_data.py                   # maintainers: build the data zip + MANIFEST.json
│
├── reference/
│   └── EDAI_Pune_2025_Forecast_CatBoost_SHAP_LangGraph_Gradio_FIXED_v2.ipynb
│
├── database/
│   ├── schema.sql                        # DDL script creating pune_urban_heat DB
│   ├── seed.sql                          # Development seed records
│   └── README.md                         # Database setup manual
│
├── ml-service/                           # Python FastAPI Machine Learning Microservice (:8000)
│   ├── app/                              # Modular prediction, physics, SHAP, and report modules
│   └── requirements.txt
│
├── backend/                              # Node.js Express API Gateway (:5000)
│   ├── src/                              # Controllers, routes, middleware, and ML client
│   └── server.js
│
├── frontend/                             # React + Vite + Tailwind SPA (:3000)
│   ├── src/                              # 18 pages (6 v6 pages) & shared components
│   └── vite.config.js
│
├── docs/                                 # Comprehensive Documentation
│   ├── PROJECT_GUIDE.md                  # Complete 36-section project manual
│   ├── NOTEBOOK_ANALYSIS.md              # Technical extraction report from notebook
│   ├── ML_METHODOLOGY.md                 # Mathematical & biophysical formulations
│   ├── API_DOCUMENTATION.md              # Complete REST endpoint specifications
│   ├── DATABASE_DESIGN.md                # ER diagram and data dictionary
│   └── TESTING_REPORT.md                 # Test execution logs and results
│
├── validate_ml_service.py                # 10-step ML pipeline validation test
└── run_e2e_verification.py               # Automated end-to-end integration test suite
```

---

## ⚡ Quickstart Guide (Local Execution on Windows)

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.12)
- Node.js 18+ (tested on Node v22.19)
- npm 9+
- MySQL 8.0+ is **not needed** (optional, see step 4)

---

### 2. Get the Data (required, ~790 MB download)
The dataset and trained models are too large for git; they are published as a zip on the repository's
GitHub Release (tag `data-v1`). From the repository root:
```powershell
python scripts/fetch_data.py
```
This downloads the zip, checks every file against `data/v6/MANIFEST.json` (SHA-256) and unpacks it into `data/`.
Already have the zip? `python scripts/fetch_data.py --zip <path-to>/urban-heat-edai-data-v1.zip`.
Check an existing copy: `python scripts/fetch_data.py --check`.

Because this repository is private, authenticate first with a GitHub token that has read access to the repository's
contents. With GitHub CLI installed and authenticated, set the token for the current PowerShell session:
```powershell
$env:GH_TOKEN = gh auth token
python scripts/fetch_data.py
```
Alternatively, set `GH_TOKEN` or `GITHUB_TOKEN` to a fine-grained token with Contents: Read permission.

Need only the trained models? With GitHub CLI authenticated, download the private release asset and extract it from the repository root:
```powershell
gh release download data-v1 --repo AnvitaChougule/Urban-Heat-EDAI --pattern urban-heat-edai-model-v1.zip
Expand-Archive -Path "urban-heat-edai-model-v1.zip" -DestinationPath .
```
This provides `data/v6/model/` only; the full data download above is still required to run the complete application.

### 3. API Keys (optional)
Copy `ml-service/.env.example` to `ml-service/.env`. Live news needs `SERPER_API_KEY`; LLM reasoning needs
`OPENROUTER_API_KEY` (free models are used by default) or `GROQ_API_KEY`. Without keys the app uses curated
news events and the rule-based recommendation engine.

---

### 4. Database (optional — skip it)
The backend runs on a built-in in-memory store: the preset logins below always work; accounts created with
Register and prediction-run history last until the backend restarts. To persist them in MySQL instead, run
`database/schema.sql` and `database/seed.sql`, copy `backend/.env.example` to `backend/.env` and set `USE_MYSQL=true`
plus the `MYSQL_*` values (see `database/README.md`).

---

### 5. Install Dependencies

#### Python ML Service:
```powershell
# Create virtual environment
python -m venv ml-service\venv

# Install Python requirements
.\ml-service\venv\Scripts\pip install -r ml-service\requirements.txt
```

#### Node.js Backend:
```powershell
cd backend
npm install
cd ..
```

#### React Frontend:
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

### 6. Run the Validation Suite
Verify that the Python ML service faithfully reproduces the notebook pipeline:
```powershell
.\ml-service\venv\Scripts\python validate_ml_service.py
```
*(Runs 10 validation checks: model loading, OLS forecasting, physics calculations, CatBoost predictions, ward joins, and TreeSHAP additivity verification).*

---

### 7. Start the Complete Application

Open **three separate PowerShell terminals**:

#### Terminal 1: Python FastAPI ML Service
```powershell
$env:PYTHONPATH="ml-service"
.\ml-service\venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(Service runs on `http://127.0.0.1:8000`. Health check: `http://127.0.0.1:8000/health`)*

#### Terminal 2: Node.js Express Backend
```powershell
cd backend
node server.js
```
*(Backend runs on `http://localhost:5000`. Health check: `http://localhost:5000/api/health`)*

#### Terminal 3: React Frontend Application
```powershell
cd frontend
npm run dev
```
*(Frontend runs on `http://localhost:3000`)*

---

### 8. Access the Application
Open your web browser and navigate to:
```
http://localhost:3000
```

#### Preset Seed Login Accounts:
- **Admin**: Username: `admin` | Password: `Admin@123`
- **Researcher**: Username: `researcher` | Password: `Researcher@123`
*(Or click Register to create a new researcher account).*

---

## 🌡️ EDAI v6 layer (from the analysis notebook)

Ported from the v6 analysis notebook and the *EDAI v6 Implementation Plan* (sections 5–8). It reads `data/v6/`
(files are found by name; extra roots can be set with `V6_SEARCH_ROOTS`):

| Folder | Contents |
|---|---|
| `data/v6/dataset/` | `pune_dataset.parquet` (100 m cell × Landsat date), static layer, scene list |
| `data/v6/model/` | physics baseline, monotone XGBoost q10/q50/q90, 5 spatial-CV fold models, drivers, CV metrics, ALE, `cv_predictions.parquet` (out-of-sample predictions) |
| `data/v6/outputs/` | hotspot / exposure tables, heat index, blanket scenarios, optimised plan + per-cell placement, cost-vs-cooling curve, `scenario_config.json` |

**2025 numbers come from the v6 model, out-of-sample** (trained 2020–2024, never saw 2025): P90 45.3 °C vs 45.7 °C
measured, MAE 1.22 °C, R² 0.926 (strict test with unseen 2 km blocks: R² 0.907). The older CatBoost "2025 forecast"
replays 2024's dates and weather and over-states the hottest 10 % by ~5 °C; it is kept, labelled *legacy*, for comparison.

| Page | What it shows | API |
|---|---|---|
| **Interactive Heat Map** | 100 m raster heatmaps per season (v6 predicted, measured, error) in the same style as the notebook figures, an interactive cell map, per-season accuracy | `GET /v6/heatmap/{season}/{kind}.png`, `/v6/heatmap/info`, `/v6/holdout-2025/map` |
| **Hotspots & Exposure** | Getis-Ord Gi* persistent hot/cold spots map, people exposed by region / LCZ, hotspot clusters | `GET /v6/heat-stress`, `/v6/hotspot-cells` |
| **Heat Drivers (°C)** | Grouped driver contributions vs tree-covered reference cells, by region and season, 90 % ranges; permutation importance | `GET /v6/drivers` |
| **Trends & Seasonal Zones** | Theil–Sen + least-squares slopes, >2 °C year-jump flags, persistent hot/cool regions, hottest/coldest region per season | `GET /v6/trends`, `/v6/seasonal-zones` |
| **Model Validation** | Temporal + spatial-block CV, ablation (physics only vs v5 XGBoost vs constrained), interval coverage, monotone constraints, ALE | `GET /v6/validation` |
| **Cooling Simulator** | Live: edit land cover / roofs / pavements / building form, re-run the physics-informed model, ΔLST map with 80 % range, extrapolation flags, cost | `POST /v6/simulator/run` |
| **Optimal Plan** | Budget-constrained placement, cost-vs-cooling curve (median + robust q10), plan by region, effect on hotspots, blanket scenarios | `GET /v6/plan`, `/v6/scenarios` |

The simulator loads ~660k Pre-Monsoon rows and 6 XGBoost models in a background thread at start-up (~1 min on CPU;
disable with `V6_WARM_SIMULATOR=false`). A 3-date run takes ~8 s, all 9 dates ~25 s. All ΔLST figures are model
estimates of ~10:30 land-surface temperature; unit costs in `scenario_config.json` are placeholders.

---

## 🧪 Automated End-to-End Test Suite
Run the automated integration suite that launches the servers, executes tests across all REST endpoints, and validates end-to-end communication:
```powershell
.\ml-service\venv\Scripts\python run_e2e_verification.py
```

---

## 📖 Documentation Index
- [Comprehensive Project Guide](docs/PROJECT_GUIDE.md)
- [Notebook Analysis & Extraction Report](docs/NOTEBOOK_ANALYSIS.md)
- [ML & Biophysical Methodology](docs/ML_METHODOLOGY.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [Database Schema & Architecture](docs/DATABASE_DESIGN.md)
- [Testing & Quality Assurance Report](docs/TESTING_REPORT.md)
- [Database Setup Guide](database/README.md)

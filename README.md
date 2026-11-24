# Pune Urban Heat Prediction, Analysis & Mitigation Web Application

A full-stack climate intelligence platform for Land Surface Temperature (LST) prediction, geographical visualization, model explainability (TreeSHAP), environmental analysis, and urban heat mitigation policy recommendations for **Pune, Maharashtra, India**.

Converts the research methodology from the EDAI Pune Urban Heat workflow into a production-grade, integrated web application:
$$\text{Final Predicted LST} = \text{Physics-Based Energy Balance } (T_{s,\text{phys}}) + \text{CatBoost-Predicted Residual } (\Delta T_s)$$

---

## 🚀 Key Features

- **Two-Stage Physics-ML Residual Prediction**:
  - Linearized surface energy balance ($T_{s,\text{phys}}$) incorporating Stefan-Boltzmann radiation, aerodynamic resistance ($r_a$), and evaporative latent cooling ($f_{\text{evap}}$).
  - Pre-trained CatBoost model (`cb_res_mean.cbm`, 508 trees, 68 features) predicting empirical microclimatic residual corrections ($\Delta T_s$), achieving $R^2 = 0.8903$ and $\text{MAE} = 1.48^\circ\text{C}$ (vs $R^2 = 0.5428$ for physics-only).
- **2025 Trend-Based Feature Forecasting**:
  - Vectorized per-cell Ordinary Least Squares (OLS) drift trends across 30 dynamic features extrapolated from the 2024 anchor year without future target leakage.
- **Interactive Pune Heat Map (Leaflet)**:
  - Vector point heat layers colored by temperature scale ($<28^\circ\text{C}$ to $>42^\circ\text{C}$).
  - Vector overlay of all **15 Pune Municipal Corporation (PMC) administrative wards**.
  - Interactive click popups displaying coordinates, predicted LST, physics baseline, residual, and biophysical indices (`NDVI`, `NDBI`, `albedo`).
- **Exact TreeSHAP Explainability**:
  - Global feature importance rankings isolating heating drivers vs cooling buffers.
  - Interactive local coordinate waterfall breakdown with verified mathematical additivity ($\text{MAE} < 10^{-6} \ ^\circ\text{C}$).
- **Environmental & Morphological Correlation**:
  - Pearson correlations with LST and decile response curves across urban features (`NDVI`, `NDBI`, `albedo`, `impervious_frac`, `canyon_hw`, `wind_speed`).
- **Targeted Urban Cooling Interventions**:
  - Actionable planning strategies (Cool Roofs, Tree Canopy Expansion, Permeable Pavements, Ventilation Corridors, Blue Infrastructure) with expected impact directions and practical constraints aligned with the PMC Climate Action Plan.
- **Executive Dashboard & Export Center**:
  - Recharts visualizations of historical trajectories (2020–2025), thermal hotspots, and downloadable Markdown and CSV reports.
- **Enterprise Authentication & Database**:
  - JWT token security with salted bcrypt password hashing.
  - MySQL 8.0+ persistence with automatic resilient in-memory fallback.

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS, React Router, React Leaflet, Recharts, Lucide Icons |
| **Backend** | Node.js 22, Express.js, JWT, bcryptjs, mysql2, Axios |
| **ML Service** | Python 3.12, FastAPI, CatBoost, PyArrow, Pandas, NumPy, GeoPandas, Shapely |
| **Database** | MySQL 8.0+ (relational metadata, runs, summaries) |

---

## 📁 Project Structure

```
Pune_Urban_Heat_WebApp/
│
├── data/                                 # Foundation data files
│   ├── pune_dataset.parquet              # 3.58M rows x 91 columns (547 MB)
│   ├── cb_res_mean.cbm                   # Trained CatBoost model (508 trees)
│   ├── pune_v6_model_summary.json        # Physics parameters & metrics
│   └── pune-admin-wards_2017.geojson     # 15 PMC administrative wards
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
│   ├── src/                              # 12 interactive pages & visual components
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
- MySQL 8.0+ *(Optional: The backend includes an automatic fallback store if MySQL is offline)*

---

### 2. Setup Database (Optional if MySQL Installed)
In MySQL CLI or Workbench:
```sql
SOURCE D:/edai/database/schema.sql;
SOURCE D:/edai/database/seed.sql;
```

---

### 3. Install Dependencies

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

### 4. Run the Validation Suite
Verify that the Python ML service faithfully reproduces the notebook pipeline:
```powershell
.\ml-service\venv\Scripts\python validate_ml_service.py
```
*(Runs 10 validation checks: model loading, OLS forecasting, physics calculations, CatBoost predictions, ward joins, and TreeSHAP additivity verification).*

---

### 5. Start the Complete Application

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

### 6. Access the Application
Open your web browser and navigate to:
```
http://localhost:3000
```

#### Preset Seed Login Accounts:
- **Admin**: Username: `admin` | Password: `Admin@123`
- **Researcher**: Username: `researcher` | Password: `Researcher@123`
*(Or click Register to create a new researcher account).*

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

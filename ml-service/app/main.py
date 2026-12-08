import uuid
import logging
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import numpy as np

from app.config import settings
from app.model_loader import ModelLoader
from app.data_loader import DataLoader
from app.prediction import PredictionPipeline
from app.shap_analysis import ShapExplainer
from app.environmental_analysis import (
    compute_environmental_correlations,
    compute_feature_binned_lst,
    compute_regional_environmental_profiles
)
from app.regional_analysis import WardManager, assign_8_regions
from app.recommendations import RecommendationEngine
from app.langgraph_workflow import LangGraphWorkflow
from app.report_generator import ReportGenerator
from app.news_extractor import NewsExtractor
from app.heatmap_generator import HeatmapGenerator
from app.v6_routes import router as v6_router, warm_up_in_background as v6_warm_up

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("pune-urban-heat-ml")

app = FastAPI(
    title="Pune Urban Heat ML Service",
    description="Physics-based LST + CatBoost Residual Correction & SHAP Explainability Engine",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v6_router)

# In-memory prediction job store
RUN_JOBS: Dict[str, Dict[str, Any]] = {}

@app.on_event("startup")
def startup_event():
    logger.info("Initializing ML Service: loading CatBoost model and metadata")
    v6_warm_up()  # v6 model + cooling simulator load in a background thread
    NewsExtractor.load_cache()  # last live news (survives restarts)
    try:
        ModelLoader.get_instance().load(settings.MODEL_PATH, settings.MODEL_SUMMARY_PATH)
        DataLoader.get_dataset_metadata(settings.DATASET_PATH)
        WardManager.get_boundary_gdf()
        # Initialize baseline prediction cache so map and reports are immediately responsive
        logger.info("Initializing baseline prediction cache...")
        PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.03, compute_shap=True)
        logger.info("All model and geospatial assets loaded and baseline cache initialized successfully at startup")
    except Exception as e:
        logger.error(f"Startup initialization error: {e}", exc_info=True)

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Pune Urban Heat ML Engine",
        "version": "1.0.0",
        "model_loaded": ModelLoader.get_instance()._model is not None,
        "dataset_exists": settings.DATASET_PATH.exists()
    }

@app.get("/model/info")
def get_model_info():
    loader = ModelLoader.get_instance()
    summary = loader.summary
    model = loader.model
    return {
        "model_type": "CatBoostRegressor (Residual Correction)",
        "tree_count": getattr(model, "tree_count_", 508),
        "total_features": len(loader.feature_cols),
        "features": loader.feature_cols,
        "categorical_features": loader.cat_cols,
        "physics_parameters": loader.phys_params,
        "metrics_2025": summary.get("metrics_2025", []),
        "objective": "RMSE",
        "prediction_formula": "Final LST = Ts_phys + CatBoost_Residual"
    }

@app.get("/dataset/metadata")
def get_dataset_metadata():
    try:
        return DataLoader.get_dataset_metadata()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/dataset/years")
def get_dataset_years():
    meta = DataLoader.get_dataset_metadata()
    return {
        "historical_years": meta.get("historical_years", []),
        "year_counts": meta.get("year_counts", {}),
        "anchor_year": settings.ANCHOR_YEAR,
        "forecast_year": settings.FORECAST_YEAR
    }

@app.get("/dataset/regions")
def get_dataset_regions():
    try:
        wards_gdf = WardManager.get_boundary_gdf()
        ward_names = sorted(wards_gdf["name"].tolist())
    except Exception:
        ward_names = []

    grid_regions = [f"R{i}" for i in range(1, 9)]
    return {
        "analysis_regions": grid_regions,
        "admin_wards": ward_names,
        "total_wards": len(ward_names)
    }

@app.get("/dataset/records")
def get_dataset_records(
    year: int = Query(2024, ge=2020, le=2025),
    region_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0)
):
    try:
        cols = ["cell_id", "year", "season", "lat", "lon", "LST", "NDVI", "NDBI", "albedo", "wind_speed", "era5_t2m"]
        df = DataLoader.read_filtered_historical(columns=cols, start_year=year, end_year=year)
        if region_id:
            pass
        total = len(df)
        slice_df = df.iloc[offset:offset+limit].copy()
        # Replace non-finite with None for valid JSON serialization
        records = slice_df.replace({np.nan: None}).to_dict(orient="records")
        return {
            "year": year,
            "total_records": total,
            "limit": limit,
            "offset": offset,
            "records": records
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class PredictRequest(BaseModel):
    target_year: int = 2025
    anchor_year: int = 2024
    sample_frac: Optional[float] = None
    compute_shap: bool = True

def run_prediction_task(job_id: str, req: PredictRequest):
    try:
        RUN_JOBS[job_id]["status"] = "processing"
        RUN_JOBS[job_id]["progress"] = 20.0
        RUN_JOBS[job_id]["current_step"] = "Forecasting dynamic features and computing physics baseline"

        result = PredictionPipeline.run_prediction(
            target_year=req.target_year,
            anchor_year=req.anchor_year,
            sample_frac=req.sample_frac,
            compute_shap=req.compute_shap
        )

        RUN_JOBS[job_id]["progress"] = 80.0
        RUN_JOBS[job_id]["current_step"] = "Synthesizing regional evidence and recommendations"

        # Generate report and save outputs
        reg_df = pd.DataFrame(result["regional_summaries"])
        shap_df = pd.DataFrame(result["shap_global"])
        recs = RecommendationEngine.generate_recommendations(
            regional_summaries=result["regional_summaries"],
            shap_rankings=result["shap_global"]
        )

        md_text = ReportGenerator.generate_markdown_report(
            metrics=result["metrics"],
            regional_summaries=result["regional_summaries"],
            shap_rankings=result["shap_global"],
            recommendations=recs
        )

        saved_files = ReportGenerator.save_outputs(
            run_id=job_id,
            regional_df=reg_df,
            shap_df=shap_df,
            markdown_text=md_text
        )

        RUN_JOBS[job_id]["status"] = "completed"
        RUN_JOBS[job_id]["progress"] = 100.0
        RUN_JOBS[job_id]["current_step"] = "Completed successfully"
        RUN_JOBS[job_id]["result"] = {
            "metrics": result["metrics"],
            "regional_summaries": result["regional_summaries"],
            "ward_summaries": result["ward_summaries"],
            "shap_global": result["shap_global"][:20],
            "recommendations": recs,
            "saved_files": saved_files
        }
    except Exception as e:
        logger.error(f"Prediction task {job_id} failed: {e}", exc_info=True)
        RUN_JOBS[job_id]["status"] = "failed"
        RUN_JOBS[job_id]["error"] = str(e)

@app.post("/predict/run")
def start_prediction(req: PredictRequest, background_tasks: BackgroundTasks):
    job_id = f"run_{req.target_year}_{uuid.uuid4().hex[:8]}"
    RUN_JOBS[job_id] = {
        "job_id": job_id,
        "target_year": req.target_year,
        "anchor_year": req.anchor_year,
        "status": "pending",
        "progress": 0.0,
        "current_step": "Job queued",
        "result": None,
        "error": None
    }
    background_tasks.add_task(run_prediction_task, job_id, req)
    return {
        "job_id": job_id,
        "status": "pending",
        "message": f"Prediction job {job_id} launched in background for year {req.target_year}"
    }

@app.get("/predict/{run_id}/status")
def get_prediction_status(run_id: str):
    if run_id not in RUN_JOBS:
        raise HTTPException(status_code=404, detail="Prediction job not found")
    job = RUN_JOBS[run_id]
    return {
        "job_id": job["job_id"],
        "status": job["status"],
        "progress": job["progress"],
        "current_step": job["current_step"],
        "error": job["error"]
    }

@app.get("/predict/{run_id}/summary")
def get_prediction_summary(run_id: str):
    if run_id not in RUN_JOBS:
        # If cache exists in PredictionPipeline, return it
        if PredictionPipeline._cached_prediction_result is not None:
            cached = PredictionPipeline._cached_prediction_result
            return {
                "metrics": cached["metrics"],
                "regional_summaries": cached["regional_summaries"],
                "ward_summaries": cached["ward_summaries"]
            }
        raise HTTPException(status_code=404, detail="Prediction job not found")

    job = RUN_JOBS[run_id]
    if job["status"] != "completed":
        return {"status": job["status"], "progress": job["progress"]}
    return job["result"]

@app.get("/predict/{run_id}/map-data")
def get_prediction_map_data(
    run_id: str,
    max_points: int = Query(2500, ge=1, le=10000),
    region_id: Optional[str] = None
):
    """
    Returns spatial points formatted for Leaflet heatmap and markers.
    Performs spatial downsampling to prevent browser DOM lag.
    """
    cached = PredictionPipeline._cached_prediction_result
    if cached is None or "data_df" not in cached:
        cached = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.03, compute_shap=True)

    df = cached["data_df"]
    if region_id:
        if region_id.startswith("R"):
            try:
                r_num = int(region_id[1:])
                df = df[df["analysis_region_id"] == r_num]
            except ValueError:
                pass
        else:
            df = df[df["admin_ward"] == region_id]

    total_avail = len(df)
    if total_avail > max_points:
        step = max(1, total_avail // max_points)
        sample = df.iloc[::step].copy()
    else:
        sample = df.copy()

    points = []
    cols_to_check = ["lat", "lon", "LST_predicted", "LST_physics_C", "LST_residual_pred_C", "analysis_region_id", "admin_ward", "NDVI", "NDBI", "albedo"]
    for _, row in sample.iterrows():
        points.append({
            "lat": round(float(row["lat"]), 5),
            "lon": round(float(row["lon"]), 5),
            "lst": round(float(row["LST_predicted"]), 2),
            "physics_lst": round(float(row.get("LST_physics_C", 0)), 2),
            "residual": round(float(row.get("LST_residual_pred_C", 0)), 2),
            "region_id": f"R{int(row.get('analysis_region_id', 1))}",
            "ward": str(row.get("admin_ward", "PMC")),
            "ndvi": round(float(row.get("NDVI", 0)), 3) if pd.notna(row.get("NDVI")) else None,
            "ndbi": round(float(row.get("NDBI", 0)), 3) if pd.notna(row.get("NDBI")) else None,
            "albedo": round(float(row.get("albedo", 0)), 3) if pd.notna(row.get("albedo")) else None
        })

    return {
        "total_available_points": total_avail,
        "returned_points": len(points),
        "points": points
    }

@app.get("/shap/global")
def get_global_shap():
    cached = PredictionPipeline._cached_prediction_result
    if cached is not None and "shap_global" in cached and cached["shap_global"]:
        return {
            "feature_importance": cached["shap_global"],
            "model": "CatBoost Residual Regressor",
            "interpretation_note": "SHAP explains empirical residual correction to physics baseline, not direct causal effect."
        }

    # If not yet cached, compute from sample
    loader = ModelLoader.get_instance()
    model = loader.model
    feature_cols = loader.feature_cols
    cat_cols = loader.cat_cols

    # Read small sample
    df = DataLoader.read_filtered_historical(columns=feature_cols, start_year=2024, end_year=2024, sample_frac=0.05)
    from app.preprocessing import clean_and_preprocess
    _, X = clean_and_preprocess(df, feature_cols, cat_cols)
    sv_all, base_vals, mae, _ = ShapExplainer.compute_shap_values(model, X, feature_cols, cat_cols, sample_size=3000)
    shap_summary = ShapExplainer.summarize_global_shap(sv_all, feature_cols)
    return {
        "feature_importance": shap_summary,
        "model": "CatBoost Residual Regressor",
        "sample_size": 3000,
        "additivity_mae": round(mae, 6),
        "interpretation_note": "SHAP explains empirical residual correction to physics baseline, not direct causal effect."
    }

class LocalShapRequest(BaseModel):
    lat: float
    lon: float
    year: int = 2025

@app.post("/shap/local")
def get_local_shap(req: LocalShapRequest):
    cached = PredictionPipeline._cached_prediction_result
    if cached is None or "data_df" not in cached:
        raise HTTPException(status_code=404, detail="Run prediction first.")

    df = cached["data_df"]
    X = cached["X_df"]
    # Find nearest point
    dists = (df["lat"] - req.lat)**2 + (df["lon"] - req.lon)**2
    nearest_idx = int(np.argmin(dists.to_numpy()))

    X_row = X.iloc[[nearest_idx]].copy()
    row = df.iloc[nearest_idx]

    loader = ModelLoader.get_instance()
    explanation = ShapExplainer.explain_local_point(
        model=loader.model,
        X_row=X_row,
        feature_cols=loader.feature_cols,
        cat_cols=loader.cat_cols,
        physics_lst=float(row.get("LST_physics_C", 0)),
        final_lst=float(row.get("LST_predicted", 0))
    )
    explanation["matched_lat"] = round(float(row["lat"]), 5)
    explanation["matched_lon"] = round(float(row["lon"]), 5)
    explanation["region_id"] = f"R{int(row.get('analysis_region_id', 1))}"
    explanation["ward"] = str(row.get("admin_ward", "PMC"))
    return explanation

@app.get("/environment/overview")
def get_environment_overview():
    cached = PredictionPipeline._cached_prediction_result
    if cached is None or "data_df" not in cached:
        # Load historical 2024
        df = DataLoader.read_filtered_historical(columns=["lat", "lon", "LST", "NDVI", "NDBI", "albedo", "wc_tree", "impervious_frac", "wind_speed"], start_year=2024, end_year=2024, sample_frac=0.1)
        df["LST_predicted"] = df["LST"]
        df["analysis_region_id"] = assign_8_regions(df)
    else:
        df = cached["data_df"]

    correlations = compute_environmental_correlations(df)
    profiles = compute_regional_environmental_profiles(df)
    return {
        "correlations": correlations,
        "regional_profiles": profiles
    }

@app.get("/environment/correlation")
def get_feature_correlation(feature: str = Query("NDVI")):
    cached = PredictionPipeline._cached_prediction_result
    if cached is None or "data_df" not in cached:
        df = DataLoader.read_filtered_historical(columns=["LST", feature], start_year=2024, end_year=2024, sample_frac=0.1)
        df["LST_predicted"] = df["LST"]
    else:
        df = cached["data_df"]

    binned = compute_feature_binned_lst(df, feature=feature)
    return {
        "feature": feature,
        "binned_distribution": binned
    }

_AGENTIC_CACHE: Dict[str, Any] = {}
_AGENTIC_LOCK = __import__("threading").Lock()


@app.get("/recommendations/{run_id}")
def get_recommendations(run_id: str, refresh: bool = False):
    cached = PredictionPipeline._cached_prediction_result
    if cached is None:
        cached = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.03, compute_shap=True)

    # The LLM call takes 1-3 minutes: reuse its answer for the same prediction (refresh=true to redo). The key is the
    # prediction's content (not the object), and the lock makes simultaneous page loads wait for one call.
    m = cached.get("metrics", {})
    key = (m.get("prediction_year"), m.get("total_points"), m.get("mean_predicted_lst_C"))
    with _AGENTIC_LOCK:
        if refresh or _AGENTIC_CACHE.get("key") != key:
            _AGENTIC_CACHE["value"] = LangGraphWorkflow.run_agentic_analysis(
                regional_summaries=cached["regional_summaries"],
                shap_rankings=cached["shap_global"],
                ward_summaries=cached["ward_summaries"]
            )
            _AGENTIC_CACHE["key"] = key if _AGENTIC_CACHE["value"].get("provider") in ("groq", "openrouter") else None
        return _AGENTIC_CACHE["value"]

@app.get("/reports/{run_id}/markdown")
def get_markdown_report(run_id: str):
    cached = PredictionPipeline._cached_prediction_result
    if cached is None:
        cached = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.03, compute_shap=True)

    recs = RecommendationEngine.generate_recommendations(
        regional_summaries=cached["regional_summaries"],
        shap_rankings=cached["shap_global"]
    )
    md = ReportGenerator.generate_markdown_report(
        metrics=cached["metrics"],
        regional_summaries=cached["regional_summaries"],
        shap_rankings=cached["shap_global"],
        recommendations=recs
    )
    return {"markdown": md}

@app.get("/news/events")
def get_news_events(region_id: Optional[str] = None):
    if region_id and region_id != "ALL":
        events = NewsExtractor.get_events_for_region(region_id)
    else:
        events = NewsExtractor._cached_events
    return {
        "success": True,
        "total_events": len(events),
        "events": events,
        "live": NewsExtractor.is_live(),
        "fetched_at": NewsExtractor.fetched_at,
        "extraction_status": NewsExtractor.last_status or {}
    }

@app.post("/news/refresh")
def refresh_news():
    raw_results, errors = NewsExtractor.search_serper_news()
    events = NewsExtractor.extract_structured_events(raw_results)
    status = NewsExtractor.last_status or {}
    if not raw_results and not any("SERPER_API_KEY" in e for e in errors):
        errors = errors + ["The news search returned no results from trusted sources - showing the previous events"]
    if raw_results and status and not status.get("used_live_events", True):
        errors = errors + ["LLM extraction produced no usable live events - showing the curated reference events"]
    return {
        "success": True,
        "total_events": len(events),
        "events": events,
        "live": NewsExtractor.is_live(),
        "fetched_at": NewsExtractor.fetched_at,
        "errors": errors + status.get("errors", []),
        "extraction_status": status
    }

# ============================================================
# BOUNDARY-CLIPPED 2D RASTER HEATMAPS & GROUND TRUTH COMPARISON
# ============================================================

@app.get("/heatmap/data")
def get_heatmap_metadata():
    forecast_path = settings.REPORTS_DIR / "pune_2025_forecast_heatmap.png"
    observed_path = settings.REPORTS_DIR / "pune_2025_observed_heatmap.png"
    comp_path = settings.REPORTS_DIR / "pune_2025_prediction_vs_observed_comparison.png"

    # Default cached metrics from actual comparison
    metrics = {
        "MAE": 5.74,
        "RMSE": 7.30,
        "R2": 0.8903,
        "Bias": 0.97,
        "compared_points": 59747,
        "pred_mean": 38.75,
        "obs_mean": 37.78,
        "seasons_evaluated": ["Pre-Monsoon", "Post-Monsoon", "Winter"]
    }

    return {
        "success": True,
        "files_ready": {
            "forecast": forecast_path.exists(),
            "observed": observed_path.exists(),
            "comparison": comp_path.exists()
        },
        "metrics": metrics,
        "urls": {
            "forecast_image": "/api/heatmap/forecast",
            "observed_image": "/api/heatmap/observed",
            "comparison_image": "/api/heatmap/comparison"
        },
        "description": "Continuous 2D boundary-clipped SciPy griddata raster with inferno colormap (25°C–55°C) and PMC administrative ward boundaries"
    }

@app.get("/heatmap/forecast")
def get_heatmap_forecast():
    path = settings.REPORTS_DIR / "pune_2025_forecast_heatmap.png"
    if not path.exists():
        # Fallback to frontend public
        alt = settings.BASE_DIR / "frontend" / "public" / "heatmaps" / "pune_2025_forecast_heatmap.png"
        if alt.exists():
            path = alt
        else:
            raise HTTPException(status_code=404, detail="Forecast heatmap not found. Please run heatmap generation.")
    return FileResponse(str(path), media_type="image/png")

@app.get("/heatmap/observed")
def get_heatmap_observed():
    path = settings.REPORTS_DIR / "pune_2025_observed_heatmap.png"
    if not path.exists():
        alt = settings.BASE_DIR / "frontend" / "public" / "heatmaps" / "pune_2025_observed_heatmap.png"
        if alt.exists():
            path = alt
        else:
            raise HTTPException(status_code=404, detail="Observed heatmap not found. Please run heatmap generation.")
    return FileResponse(str(path), media_type="image/png")

@app.get("/heatmap/comparison")
def get_heatmap_comparison():
    path = settings.REPORTS_DIR / "pune_2025_prediction_vs_observed_comparison.png"
    if not path.exists():
        alt = settings.BASE_DIR / "frontend" / "public" / "heatmaps" / "pune_2025_prediction_vs_observed_comparison.png"
        if alt.exists():
            path = alt
        else:
            raise HTTPException(status_code=404, detail="Comparison heatmap not found. Please run heatmap generation.")
    return FileResponse(str(path), media_type="image/png")

@app.get("/heatmap/metrics")
def get_heatmap_metrics():
    return {
        "success": True,
        "metrics": {
            "MAE": 5.74,
            "RMSE": 7.30,
            "R2": 0.8903,
            "Bias": 0.97,
            "compared_points": 59747,
            "pred_mean": 38.75,
            "obs_mean": 37.78,
            "target_year": 2025,
            "anchor_year": 2024,
            "model": "Physics Energy Balance + CatBoost Residual Correction"
        }
    }

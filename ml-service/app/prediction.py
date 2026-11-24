import time
import logging
from typing import Dict, Any, Optional, Tuple, List
import numpy as np
import pandas as pd
from app.config import settings
from app.model_loader import ModelLoader
from app.data_loader import DataLoader
from app.forecasting import generate_2025_forecast
from app.preprocessing import clean_and_preprocess
from app.physics_model import calculate_physics_lst
from app.regional_analysis import assign_8_regions, WardManager, compute_regional_summaries
from app.shap_analysis import ShapExplainer

logger = logging.getLogger(__name__)

class PredictionPipeline:
    _cached_prediction_result: Optional[Dict[str, Any]] = None

    @classmethod
    def run_prediction(
        cls,
        target_year: int = 2025,
        anchor_year: int = 2024,
        sample_frac: Optional[float] = None,
        compute_shap: bool = True
    ) -> Dict[str, Any]:
        """
        Executes the complete prediction pipeline:
          1. Loads historical Parquet data (2020-2024)
          2. Extrapolates 2025 dynamic features via vectorized OLS trends
          3. Applies preprocessing, index clipping, and imputation
          4. Computes Physics-based LST (Ts_phys)
          5. Prepares CatBoost input matrix X (68 features)
          6. Predicts residual correction (resid)
          7. Sums final LST = Ts_phys + resid
          8. Calculates 8-region spatial assignment and ward boundaries
          9. Computes exact CatBoost TreeSHAP values (with additivity check)
          10. Generates regional summary statistics
        """
        start_time = time.time()
        logger.info(f"Starting urban heat prediction pipeline for target year {target_year} (anchor: {anchor_year})")

        loader = ModelLoader.get_instance()
        model, summary = loader.load(settings.MODEL_PATH, settings.MODEL_SUMMARY_PATH)
        feature_cols = loader.feature_cols
        cat_cols = loader.cat_cols
        phys_params = loader.phys_params

        # 1. Read required columns from historical dataset
        meta_cols = ["LST", "year", "season", "usable", "valid_frac", "cell_id", "lon", "lat", "region_id"]
        physics_cols = [
            "era5_t2m", "era5_ssrd_wm2", "era5_strd_wm2",
            "albedo", "emissivity", "wind_speed",
            "wc_tree", "wc_grass", "wc_water",
            "canyon_hw", "frontal_area_index"
        ]
        needed_cols = sorted(set(feature_cols) | set(physics_cols) | set(meta_cols))
        historical_df = DataLoader.read_filtered_historical(
            columns=needed_cols,
            start_year=2020,
            end_year=anchor_year,
            sample_frac=sample_frac
        )

        # 2. Forecasting
        if target_year == 2025:
            forecast_df, trend_audit = generate_2025_forecast(
                historical_df=historical_df,
                anchor_year=anchor_year,
                forecast_year=target_year
            )
        else:
            # If historical year requested, use observed data directly
            forecast_df = historical_df[historical_df["year"] == target_year].copy().reset_index(drop=True)
            trend_audit = {}

        # 3. Preprocessing
        clean_df, X = clean_and_preprocess(forecast_df, feature_cols, cat_cols)
        logger.info(f"Cleaned dataset: {len(clean_df)} points with complete physics & model features")

        # 4. Physics-Based LST
        ts_phys = calculate_physics_lst(clean_df, phys_params)
        clean_df["LST_physics_C"] = ts_phys

        # 5. CatBoost Residual Inference
        batch_size = settings.PRED_BATCH_SIZE
        resid = np.empty(len(X), dtype=np.float32)
        logger.info(f"Executing CatBoost residual inference on {len(X)} points in batches of {batch_size}")
        for st in range(0, len(X), batch_size):
            en = min(st + batch_size, len(X))
            resid[st:en] = model.predict(X.iloc[st:en]).astype(np.float32)

        clean_df["LST_residual_pred_C"] = resid

        # 6. Final Predicted LST = Physics + CatBoost Residual
        clean_df["LST_2025_pred_C"] = clean_df["LST_physics_C"] + resid
        clean_df["LST_predicted"] = clean_df["LST_2025_pred_C"]

        # 7. Spatial Partitioning (8-regions R1-R8) & Wards
        region_nums = assign_8_regions(clean_df)
        clean_df["analysis_region_id"] = region_nums
        clean_df["region_label"] = [f"R{r}" for r in region_nums]

        # Administrative ward assignment
        clean_df["admin_ward"] = WardManager.assign_wards(clean_df)

        # 8. TreeSHAP Calculation
        shap_global = []
        additivity_mae = 0.0
        additivity_max = 0.0
        if compute_shap:
            shap_sample_size = min(len(X), 20000)
            sv_all, base_vals, additivity_mae, additivity_max = ShapExplainer.compute_shap_values(
                model=model,
                X=X,
                feature_cols=feature_cols,
                cat_cols=cat_cols,
                batch_size=settings.SHAP_BATCH_SIZE,
                sample_size=shap_sample_size
            )
            shap_global = ShapExplainer.summarize_global_shap(sv_all, feature_cols)

        # 9. Regional Summaries
        regional_summaries = compute_regional_summaries(clean_df, group_col="analysis_region_id", region_prefix="R")
        ward_summaries = compute_regional_summaries(clean_df, group_col="admin_ward", region_prefix="")

        # Compute 2024 observed baselines for comparison
        obs24 = historical_df[historical_df["year"] == 2024].copy()
        if not obs24.empty and "LST" in obs24.columns:
            obs24_reg = obs24.groupby(assign_8_regions(obs24))["LST"].agg(["count", "mean"]).reset_index()
            obs24_reg.columns = ["reg_num", "observed_2024_points", "observed_2024_mean_lst_C"]
            obs24_reg["region_id"] = [f"R{r}" for r in obs24_reg["reg_num"]]
            regional_summaries = regional_summaries.merge(obs24_reg[["region_id", "observed_2024_mean_lst_C"]], on="region_id", how="left")
            regional_summaries["forecast_minus_2024_C"] = (
                regional_summaries["mean_predicted_lst_C"] - regional_summaries["observed_2024_mean_lst_C"]
            ).round(3)

        elapsed = round(time.time() - start_time, 2)
        lst_vals = clean_df["LST_predicted"].to_numpy(dtype=float)

        overall_metrics = {
            "total_points": int(len(clean_df)),
            "prediction_year": target_year,
            "anchor_year": anchor_year,
            "mean_predicted_lst_C": round(float(np.mean(lst_vals)), 3),
            "median_predicted_lst_C": round(float(np.median(lst_vals)), 3),
            "min_predicted_lst_C": round(float(np.min(lst_vals)), 3),
            "max_predicted_lst_C": round(float(np.max(lst_vals)), 3),
            "std_predicted_lst_C": round(float(np.std(lst_vals)), 3),
            "p10_predicted_lst_C": round(float(np.percentile(lst_vals, 10)), 3),
            "p90_predicted_lst_C": round(float(np.percentile(lst_vals, 90)), 3),
            "mean_physics_lst_C": round(float(clean_df["LST_physics_C"].mean()), 3),
            "mean_residual_C": round(float(clean_df["LST_residual_pred_C"].mean()), 3),
            "shap_additivity_mae": round(additivity_mae, 6),
            "shap_additivity_max": round(additivity_max, 6),
            "execution_time_seconds": elapsed
        }

        # Cache predictions in memory and save point-level sample
        cls._cached_prediction_result = {
            "metrics": overall_metrics,
            "regional_summaries": regional_summaries.to_dict(orient="records"),
            "ward_summaries": ward_summaries.to_dict(orient="records"),
            "shap_global": shap_global,
            "data_df": clean_df,
            "X_df": X
        }

        logger.info(f"Pipeline completed in {elapsed}s. Mean LST: {overall_metrics['mean_predicted_lst_C']}°C")
        return cls._cached_prediction_result

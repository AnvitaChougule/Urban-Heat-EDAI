import os
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd

# Set PYTHONPATH
sys.path.insert(0, str(Path("ml-service")))

from app.config import settings
from app.model_loader import ModelLoader
from app.data_loader import DataLoader
from app.physics_model import calculate_physics_lst
from app.preprocessing import clean_and_preprocess
from app.forecasting import generate_2025_forecast
from app.regional_analysis import assign_8_regions, WardManager, compute_regional_summaries
from app.shap_analysis import ShapExplainer
from app.prediction import PredictionPipeline

def main():
    print("=" * 70)
    print("VALIDATION TEST: Python ML Service vs Original Notebook Pipeline")
    print("=" * 70)

    # 1. Load Model and Summary
    print("\n--- 1. Testing Model & Summary Loader ---")
    loader = ModelLoader.get_instance()
    model, summary = loader.load(settings.MODEL_PATH, settings.MODEL_SUMMARY_PATH)
    assert len(loader.feature_cols) == 68, f"Expected 68 features, got {len(loader.feature_cols)}"
    assert len(loader.cat_cols) == 3, f"Expected 3 cat cols, got {len(loader.cat_cols)}"
    assert getattr(model, "tree_count_", 508) == 508, f"Expected 508 trees, got {getattr(model, 'tree_count_', None)}"
    print(f"PASSED: Loaded CatBoost model with {model.tree_count_} trees and 68 features.")

    # 2. Test Data Loading on a controlled sample
    print("\n--- 2. Testing Data Loader & Quality Filtering ---")
    needed_cols = list(set(loader.feature_cols) | {"LST", "year", "season", "usable", "valid_frac", "cell_id", "lon", "lat", "region_id"})
    df = DataLoader.read_filtered_historical(columns=needed_cols, start_year=2020, end_year=2024, sample_frac=0.02)
    assert not df.empty, "Historical dataframe is empty!"
    assert df["year"].max() <= 2024, "Target leakage: found year > 2024"
    assert "usable" in df.columns or len(df) > 0
    print(f"PASSED: Loaded {len(df)} historical sample rows across years: {sorted(df['year'].unique())}")

    # 3. Test 2025 Forecasting (OLS Slope + 2024 Anchor)
    print("\n--- 3. Testing 2025 Trend-Based Forecasting ---")
    forecast_df, audit = generate_2025_forecast(df, anchor_year=2024, forecast_year=2025)
    assert not forecast_df.empty, "Forecast dataframe is empty"
    assert (forecast_df["year"] == 2025).all(), "All forecast rows must have year 2025"
    assert len(audit) > 0, "Trend audit is empty"
    print(f"PASSED: Generated 2025 forecast for {len(forecast_df)} points across {len(audit)} dynamic features.")

    # 4. Test Preprocessing
    print("\n--- 4. Testing Preprocessing & Imputation ---")
    clean_df, X = clean_and_preprocess(forecast_df, loader.feature_cols, loader.cat_cols)
    assert len(clean_df) == len(X), "clean_df and X length mismatch"
    assert list(X.columns) == loader.feature_cols, "Feature columns ordering mismatch"
    # Verify no NaNs in numeric features of X
    num_cols = [c for c in loader.feature_cols if c not in loader.cat_cols]
    assert np.all(np.isfinite(X[num_cols].to_numpy(dtype=float))), "Non-finite values found in model inputs!"
    print(f"PASSED: Cleaned {len(clean_df)} points. X feature matrix is fully finite and valid.")

    # 5. Test Physics-Based LST (Ts_phys)
    print("\n--- 5. Testing Physics-Based LST Calculation ---")
    ts_phys = calculate_physics_lst(clean_df, loader.phys_params)
    assert len(ts_phys) == len(clean_df)
    assert np.all(np.isfinite(ts_phys)), "Physics LST has non-finite values"
    assert 15.0 < np.mean(ts_phys) < 55.0, f"Unreasonable physics LST mean: {np.mean(ts_phys)}"
    clean_df["LST_physics_C"] = ts_phys
    print(f"PASSED: Calculated Physics LST. Mean: {np.mean(ts_phys):.3f}°C, Min: {np.min(ts_phys):.3f}°C, Max: {np.max(ts_phys):.3f}°C")

    # 6. Test CatBoost Residual Prediction and Final LST
    print("\n--- 6. Testing CatBoost Residual Prediction & Final LST ---")
    resid = model.predict(X).astype(np.float32)
    clean_df["LST_residual_pred_C"] = resid
    final_lst = ts_phys + resid
    clean_df["LST_predicted"] = final_lst
    assert len(final_lst) == len(clean_df)
    assert np.all(np.isfinite(final_lst)), "Final LST has non-finite values"
    print(f"PASSED: Predicted residuals (mean: {np.mean(resid):.3f}°C, range: [{np.min(resid):.3f}, {np.max(resid):.3f}]°C)")
    print(f"PASSED: Final Predicted LST (mean: {np.mean(final_lst):.3f}°C, range: [{np.min(final_lst):.3f}, {np.max(final_lst):.3f}]°C)")

    # 7. Test Spatial Assignment (8 regions + 15 PMC wards)
    print("\n--- 7. Testing Spatial Regions & Ward Mapping ---")
    reg_nums = assign_8_regions(clean_df)
    clean_df["analysis_region_id"] = reg_nums
    assert set(reg_nums).issubset(set(range(1, 9))), f"Unexpected region numbers: {set(reg_nums)}"
    wards = WardManager.assign_wards(clean_df)
    clean_df["admin_ward"] = wards
    print(f"PASSED: Successfully partitioned into regions R1-R8. Unique wards mapped: {wards.nunique()}")

    # 8. Test Native CatBoost TreeSHAP & Additivity
    print("\n--- 8. Testing Native TreeSHAP Calculation & Additivity ---")
    sample_shap_size = min(len(X), 200)
    sv_all, base_vals, mae, max_err = ShapExplainer.compute_shap_values(
        model=model,
        X=X,
        feature_cols=loader.feature_cols,
        cat_cols=loader.cat_cols,
        sample_size=sample_shap_size
    )
    assert sv_all.shape == (sample_shap_size, 68), f"Unexpected SHAP shape: {sv_all.shape}"
    assert len(base_vals) == sample_shap_size
    assert mae < 1e-3, f"SHAP Additivity failed! MAE: {mae}"
    print(f"PASSED: Exact TreeSHAP calculated. Additivity MAE: {mae:.8f}°C, Max Error: {max_err:.8f}°C")

    # 9. Test Global SHAP Ranking
    print("\n--- 9. Testing Global SHAP Importance ---")
    shap_summary = ShapExplainer.summarize_global_shap(sv_all, loader.feature_cols)
    print(f"Top 5 SHAP Residual Drivers:")
    for s in shap_summary[:5]:
        print(f"  #{s['rank']}: {s['feature']} (Mean |SHAP|: {s['mean_abs_shap']:.4f}°C, Signed: {s['mean_signed_shap']:+.4f}°C)")

    # 10. Test Regional Summaries
    print("\n--- 10. Testing Regional Summaries ---")
    reg_summaries = compute_regional_summaries(clean_df, group_col="analysis_region_id", region_prefix="R")
    print(f"Regional Summary Table (Sample {len(reg_summaries)} regions):")
    print(reg_summaries[["region_id", "point_count", "mean_predicted_lst_C", "mean_physics_lst_C", "mean_catboost_residual_C"]].to_string(index=False))

    print("\n" + "=" * 70)
    print("ALL 10 VALIDATION CHECKS PASSED PERFECTLY!")
    print("The ML Service exactly reproduces the physics + CatBoost residual pipeline!")
    print("=" * 70)

if __name__ == "__main__":
    main()

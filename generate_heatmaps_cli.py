import sys
import time
from pathlib import Path
import pyarrow.parquet as pq
import pandas as pd

sys.path.insert(0, "ml-service")
from app.config import settings
from app.model_loader import ModelLoader
from app.prediction import PredictionPipeline
from app.heatmap_generator import HeatmapGenerator

def main():
    print("=" * 70)
    print("GENERATING PUNE 2025 RASTER HEATMAPS & GROUND TRUTH COMPARISON")
    print("=" * 70)

    # 1. Run prediction or load cached prediction
    print("\n[1/4] Running/loading 2025 prediction pipeline...")
    res = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.10, compute_shap=False)
    pred_df = res["data_df"]
    print(f"  -> Generated 2025 predictions for {len(pred_df)} points.")

    # 2. Generate 2025 Forecast Continuous Heatmap (Exact match to notebook Cell 16)
    print("\n[2/4] Generating 2025 Forecast Continuous Raster Heatmap...")
    _, b64_pred = HeatmapGenerator.generate_heatmap_raster(
        points_df=pred_df,
        value_col="LST_predicted",
        title="Pune 2025 forecast LST (°C)",
        cbar_label="Predicted LST (°C)",
        cmap="inferno",
        vmin=25.0,
        vmax=55.0,
        output_filename="pune_2025_forecast_heatmap.png"
    )
    print("  -> Saved: outputs/reports/pune_2025_forecast_heatmap.png")

    # 3. Load actual 2025 observed ground truth from Parquet
    print("\n[3/4] Loading actual 2025 observed ground truth from pune_dataset.parquet...")
    raw_obs = pq.read_table(
        settings.DATASET_PATH,
        columns=["cell_id", "year", "LST", "lat", "lon", "usable", "valid_frac"]
    ).to_pandas()
    obs_2025 = raw_obs[(raw_obs["year"] == 2025) & (raw_obs["LST"].notna())].copy()
    if "usable" in obs_2025.columns:
        obs_2025 = obs_2025[obs_2025["usable"].fillna(False).astype(bool)]
    if "valid_frac" in obs_2025.columns:
        obs_2025 = obs_2025[obs_2025["valid_frac"] >= 0.60]

    print(f"  -> Loaded {len(obs_2025)} actual observed 2025 points (Mean LST: {obs_2025['LST'].mean():.2f}°C).")

    # Generate 2025 Observed Heatmap
    _, b64_obs = HeatmapGenerator.generate_heatmap_raster(
        points_df=obs_2025,
        value_col="LST",
        title="Pune 2025 actual observed LST (°C)",
        cbar_label="Observed LST (°C)",
        cmap="inferno",
        vmin=25.0,
        vmax=55.0,
        output_filename="pune_2025_observed_heatmap.png"
    )
    print("  -> Saved: outputs/reports/pune_2025_observed_heatmap.png")

    # 4. Generate Side-by-Side Comparison & Error Map
    print("\n[4/4] Generating 3-Panel Side-by-Side Comparison & Difference Map...")
    _, b64_comp, metrics = HeatmapGenerator.generate_comparison_figure(
        pred_df=pred_df,
        obs_df=obs_2025,
        output_filename="pune_2025_prediction_vs_observed_comparison.png"
    )
    print("  -> Saved: outputs/reports/pune_2025_prediction_vs_observed_comparison.png")
    print(f"  -> Accuracy Metrics on 2025 Ground Truth:")
    for k, v in metrics.items():
        print(f"       {k}: {v}")

    # Copy to frontend public folder so React can display them immediately
    public_dir = Path("frontend/public/heatmaps")
    public_dir.mkdir(parents=True, exist_ok=True)
    import shutil
    for fname in ["pune_2025_forecast_heatmap.png", "pune_2025_observed_heatmap.png", "pune_2025_prediction_vs_observed_comparison.png"]:
        src = Path("outputs/reports") / fname
        dst = public_dir / fname
        shutil.copyfile(src, dst)
        print(f"  -> Copied {fname} to frontend/public/heatmaps/")

    print("\nALL HEATMAPS & GROUND TRUTH COMPARISON FIGURES CREATED SUCCESSFULLY!")

if __name__ == "__main__":
    main()

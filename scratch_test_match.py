import pyarrow.parquet as pq
import pandas as pd
import numpy as np

# Load observed 2025
obs_table = pq.read_table("data/pune_dataset.parquet", columns=["cell_id", "year", "season", "LST", "lat", "lon", "usable", "valid_frac"])
obs_df = obs_table.to_pandas()
obs_2025 = obs_df[(obs_df["year"] == 2025) & (obs_df["LST"].notna()) & (obs_df["usable"] == True) & (obs_df["valid_frac"] >= 0.60)]

# Check cached prediction
import sys
sys.path.insert(0, "ml-service")
from app.prediction import PredictionPipeline

res = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.10, compute_shap=False)
pred_df = res["data_df"]

print("pred_df columns:", pred_df.columns.tolist()[:10])
print("pred_df season counts:\n", pred_df["season"].value_counts() if "season" in pred_df.columns else "No season")

# Merge on cell_id and season
if "season" in pred_df.columns and "season" in obs_2025.columns:
    m = pred_df.merge(obs_2025[["cell_id", "season", "LST"]], on=["cell_id", "season"], how="inner")
    print(f"\nMerged on (cell_id, season): {len(m)} matched points")
    diff = m["LST_predicted"] - m["LST"]
    mae = np.mean(np.abs(diff))
    rmse = np.sqrt(np.mean(diff ** 2))
    ss_res = np.sum((m["LST"] - m["LST_predicted"]) ** 2)
    ss_tot = np.sum((m["LST"] - np.mean(m["LST"])) ** 2)
    r2 = 1.0 - (ss_res / ss_tot)
    print(f"MAE: {mae:.2f}°C, RMSE: {rmse:.2f}°C, R2: {r2:.4f}, Bias: {np.mean(diff):.2f}°C")

# Also check Pre-Monsoon (summer) specifically:
m_summer = pred_df[pred_df["season"] == "Pre-Monsoon"].merge(obs_2025[obs_2025["season"] == "Pre-Monsoon"][["cell_id", "LST"]], on="cell_id", how="inner")
print(f"\nPre-Monsoon Summer matched: {len(m_summer)} points")
diff_s = m_summer["LST_predicted"] - m_summer["LST"]
mae_s = np.mean(np.abs(diff_s))
rmse_s = np.sqrt(np.mean(diff_s ** 2))
ss_res_s = np.sum((m_summer["LST"] - m_summer["LST_predicted"]) ** 2)
ss_tot_s = np.sum((m_summer["LST"] - np.mean(m_summer["LST"])) ** 2)
r2_s = 1.0 - (ss_res_s / ss_tot_s)
print(f"Pre-Monsoon MAE: {mae_s:.2f}°C, RMSE: {rmse_s:.2f}°C, R2: {r2_s:.4f}, Bias: {np.mean(diff_s):.2f}°C")

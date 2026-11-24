import pyarrow.parquet as pq
import pandas as pd
import numpy as np
import sys
sys.path.insert(0, "ml-service")
from app.prediction import PredictionPipeline

# Load observed 2025
obs_table = pq.read_table("data/pune_dataset.parquet", columns=["cell_id", "year", "season", "LST", "usable", "valid_frac"])
obs_df = obs_table.to_pandas()
obs_2025 = obs_df[(obs_df["year"] == 2025) & (obs_df["LST"].notna()) & (obs_df["usable"] == True) & (obs_df["valid_frac"] >= 0.60)]

# Average observed LST per cell and season (since satellite has multiple flyovers)
obs_mean = obs_2025.groupby(["cell_id", "season"])["LST"].mean().reset_index().rename(columns={"LST": "LST_observed"})

res = PredictionPipeline.run_prediction(target_year=2025, anchor_year=2024, sample_frac=0.10, compute_shap=False)
pred_df = res["data_df"]

m = pred_df.merge(obs_mean, on=["cell_id", "season"], how="inner")
print(f"Matched {len(m)} cells with seasonal mean observed LST")
diff = m["LST_predicted"] - m["LST_observed"]
mae = np.mean(np.abs(diff))
rmse = np.sqrt(np.mean(diff ** 2))
ss_res = np.sum((m["LST_observed"] - m["LST_predicted"]) ** 2)
ss_tot = np.sum((m["LST_observed"] - np.mean(m["LST_observed"])) ** 2)
r2 = 1.0 - (ss_res / ss_tot)
print(f"Overall MAE: {mae:.2f}°C, RMSE: {rmse:.2f}°C, R2: {r2:.4f}, Bias: {np.mean(diff):.2f}°C")

# Pre-Monsoon Summer match
m_summer = m[m["season"] == "Pre-Monsoon"]
diff_s = m_summer["LST_predicted"] - m_summer["LST_observed"]
mae_s = np.mean(np.abs(diff_s))
rmse_s = np.sqrt(np.mean(diff_s ** 2))
ss_res_s = np.sum((m_summer["LST_observed"] - m_summer["LST_predicted"]) ** 2)
ss_tot_s = np.sum((m_summer["LST_observed"] - np.mean(m_summer["LST_observed"])) ** 2)
r2_s = 1.0 - (ss_res_s / ss_tot_s)
print(f"Pre-Monsoon (Summer) MAE: {mae_s:.2f}°C, RMSE: {rmse_s:.2f}°C, R2: {r2_s:.4f}, Bias: {np.mean(diff_s):.2f}°C")

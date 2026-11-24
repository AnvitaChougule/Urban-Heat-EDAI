import json
import os
import sys
from pathlib import Path
import pyarrow.parquet as pq
import pandas as pd
import numpy as np
from catboost import CatBoostRegressor

DATA_DIR = Path("data")
PARQUET_PATH = DATA_DIR / "pune_dataset.parquet"
MODEL_PATH = DATA_DIR / "cb_res_mean.cbm"
SUMMARY_PATH = DATA_DIR / "pune_v6_model_summary.json"
GEOJSON_PATH = DATA_DIR / "pune-admin-wards_2017.geojson"

print("==================== 1. PARQUET DATASET INSPECTION ====================")
pf = pq.ParquetFile(PARQUET_PATH)
schema = pf.schema_arrow
print(f"Total row groups: {pf.num_row_groups}")
print(f"Total columns: {len(schema.names)}")
print(f"Total rows (metadata): {pf.metadata.num_rows}")

cols_and_types = [(name, str(schema.field(name).type)) for name in schema.names]
print("\nFirst 20 columns and types:")
for name, dtype in cols_and_types[:20]:
    print(f"  {name}: {dtype}")

# Inspect coordinates, temporal, target, environmental columns
target_cols = [c for c in schema.names if "lst" in c.lower() or "temp" in c.lower()]
coord_cols = [c for c in schema.names if c in ["lat", "lon", "latitude", "longitude", "x", "y", "row", "col"]]
temporal_cols = [c for c in schema.names if c in ["year", "season", "date", "month", "day", "time"]]
meta_cols = [c for c in schema.names if c in ["usable", "valid_frac", "cell_id", "city", "region_id"]]

print(f"\nTarget candidates: {target_cols}")
print(f"Coordinate columns: {coord_cols}")
print(f"Temporal columns: {temporal_cols}")
print(f"Metadata columns: {meta_cols}")

# Sample a small slice (first row group or 100 rows) to check values and years
sample = pf.read_row_group(0, columns=temporal_cols + coord_cols + target_cols + ["usable", "valid_frac"] if "usable" in schema.names else temporal_cols).to_pandas()
print(f"\nSample shape from row group 0: {sample.shape}")
print("Sample years in row group 0:", sample["year"].unique() if "year" in sample else "no year")

# Check all unique years in dataset by reading only 'year' column
years_series = pq.read_table(PARQUET_PATH, columns=["year"]).to_pandas()["year"]
print(f"Total dataset rows: {len(years_series)}")
print("Dataset historical year coverage:", sorted([int(y) for y in years_series.dropna().unique()]))
print("Year counts:\n", years_series.value_counts().sort_index())

print("\n==================== 2. CATBOOST MODEL INSPECTION ====================")
model = CatBoostRegressor()
model.load_model(str(MODEL_PATH))
tree_count = getattr(model, "tree_count_", getattr(model, "_tree_count", "unknown"))
params = model.get_params()
feature_names = model.feature_names_
print(f"CatBoost Tree count: {tree_count}")
print(f"Feature count: {len(feature_names)}")
print("Model features:\n", feature_names)
print("Model params summary:")
for k, v in params.items():
    print(f"  {k}: {v}")

print("\n==================== 3. MODEL SUMMARY INSPECTION ====================")
with open(SUMMARY_PATH, "r") as f:
    summary = json.load(f)
print("Summary keys:", list(summary.keys()))
print("Physics params:", summary.get("phys_params"))
print("Summary feature cols count:", len(summary.get("feature_cols", [])))
print("Summary cat cols:", summary.get("cat_cols"))
print("Model metrics (2025):", summary.get("metrics_2025"))

# Verify feature names match exactly
match = (feature_names == summary.get("feature_cols"))
print(f"CatBoost model feature_names match summary.json exactly: {match}")

print("\n==================== 4. GEOJSON BOUNDARY INSPECTION ====================")
with open(GEOJSON_PATH, "r") as f:
    gj = json.load(f)
print(f"GeoJSON features count: {len(gj['features'])}")
ward_names = [f["properties"].get("name") for f in gj["features"]]
print(f"Ward names ({len(ward_names)}):", ward_names)

print("\nALL INSPECTIONS COMPLETED!")

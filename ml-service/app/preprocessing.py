import numpy as np
import pandas as pd
from typing import List, Tuple, Dict, Any

def clean_and_preprocess(
    df: pd.DataFrame,
    feature_cols: List[str],
    cat_cols: List[str]
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Applies exact cleaning and imputation rules from Cell 9:
      - NDVI, NDBI, MNDWI clipped/nan if < -1 or > 1
      - albedo clipped to [0, 1]
      - ob_height imputed to 0.0 if no_ob (ob_bldg_frac <= 1e-6)
      - ob_height_std imputed to 0.0 if no_ob
      - h_std -> 0.0, canyon_hw -> 0.0, street_width_m -> 100.0, svf_ground -> 0.9715
      - share_height_ob25d -> 0.0, share_height_measured -> 0.0
      - lcz -> fillna(-1).astype(int).astype(str)
      - season, region_id -> string/categorical with 'MISSING'
      - Validates that numeric features and physics inputs are finite
    Returns:
      (cleaned_df, X_matrix)
    """
    data = df.copy()

    # Index bounds
    for c in ["NDVI", "NDBI", "MNDWI"]:
        if c in data.columns:
            data.loc[(data[c] < -1.0) | (data[c] > 1.0), c] = np.nan

    if "albedo" in data.columns:
        data["albedo"] = data["albedo"].clip(0.0, 1.0).astype(np.float32)

    # Building morphology
    if "ob_height" in data.columns:
        no_ob = data["ob_height"].isna()
        if "ob_bldg_frac" in data.columns:
            no_ob = no_ob & (data["ob_bldg_frac"].fillna(0) <= 1e-6)
        data.loc[no_ob, "ob_height"] = 0.0
        if "ob_height_std" in data.columns:
            data.loc[no_ob & data["ob_height_std"].isna(), "ob_height_std"] = 0.0

    for c, v in [
        ("h_std", 0.0),
        ("canyon_hw", 0.0),
        ("street_width_m", 100.0),
        ("svf_ground", 0.9715),
        ("share_height_ob25d", 0.0),
        ("share_height_measured", 0.0)
    ]:
        if c in data.columns:
            data[c] = data[c].fillna(v).astype(np.float32)

    # Categorical handling
    for c in ["lcz", "region_id", "season"]:
        if c in data.columns:
            if c == "lcz":
                data[c] = data[c].fillna(-1).astype(int)
            data[c] = data[c].astype(str)

    # Extract feature matrix X
    X = data[feature_cols].copy()

    for c in cat_cols:
        if c in X.columns:
            X[c] = X[c].astype(object).where(X[c].notna(), "MISSING").astype(str)

    num_cols = [c for c in feature_cols if c not in cat_cols]
    for c in num_cols:
        if c in X.columns:
            X[c] = pd.to_numeric(X[c], errors="coerce")

    # Filter out rows with non-finite values in numeric features or missing categoricals
    ok = np.ones(len(X), dtype=bool)
    for c in num_cols:
        if c in X.columns:
            ok &= np.isfinite(X[c].to_numpy(dtype=float))
    for c in cat_cols:
        if c in X.columns:
            ok &= X[c].notna().to_numpy()

    data = data.loc[ok].reset_index(drop=True)
    X = X.loc[ok].reset_index(drop=True)

    # Filter out rows with non-finite values in required physics features
    physics_required = [
        "era5_t2m", "era5_ssrd_wm2", "era5_strd_wm2",
        "albedo", "emissivity", "wind_speed",
        "wc_tree", "wc_grass", "wc_water",
        "canyon_hw", "frontal_area_index"
    ]
    physics_ok = np.ones(len(data), dtype=bool)
    for col in physics_required:
        if col in data.columns:
            physics_ok &= np.isfinite(pd.to_numeric(data[col], errors="coerce").to_numpy(dtype=float))

    data = data.loc[physics_ok].reset_index(drop=True)
    X = X.loc[physics_ok].reset_index(drop=True)

    return data, X

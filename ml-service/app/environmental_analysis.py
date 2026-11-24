import logging
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

ENV_FEATURES = [
    "NDVI", "NDBI", "MNDWI", "albedo", "impervious_frac",
    "wc_tree", "wc_grass", "wc_water", "bldg_frac",
    "wind_speed", "rh", "era5_ssrd_wm2", "canyon_hw", "elevation"
]

def compute_environmental_correlations(
    df: pd.DataFrame,
    target_col: str = "LST_predicted"
) -> List[Dict[str, Any]]:
    """
    Computes Pearson correlation coefficients between LST and available environmental variables.
    """
    if target_col not in df.columns:
        return []

    y = df[target_col].to_numpy(dtype=float)
    results = []

    for feat in ENV_FEATURES:
        if feat in df.columns:
            x = pd.to_numeric(df[feat], errors="coerce").to_numpy(dtype=float)
            valid = np.isfinite(x) & np.isfinite(y)
            if np.sum(valid) > 10:
                corr = np.corrcoef(x[valid], y[valid])[0, 1]
                if np.isfinite(corr):
                    results.append({
                        "feature": feat,
                        "correlation": round(float(corr), 4),
                        "direction": "positive" if corr > 0 else "negative",
                        "strength": "strong" if abs(corr) >= 0.5 else "moderate" if abs(corr) >= 0.25 else "weak",
                        "mean_value": round(float(np.mean(x[valid])), 4),
                        "std_value": round(float(np.std(x[valid])), 4),
                        "min_value": round(float(np.min(x[valid])), 4),
                        "max_value": round(float(np.max(x[valid])), 4)
                    })

    results.sort(key=lambda r: abs(r["correlation"]), reverse=True)
    return results

def compute_feature_binned_lst(
    df: pd.DataFrame,
    feature: str,
    target_col: str = "LST_predicted",
    num_bins: int = 10
) -> List[Dict[str, Any]]:
    """
    Binned distribution analysis showing how mean LST changes across deciles of an environmental feature.
    """
    if feature not in df.columns or target_col not in df.columns:
        return []

    sub = df[[feature, target_col]].dropna().copy()
    sub[feature] = pd.to_numeric(sub[feature], errors="coerce")
    sub[target_col] = pd.to_numeric(sub[target_col], errors="coerce")
    sub = sub[np.isfinite(sub[feature]) & np.isfinite(sub[target_col])]

    if len(sub) < num_bins:
        return []

    try:
        sub["bin"] = pd.qcut(sub[feature], q=num_bins, duplicates="drop")
        binned = sub.groupby("bin", observed=True).agg(
            bin_mid=(feature, "mean"),
            mean_lst=(target_col, "mean"),
            count=(target_col, "count")
        ).reset_index()

        output = []
        for _, row in binned.iterrows():
            output.append({
                "bin_label": str(row["bin"]),
                "feature_value": round(float(row["bin_mid"]), 4),
                "mean_lst": round(float(row["mean_lst"]), 2),
                "point_count": int(row["count"])
            })
        return output
    except Exception as e:
        logger.warning(f"Failed to compute binned distribution for {feature}: {e}")
        return []

def compute_regional_environmental_profiles(
    df: pd.DataFrame,
    group_col: str = "analysis_region_id"
) -> List[Dict[str, Any]]:
    """
    Aggregates environmental indicators across spatial regions.
    """
    cols_to_agg = [c for c in ["NDVI", "NDBI", "albedo", "wc_tree", "impervious_frac", "bldg_frac", "wind_speed", "LST_predicted"] if c in df.columns]
    profiles = []

    for rid, g in df.groupby(group_col):
        reg_id = f"R{int(rid)}" if isinstance(rid, (int, np.integer)) else str(rid)
        item = {"region_id": reg_id, "point_count": len(g)}
        for c in cols_to_agg:
            val = pd.to_numeric(g[c], errors="coerce").dropna()
            item[f"mean_{c}"] = round(float(val.mean()), 3) if not val.empty else 0.0
        profiles.append(item)

    return sorted(profiles, key=lambda x: x["region_id"])

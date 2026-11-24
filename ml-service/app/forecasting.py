import logging
import numpy as np
import pandas as pd
from typing import List, Dict, Any, Tuple
from app.config import settings

logger = logging.getLogger(__name__)

DYNAMIC_FEATURES = [
    "era5_t2m", "era5_td2m", "era5_u10", "era5_v10",
    "era5_ssrd_wm2", "era5_strd_wm2",
    "era5_t2m_daymax", "rh", "wind_speed",
    "absorbed_sw", "albedo", "NDVI", "NDBI",
    "MNDWI", "NDWI", "s2_ndvi_dry", "s2_veg_frac",
    "wc_tree", "wc_shrub", "wc_grass", "wc_crop",
    "wc_built", "wc_bare", "wc_water", "wc_wetland",
    "wc_tree_300m", "wc_tree_600m",
    "wc_water_300m", "wc_water_600m",
    "impervious_frac"
]

def generate_2025_forecast(
    historical_df: pd.DataFrame,
    anchor_year: int = 2024,
    forecast_year: int = 2025
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrapolates 2025 dynamic features from historical 2020-2024 data using 2024 anchor + OLS trends.
    Vectorized implementation matching Cell 7 of the notebook.
    """
    keys = ["cell_id", "season"]

    available_dyn = [c for c in DYNAMIC_FEATURES if c in historical_df.columns]
    logger.info(f"Computing OLS trends for {len(available_dyn)} dynamic features over 2020-{anchor_year}")

    # Extract anchor year rows
    anchor = historical_df[historical_df["year"] == anchor_year].copy().reset_index(drop=True)
    if anchor.empty:
        raise ValueError(f"No usable anchor data found for year {anchor_year}")

    # Compute annual averages for each cell and season
    annual = (
        historical_df.groupby(keys + ["year"], observed=True)[available_dyn]
        .mean()
        .reset_index()
    )

    trend_parts = []
    trend_audit = {}
    fallback_slopes = {}

    year_diff = forecast_year - anchor_year  # Typically 1 (2025 - 2024)

    for feat in available_dyn:
        g = annual[keys + ["year", feat]].dropna().copy()
        slope_col = f"{feat}__slope"

        if g.empty:
            slope_series = pd.Series(
                dtype=float,
                index=pd.MultiIndex.from_arrays([[], []], names=keys),
                name=slope_col
            )
            fallback = 0.0
        else:
            g["_xy"] = g["year"] * g[feat]
            g["_xx"] = g["year"] ** 2

            stats = g.groupby(keys, observed=True).agg(
                n=("year", "count"),
                sx=("year", "sum"),
                sy=(feat, "sum"),
                sxy=("_xy", "sum"),
                sx2=("_xx", "sum")
            )

            numerator = stats["n"] * stats["sxy"] - stats["sx"] * stats["sy"]
            denominator = stats["n"] * stats["sx2"] - stats["sx"] ** 2

            slopes = numerator / denominator.replace(0, np.nan)
            slopes = slopes.where(stats["n"] >= 2)
            slope_series = slopes.rename(slope_col)

            fallback = float(slopes.median())
            if not np.isfinite(fallback):
                fallback = 0.0

        trend_parts.append(slope_series)
        fallback_slopes[feat] = fallback
        trend_audit[feat] = {
            "local_slope_groups": int(slope_series.notna().sum()),
            "global_median_slope_fallback": round(fallback, 6)
        }

    # Combine all feature slopes
    trend_wide = pd.concat(trend_parts, axis=1).reset_index()

    # Merge trends into anchor
    forecast = anchor.merge(trend_wide, on=keys, how="left", validate="many_to_one")

    # Extrapolate dynamic features for forecast_year
    for feat in available_dyn:
        slope_col = f"{feat}__slope"
        local_slope = forecast[slope_col].fillna(fallback_slopes[feat])
        forecast[feat] = pd.to_numeric(forecast[feat], errors="coerce") + (local_slope * year_diff)

    # Drop temporary slope columns
    forecast.drop(columns=[f"{feat}__slope" for feat in available_dyn], inplace=True)
    forecast["year"] = forecast_year

    logger.info(f"Forecast generation complete. Projected {len(forecast)} rows to year {forecast_year}")
    return forecast, trend_audit

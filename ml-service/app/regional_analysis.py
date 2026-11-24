import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from app.config import settings

logger = logging.getLogger(__name__)

# Coordinate extents for Pune city grid
PUNE_LAT_MIN = 18.4200
PUNE_LAT_MAX = 18.6200
PUNE_LON_MIN = 73.7400
PUNE_LON_MAX = 73.9800

def assign_8_regions(
    df: pd.DataFrame,
    lat_min: Optional[float] = None,
    lat_max: Optional[float] = None,
    lon_min: Optional[float] = None,
    lon_max: Optional[float] = None
) -> np.ndarray:
    """
    Computes 8-region spatial assignment (R1 to R8) matching Cell 11 of the notebook:
      a = ((lat - lat_min) / lat_span).clip(0, 0.999999)
      b = ((lon - lon_min) / lon_span).clip(0, 0.999999)
      region_id = min(int(a*4), 3) + 1 + min(int(b*2), 1) * 4
    """
    lats = df["lat"].to_numpy(dtype=float)
    lons = df["lon"].to_numpy(dtype=float)

    l_min = lat_min if lat_min is not None else float(np.nanmin(lats))
    l_max = lat_max if lat_max is not None else float(np.nanmax(lats))
    ln_min = lon_min if lon_min is not None else float(np.nanmin(lons))
    ln_max = lon_max if lon_max is not None else float(np.nanmax(lons))

    lat_span = max(l_max - l_min, 1e-9)
    lon_span = max(ln_max - ln_min, 1e-9)

    a = np.clip((lats - l_min) / lat_span, 0.0, 0.999999)
    b = np.clip((lons - ln_min) / lon_span, 0.0, 0.999999)

    region_nums = np.minimum((a * 4).astype(int), 3) + 1 + np.minimum((b * 2).astype(int), 1) * 4
    return region_nums

class WardManager:
    _boundary_gdf: Optional[gpd.GeoDataFrame] = None

    @classmethod
    def get_boundary_gdf(cls) -> gpd.GeoDataFrame:
        if cls._boundary_gdf is None:
            path = settings.BOUNDARY_PATH
            if not path.exists():
                raise FileNotFoundError(f"GeoJSON boundary file not found at {path}")
            gdf = gpd.read_file(path)
            if gdf.crs is None:
                gdf = gdf.set_crs("EPSG:4326")
            else:
                gdf = gdf.to_crs("EPSG:4326")
            cls._boundary_gdf = gdf
        return cls._boundary_gdf

    @classmethod
    def assign_wards(cls, df: pd.DataFrame) -> pd.Series:
        """
        Assigns administrative ward name to each point using spatial join.
        """
        try:
            wards_gdf = cls.get_boundary_gdf()
            points_gdf = gpd.GeoDataFrame(
                df[["lat", "lon"]].copy(),
                geometry=gpd.points_from_xy(df["lon"], df["lat"]),
                crs="EPSG:4326"
            )
            joined = gpd.sjoin(points_gdf, wards_gdf[["name", "geometry"]], how="left", predicate="within")
            # If duplicates occur from boundary edges, take first
            ward_series = joined.groupby(joined.index)["name"].first()
            return ward_series.fillna("PMC Buffer / Rural Periphery")
        except Exception as e:
            logger.warning(f"Spatial join with wards failed: {e}. Falling back to default ward label.")
            return pd.Series(["PMC Urban Ward" for _ in range(len(df))], index=df.index)

def compute_regional_summaries(
    df: pd.DataFrame,
    group_col: str = "analysis_region_id",
    region_prefix: str = "R"
) -> pd.DataFrame:
    """
    Computes summary metrics for each region/ward matching Cell 12:
      mean, median, std, p10, p90, mean_physics_lst, mean_catboost_residual
    """
    rows = []
    for rid, g in df.groupby(group_col):
        z = g["LST_predicted"].to_numpy(dtype=float)
        phys = g["LST_physics_C"].to_numpy(dtype=float) if "LST_physics_C" in g.columns else np.zeros_like(z)
        resid = g["LST_residual_pred_C"].to_numpy(dtype=float) if "LST_residual_pred_C" in g.columns else np.zeros_like(z)

        reg_label = f"{region_prefix}{int(rid)}" if isinstance(rid, (int, np.integer)) else str(rid)

        rows.append({
            "region_id": reg_label,
            "point_count": int(len(g)),
            "mean_predicted_lst_C": round(float(np.mean(z)), 3),
            "median_predicted_lst_C": round(float(np.median(z)), 3),
            "std_predicted_lst_C": round(float(np.std(z)), 3),
            "min_predicted_lst_C": round(float(np.min(z)), 3),
            "max_predicted_lst_C": round(float(np.max(z)), 3),
            "p10_predicted_lst_C": round(float(np.percentile(z, 10)), 3),
            "p90_predicted_lst_C": round(float(np.percentile(z, 90)), 3),
            "mean_physics_lst_C": round(float(np.mean(phys)), 3),
            "mean_catboost_residual_C": round(float(np.mean(resid)), 3)
        })

    summary_df = pd.DataFrame(rows)
    if "region_id" in summary_df.columns:
        summary_df = summary_df.sort_values("region_id").reset_index(drop=True)
    return summary_df

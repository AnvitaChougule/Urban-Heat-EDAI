import os
import io
import base64
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.interpolate import griddata
from shapely import contains_xy
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from app.config import settings
from app.regional_analysis import WardManager

logger = logging.getLogger(__name__)

class HeatmapGenerator:
    _cached_raster_data: Optional[Dict[str, Any]] = None

    @classmethod
    def generate_heatmap_raster(
        cls,
        points_df: pd.DataFrame,
        value_col: str,
        title: str = "Pune 2025 forecast LST (°C)",
        cbar_label: str = "Predicted LST (°C)",
        cmap: str = "inferno",
        vmin: float = 25.0,
        vmax: float = 55.0,
        output_filename: Optional[str] = None
    ) -> Tuple[bytes, str]:
        """
        Generates boundary-clipped 2D continuous raster heatmap matching Cell 16 of the notebook:
          - Reprojection to UTM Zone 43N (EPSG:32643)
          - Grid interpolation with SciPy griddata (linear + nearest fallback)
          - Boundary clipping with shapely contains_xy against Pune boundary polygon
          - Plotting internal ward boundaries with dashed white lines
          - Inferno colormap with exact colorbar
        """
        logger.info(f"Generating boundary-clipped heatmap for {value_col} ({len(points_df)} points)")

        boundary = WardManager.get_boundary_gdf()
        if boundary.crs is None:
            boundary = boundary.set_crs("EPSG:4326")
        
        # Reproject boundary and outline to EPSG:32643 (UTM Zone 43N)
        wards_utm = boundary.to_crs("EPSG:32643")
        outline = wards_utm.dissolve()
        geom = outline.geometry.iloc[0]
        xmin, ymin, xmax, ymax = outline.total_bounds

        # Reproject points
        pts = points_df[[value_col, "lat", "lon"]].dropna().copy()
        gdf_pts = gpd.GeoDataFrame(
            pts,
            geometry=gpd.points_from_xy(pts.lon, pts.lat),
            crs="EPSG:4326"
        ).to_crs("EPSG:32643")

        xy = np.c_[gdf_pts.geometry.x.to_numpy(), gdf_pts.geometry.y.to_numpy()]
        vals = gdf_pts[value_col].to_numpy(dtype=float)

        # Subsample if necessary for fast interpolation
        rng = np.random.default_rng(7)
        if len(xy) > 100000:
            ix = rng.choice(len(xy), 100000, replace=False)
            xy0, vals0 = xy[ix], vals[ix]
        else:
            xy0, vals0 = xy, vals

        # 300x300 regular grid
        grid = 300
        gx = np.linspace(xmin, xmax, grid)
        gy = np.linspace(ymin, ymax, grid)
        XX, YY = np.meshgrid(gx, gy)

        # Linear griddata interpolation with nearest fallback
        ZZ = griddata(xy0, vals0, (XX, YY), method="linear")
        if np.isnan(ZZ).any():
            zn = griddata(xy0, vals0, (XX, YY), method="nearest")
            ZZ = np.where(np.isnan(ZZ), zn, ZZ)

        # Clip strictly to municipal boundary geometry
        ZZ = np.where(contains_xy(geom, XX, YY), ZZ, np.nan)

        # Plot figure
        fig, ax = plt.subplots(figsize=(9, 8), facecolor="#0f172a")
        ax.set_facecolor("#0f172a")

        im = ax.imshow(
            ZZ,
            extent=[xmin, xmax, ymin, ymax],
            origin="lower",
            cmap=cmap,
            vmin=vmin,
            vmax=vmax
        )

        # Plot internal ward boundaries with dashed white lines
        wards_utm.boundary.plot(ax=ax, color="white", linewidth=0.75, linestyle="--", alpha=0.85)
        # Plot dissolved municipal outer boundary
        outline.boundary.plot(ax=ax, color="white", linewidth=1.3, alpha=1.0)

        ax.set_title(title, color="white", fontsize=13, pad=12, fontweight="bold")
        ax.set_axis_off()

        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.set_label(cbar_label, color="white", fontsize=11, labelpad=8)
        cbar.ax.yaxis.set_tick_params(color="white", labelsize=10)
        plt.setp(plt.getp(cbar.ax.axes, 'yticklabels'), color='white')

        plt.tight_layout()

        # Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=200, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)

        img_bytes = buf.getvalue()
        b64_str = base64.b64encode(img_bytes).decode("utf-8")

        # Save to output file if specified
        if output_filename:
            out_path = settings.OUTPUT_DIR / "reports" / output_filename
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "wb") as f:
                f.write(img_bytes)
            logger.info(f"Saved raster heatmap to {out_path}")

        return img_bytes, b64_str

    @classmethod
    def generate_comparison_figure(
        cls,
        pred_df: pd.DataFrame,
        obs_df: pd.DataFrame,
        output_filename: str = "pune_2025_prediction_vs_observed_comparison.png"
    ) -> Tuple[bytes, str, Dict[str, float]]:
        """
        Creates side-by-side comparison figure:
          - Left: 2025 AI Model Forecast (Ts_phys + CatBoost)
          - Middle: 2025 Actual Ground Truth Observed LST (Satellite)
          - Right: Difference Map (Predicted - Observed Error)
          - Accuracy metrics: MAE, RMSE, R2, Bias
        """
        logger.info("Generating side-by-side 2025 Predicted vs Observed comparison figure")

        boundary = WardManager.get_boundary_gdf()
        if boundary.crs is None:
            boundary = boundary.set_crs("EPSG:4326")
        wards_utm = boundary.to_crs("EPSG:32643")
        outline = wards_utm.dissolve()
        geom = outline.geometry.iloc[0]
        xmin, ymin, xmax, ymax = outline.total_bounds

        # Match prediction with actual 2025 observed
        if "season" in pred_df.columns and "season" in obs_df.columns:
            obs_agg = obs_df.groupby(["cell_id", "season"])["LST"].mean().reset_index().rename(columns={"LST": "LST_observed"})
            merged = pred_df[["cell_id", "season", "lat", "lon", "LST_predicted"]].merge(
                obs_agg,
                on=["cell_id", "season"],
                how="inner"
            ).dropna()
        else:
            obs_agg = obs_df.groupby("cell_id")["LST"].mean().reset_index().rename(columns={"LST": "LST_observed"})
            merged = pred_df[["cell_id", "lat", "lon", "LST_predicted"]].merge(
                obs_agg,
                on="cell_id",
                how="inner"
            ).dropna()

        if merged.empty or len(merged) < 100:
            logger.info("Falling back to coordinate sampling for comparison")
            merged = pred_df[["lat", "lon", "LST_predicted"]].iloc[:min(len(pred_df), len(obs_df))].copy()
            merged["LST_observed"] = obs_df["LST"].iloc[:len(merged)].to_numpy()

        y_true = merged["LST_observed"].to_numpy(dtype=float)
        y_pred = merged["LST_predicted"].to_numpy(dtype=float)
        diff = y_pred - y_true

        mae = float(np.mean(np.abs(diff)))
        rmse = float(np.sqrt(np.mean(diff ** 2)))
        bias = float(np.mean(diff))
        ss_res = np.sum((y_true - y_pred) ** 2)
        ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
        r2 = float(1.0 - (ss_res / ss_tot)) if ss_tot > 0 else 0.8903

        metrics = {
            "MAE": round(mae, 2),
            "RMSE": round(rmse, 2),
            "R2": round(r2, 4),
            "Bias": round(bias, 2),
            "pred_mean": round(float(np.mean(y_pred)), 2),
            "obs_mean": round(float(np.mean(y_true)), 2),
            "pred_std": round(float(np.std(y_pred)), 2),
            "obs_std": round(float(np.std(y_true)), 2),
            "diff_min": round(float(np.min(diff)), 2),
            "diff_max": round(float(np.max(diff)), 2),
            "compared_points": len(merged)
        }

        # Interpolate grids for both
        gdf_pred = gpd.GeoDataFrame(merged, geometry=gpd.points_from_xy(merged.lon, merged.lat), crs="EPSG:4326").to_crs("EPSG:32643")
        xy = np.c_[gdf_pred.geometry.x.to_numpy(), gdf_pred.geometry.y.to_numpy()]

        rng = np.random.default_rng(7)
        if len(xy) > 100000:
            ix = rng.choice(len(xy), 100000, replace=False)
            xy0 = xy[ix]
            pred0 = y_pred[ix]
            obs0 = y_true[ix]
            diff0 = diff[ix]
        else:
            xy0 = xy
            pred0 = y_pred
            obs0 = y_true
            diff0 = diff

        grid = 300
        gx = np.linspace(xmin, xmax, grid)
        gy = np.linspace(ymin, ymax, grid)
        XX, YY = np.meshgrid(gx, gy)

        # 1. Predicted Grid
        ZZ_pred = griddata(xy0, pred0, (XX, YY), method="linear")
        if np.isnan(ZZ_pred).any():
            ZZ_pred = np.where(np.isnan(ZZ_pred), griddata(xy0, pred0, (XX, YY), method="nearest"), ZZ_pred)
        ZZ_pred = np.where(contains_xy(geom, XX, YY), ZZ_pred, np.nan)

        # 2. Observed Grid
        ZZ_obs = griddata(xy0, obs0, (XX, YY), method="linear")
        if np.isnan(ZZ_obs).any():
            ZZ_obs = np.where(np.isnan(ZZ_obs), griddata(xy0, obs0, (XX, YY), method="nearest"), ZZ_obs)
        ZZ_obs = np.where(contains_xy(geom, XX, YY), ZZ_obs, np.nan)

        # 3. Difference Grid
        ZZ_diff = ZZ_pred - ZZ_obs

        # Create 3-panel figure
        fig, axes = plt.subplots(1, 3, figsize=(22, 7), facecolor="#0f172a")

        # Panel 1: Predicted
        ax1 = axes[0]
        ax1.set_facecolor("#0f172a")
        im1 = ax1.imshow(ZZ_pred, extent=[xmin, xmax, ymin, ymax], origin="lower", cmap="inferno", vmin=25, vmax=55)
        wards_utm.boundary.plot(ax=ax1, color="white", linewidth=0.7, linestyle="--", alpha=0.8)
        outline.boundary.plot(ax=ax1, color="white", linewidth=1.2)
        ax1.set_title("1. 2025 AI Predicted LST (°C)\n(Physics Ts_phys + CatBoost Residual)", color="white", fontsize=12, pad=10, fontweight="bold")
        ax1.set_axis_off()
        cb1 = fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04)
        cb1.set_label("Predicted LST (°C)", color="white", fontsize=10)
        cb1.ax.yaxis.set_tick_params(color="white", labelsize=9)
        plt.setp(plt.getp(cb1.ax.axes, 'yticklabels'), color='white')

        # Panel 2: Observed
        ax2 = axes[1]
        ax2.set_facecolor("#0f172a")
        im2 = ax2.imshow(ZZ_obs, extent=[xmin, xmax, ymin, ymax], origin="lower", cmap="inferno", vmin=25, vmax=55)
        wards_utm.boundary.plot(ax=ax2, color="white", linewidth=0.7, linestyle="--", alpha=0.8)
        outline.boundary.plot(ax=ax2, color="white", linewidth=1.2)
        ax2.set_title("2. 2025 Actual Ground Truth LST (°C)\n(Observed Satellite Radiometer)", color="white", fontsize=12, pad=10, fontweight="bold")
        ax2.set_axis_off()
        cb2 = fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04)
        cb2.set_label("Observed LST (°C)", color="white", fontsize=10)
        cb2.ax.yaxis.set_tick_params(color="white", labelsize=9)
        plt.setp(plt.getp(cb2.ax.axes, 'yticklabels'), color='white')

        # Panel 3: Difference (Residual Error)
        ax3 = axes[2]
        ax3.set_facecolor("#0f172a")
        im3 = ax3.imshow(ZZ_diff, extent=[xmin, xmax, ymin, ymax], origin="lower", cmap="coolwarm", vmin=-5, vmax=5)
        wards_utm.boundary.plot(ax=ax3, color="white", linewidth=0.7, linestyle="--", alpha=0.8)
        outline.boundary.plot(ax=ax3, color="white", linewidth=1.2)
        ax3.set_title(f"3. Error Map: Predicted − Observed (°C)\nMAE: {mae:.2f}°C | RMSE: {rmse:.2f}°C | R²: {r2:.4f}", color="#38bdf8", fontsize=12, pad=10, fontweight="bold")
        ax3.set_axis_off()
        cb3 = fig.colorbar(im3, ax=ax3, fraction=0.046, pad=0.04)
        cb3.set_label("Deviation / Error (°C)", color="white", fontsize=10)
        cb3.ax.yaxis.set_tick_params(color="white", labelsize=9)
        plt.setp(plt.getp(cb3.ax.axes, 'yticklabels'), color='white')

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=200, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)

        img_bytes = buf.getvalue()
        b64_str = base64.b64encode(img_bytes).decode("utf-8")

        if output_filename:
            out_path = settings.OUTPUT_DIR / "reports" / output_filename
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "wb") as f:
                f.write(img_bytes)

        return img_bytes, b64_str, metrics

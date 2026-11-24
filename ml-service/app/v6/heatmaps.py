"""Raster heatmaps of the v6 model on the real 100 m grid (no interpolation).

Each 100 m cell is one pixel (row / col of the UTM 43N grid), so the map is exact. Wards are drawn in the same UTM
projection; axis ticks are labelled in longitude / latitude. Predicted and measured maps of a season share one colour
scale. Values: 2025 out-of-sample v6 predictions (cv_predictions.parquet, model never saw 2025) and measured Landsat LST,
averaged per cell over the season's dates.

Images are rendered once and cached as PNG in outputs/heatmaps_v6/.
"""
import io
import logging
import threading
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from app.config import settings
from app.v6 import paths
from app.v6.paths import r as _r

logger = logging.getLogger(__name__)

SEASONS = ["Pre-Monsoon", "Post-Monsoon", "Winter", "All"]
KINDS = ["predicted", "observed", "error", "comparison"]
OUT_DIR = settings.OUTPUT_DIR / "heatmaps_v6"
UTM = "EPSG:32643"
_LOCK = threading.Lock()
_CACHE: Dict[str, Any] = {}


def _grid() -> Dict[str, Any]:
    """Cell -> (row, col) and the UTM extent of the 100 m grid."""
    if "grid" in _CACHE:
        return _CACHE["grid"]
    p = paths.find("pune_static.parquet")
    if not p:
        raise FileNotFoundError("pune_static.parquet not found")
    s = pd.read_parquet(p, columns=["cell_id", "row", "col", "x", "y"]).drop_duplicates("cell_id").set_index("cell_id")
    nrow, ncol = int(s["row"].max()) + 1, int(s["col"].max()) + 1
    # x = x0 + 100 col, y = y0 - 100 row (cell centres); extent covers the cell edges
    x0 = float((s["x"] - 100 * s["col"]).iloc[0])
    y0 = float((s["y"] + 100 * s["row"]).iloc[0])
    extent = (x0 - 50, x0 + 100 * (ncol - 1) + 50, y0 - 100 * (nrow - 1) - 50, y0 + 50)
    # cells whose centre lies inside the municipal (2017 ward) boundary: the map is clipped to these
    from shapely import contains_xy
    _, outline = _wards()
    s["inside"] = contains_xy(outline.geometry.iloc[0], s["x"].to_numpy(), s["y"].to_numpy())
    _CACHE["grid"] = {"cells": s, "nrow": nrow, "ncol": ncol, "extent": extent,
                      "view": tuple(outline.total_bounds)}
    return _CACHE["grid"]


def municipal(cell_ids) -> np.ndarray:
    """Boolean mask: is each cell inside the municipal (2017 ward) boundary? Used to clip every map the same way."""
    try:
        inside = _grid()["cells"]["inside"]
    except Exception:
        return np.ones(len(cell_ids), bool)
    return inside.reindex(pd.Index(cell_ids)).fillna(False).to_numpy(bool)


def _wards():
    if "wards" in _CACHE:
        return _CACHE["wards"]
    import geopandas as gpd
    w = gpd.read_file(settings.BOUNDARY_PATH)
    if w.crs is None:
        w = w.set_crs("EPSG:4326")
    w = w.to_crs(UTM)
    _CACHE["wards"] = (w, w.dissolve())
    return _CACHE["wards"]


def _values(season: str) -> pd.DataFrame:
    """Per-cell 2025 means for a season: pred, obs, err."""
    key = f"vals_{season}"
    if key in _CACHE:
        return _CACHE[key]
    from app.v6 import holdout
    d = holdout._abs_frame("temporal")
    if d is None:
        raise FileNotFoundError("cv_predictions.parquet not found")
    if season != "All":
        d = d[d["season"] == season]
    if d.empty:
        raise ValueError(f"no 2025 data for season {season}")
    v = d.groupby("cell_id").agg(pred=("pred", "mean"), obs=("LST", "mean"), dates=("LST", "size"))
    inside = _grid()["cells"]["inside"]
    v = v[inside.reindex(v.index).fillna(False).to_numpy(bool)]       # municipal area only
    v["err"] = v["pred"] - v["obs"]
    _CACHE[key] = v
    return v


def _raster(v: pd.Series) -> np.ndarray:
    g = _grid()
    G = np.full((g["nrow"], g["ncol"]), np.nan, dtype=float)
    c = g["cells"].reindex(v.index)
    ok = c["row"].notna().to_numpy()
    G[c["row"].to_numpy()[ok].astype(int), c["col"].to_numpy()[ok].astype(int)] = v.to_numpy()[ok]
    return G


def _scale(season: str) -> Tuple[float, float, float]:
    v = _values(season)
    both = np.concatenate([v["pred"].to_numpy(), v["obs"].to_numpy()])
    lo, hi = np.nanpercentile(both, [1, 99])
    e = float(np.nanpercentile(np.abs(v["err"].to_numpy()), 99))
    return float(np.floor(lo * 2) / 2), float(np.ceil(hi * 2) / 2), max(1.0, float(np.ceil(e * 2) / 2))


def _lonlat_ticks(ax):
    """Label UTM axes in longitude / latitude (sub-cell accurate at the grid centre)."""
    from pyproj import Transformer
    t = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    lon0, _ = t.transform(x0, ym)
    lon1, _ = t.transform(x1, ym)
    _, lat0 = t.transform(xm, y0)
    _, lat1 = t.transform(xm, y1)
    inv = Transformer.from_crs("EPSG:4326", UTM, always_xy=True)
    lons = np.arange(np.ceil(lon0 / 0.025) * 0.025, lon1, 0.025)
    lats = np.arange(np.ceil(lat0 / 0.025) * 0.025, lat1, 0.025)
    ax.set_xticks([inv.transform(lo, (lat0 + lat1) / 2)[0] for lo in lons])
    ax.set_xticklabels([f"{lo:.3f}" for lo in lons], fontsize=9)
    ax.set_yticks([inv.transform((lon0 + lon1) / 2, la)[1] for la in lats])
    ax.set_yticklabels([f"{la:.3f}" for la in lats], fontsize=9)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xlabel("Longitude", fontsize=9)
    ax.set_ylabel("Latitude", fontsize=9)


def _panel(fig, ax, G, cmap, vmin, vmax, title, cbar_label):
    import matplotlib.pyplot as plt
    g = _grid()
    wards, outline = _wards()
    cm = plt.get_cmap(cmap).copy()
    cm.set_bad("white")
    im = ax.imshow(np.ma.masked_invalid(G), extent=g["extent"], origin="upper", cmap=cm, vmin=vmin, vmax=vmax,
                   interpolation="nearest")
    wards.boundary.plot(ax=ax, color="#22d3ee", linewidth=0.9, linestyle=(0, (6, 2, 1, 2)))   # internal: dash-dot
    outline.boundary.plot(ax=ax, color="#22d3ee", linewidth=1.5)                              # municipal outline
    ax.set_aspect("equal")
    xmin, ymin, xmax, ymax = g["view"]
    pad = 600
    ax.set_xlim(xmin - pad, xmax + pad)
    ax.set_ylim(ymin - pad, ymax + pad)
    _lonlat_ticks(ax)
    ax.set_title(title, fontsize=11)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label(cbar_label, fontsize=10)
    return im


SEASON_TEXT = {"All": "all 2025 dates"}


def render(season: str = "Pre-Monsoon", kind: str = "predicted", force: bool = False) -> bytes:
    if season not in SEASONS:
        raise ValueError(f"season must be one of {SEASONS}")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"pune_2025_{season.replace('-', '').lower()}_{kind}.png"
    with _LOCK:
        if path.exists() and not force:
            return path.read_bytes()
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        v = _values(season)
        vmin, vmax, emax = _scale(season)
        stxt = SEASON_TEXT.get(season, season)
        n = int(v["dates"].max())
        pred_t = f"Pune — 2025 LST, v6 model predicted ({stxt})\nout-of-sample (trained 2020–2024); Pune 2017 ward outline"
        obs_t = f"Pune — 2025 LST, Landsat measured ({stxt})\nmean of {n} clear date{'s' if n != 1 else ''}; Pune 2017 ward outline"
        err_t = f"Pune — 2025 prediction error ({stxt})\nv6 predicted − measured; red = model too warm"
        if kind == "comparison":
            fig, axes = plt.subplots(1, 3, figsize=(24, 7.6))
            _panel(fig, axes[0], _raster(v["pred"]), "inferno", vmin, vmax, pred_t, "Predicted land surface temperature (°C)")
            _panel(fig, axes[1], _raster(v["obs"]), "inferno", vmin, vmax, obs_t, "Measured land surface temperature (°C)")
            _panel(fig, axes[2], _raster(v["err"]), "RdBu_r", -emax, emax, err_t, "Error (°C)")
        else:
            fig, ax = plt.subplots(figsize=(10, 8.2))
            if kind == "predicted":
                _panel(fig, ax, _raster(v["pred"]), "inferno", vmin, vmax, pred_t, "Predicted land surface temperature (°C)")
            elif kind == "observed":
                _panel(fig, ax, _raster(v["obs"]), "inferno", vmin, vmax, obs_t, "Measured land surface temperature (°C)")
            else:
                _panel(fig, ax, _raster(v["err"]), "RdBu_r", -emax, emax, err_t, "Error (°C)")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        data = buf.getvalue()
        path.write_bytes(data)
        logger.info(f"[v6 heatmap] wrote {path.name}")
        return data


def info() -> Dict[str, Any]:
    out = {"available": True, "year": 2025, "seasons": [], "kinds": KINDS,
           "note": "Exact 100 m cells (no interpolation). Predicted = v6 model out-of-sample; measured = Landsat LST; "
                   "values are per-cell means over the season's 2025 dates. Predicted and measured share a colour scale."}
    for s in SEASONS:
        try:
            v = _values(s)
        except (ValueError, FileNotFoundError):
            continue
        vmin, vmax, emax = _scale(s)
        e = v["err"]
        out["seasons"].append({
            "season": s, "cells": int(len(v)), "dates": int(v["dates"].max()), "scale_C": [vmin, vmax],
            "predicted_mean_C": _r(v["pred"].mean(), 2), "observed_mean_C": _r(v["obs"].mean(), 2),
            "predicted_p90_C": _r(np.percentile(v["pred"], 90), 2), "observed_p90_C": _r(np.percentile(v["obs"], 90), 2),
            "cell_MAE_C": _r(e.abs().mean(), 2), "cell_bias_C": _r(e.mean(), 2),
            "cell_R2": _r(1 - (e ** 2).sum() / ((v["obs"] - v["obs"].mean()) ** 2).sum(), 3)})
    if not out["seasons"]:
        return {"available": False, "error": "cv_predictions.parquet / pune_static.parquet not found"}
    return out

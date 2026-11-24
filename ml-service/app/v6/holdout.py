"""2025 out-of-sample results of the v6 model, from cv_predictions.parquet (written by train_pune.py).

Absolute LST for a 2025 date = weather-only date level (scene_level_pred, no 2025 LST used) + spatial anomaly from the
physics baseline + monotone XGBoost residual. The model never saw 2025:
  temporal        trained on 2020-2024, every cell, tested on 2025 (headline; duplicate rows from resampling removed)
  spatio-temporal also never saw the cell's 2 km block (strictest)
"""
import threading
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from app.v6 import paths
from app.v6.paths import r as _r, region_label

MAIN = "baseline + constrained residual (main) |anom"
COMPARE = {"Physics baseline only": "physics baseline only |anom",
           "Constrained XGBoost (no physics)": "constrained XGBoost (anomaly, no physics) |anom",
           "Physics + constrained residual (v6 main)": MAIN}
V5_ABS = "v5-style XGBoost (free, on LST) |abs"
SEASONS = ["Winter", "Pre-Monsoon", "Monsoon", "Post-Monsoon"]
_CACHE: Dict[str, Any] = {}
_LOCK = threading.Lock()


def _metrics(obs, pred) -> Dict[str, Any]:
    obs, pred = np.asarray(obs, float), np.asarray(pred, float)
    ok = np.isfinite(obs) & np.isfinite(pred)
    obs, pred = obs[ok], pred[ok]
    if len(obs) < 3:
        return {"n": int(len(obs))}
    e = pred - obs
    ss = ((obs - obs.mean()) ** 2).sum()
    return {"n": int(len(obs)), "MAE": _r(np.abs(e).mean()), "RMSE": _r(np.sqrt((e ** 2).mean())),
            "bias": _r(e.mean()), "R2": _r(1 - (e ** 2).sum() / ss if ss > 0 else np.nan)}


def _pcts(x) -> Dict[str, Any]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return {}
    return {"P10": _r(np.percentile(x, 10), 2), "P50": _r(np.percentile(x, 50), 2), "P90": _r(np.percentile(x, 90), 2),
            "mean": _r(x.mean(), 2), "max": _r(x.max(), 2)}


def _load() -> Optional[pd.DataFrame]:
    with _LOCK:
        if "cv" in _CACHE:
            return _CACHE["cv"]
        cv = paths.table("cv_predictions.parquet")
        if cv is not None:
            cv = cv.copy()
            cv["season"] = cv["season"].astype(str)
        _CACHE["cv"] = cv
        return cv


def _abs_frame(set_name: str) -> Optional[pd.DataFrame]:
    cv = _load()
    if cv is None:
        return None
    key = f"abs_{set_name}"
    if key in _CACHE:
        return _CACHE[key]
    d = cv[cv["set"] == set_name].drop_duplicates(["cell_id", "scene_id"]).copy()
    d["pred"] = d["scene_level_pred"] + d[MAIN]
    cal = paths.table("calibration.json") or {}
    c = float(cal.get("conformal_factor", 1.0))
    sig = float(cal.get("sigma_date_level_C", 0.0) or 0.0)
    if {"q10_anom_raw", "q90_anom_raw"} <= set(d.columns):
        lo = np.maximum(d[MAIN] - np.minimum(d["q10_anom_raw"], d["q90_anom_raw"]), 0)
        hi = np.maximum(np.maximum(d["q10_anom_raw"], d["q90_anom_raw"]) - d[MAIN], 0)
        # date level is predicted from weather: widen by 1.2816 * sigma in quadrature (calibration.json note)
        d["lo80"] = d["pred"] - np.sqrt((c * lo) ** 2 + (1.2816 * sig) ** 2)
        d["hi80"] = d["pred"] + np.sqrt((c * hi) ** 2 + (1.2816 * sig) ** 2)
    _CACHE[key] = d
    return d


def available() -> bool:
    return _load() is not None


def summary_2025() -> Dict[str, Any]:
    """Headline numbers for the dashboard / prediction page: v6 model vs measured Landsat LST, 2025."""
    if "summary" in _CACHE:
        return _CACHE["summary"]
    d = _abs_frame("temporal")
    if d is None:
        return {"available": False, "error": "cv_predictions.parquet not found",
                "note": "Attach the training output cv_predictions.parquet to show 2025 out-of-sample results."}
    st = _abs_frame("spatio-temporal")
    out: Dict[str, Any] = {
        "available": True, "year": 2025,
        "model": "EDAI v6: fitted energy balance + monotone XGBoost residual (trained 2020-2024)",
        "method": "Out-of-sample: the model never saw any 2025 data. Each 2025 Landsat date's city level comes from a "
                  "weather-only model (ERA5 of that date), the within-city pattern from the physics baseline + residual.",
        "n_rows": int(len(d)), "n_cells": int(d["cell_id"].nunique()), "n_dates": int(d["scene_id"].nunique()),
        "dates": sorted(d["scene_id"].astype(str).unique()),
        "metrics": _metrics(d["LST"], d["pred"]),
        "predicted": _pcts(d["pred"]), "measured": _pcts(d["LST"]),
        "strict_spatio_temporal": ({"metrics": _metrics(st["LST"], st["pred"]), "predicted": _pcts(st["pred"]),
                                    "note": "also never saw the cell's 2 km block"} if st is not None and len(st) else None),
    }
    if "lo80" in d:
        out["interval80_coverage"] = _r(float(((d["LST"] >= d["lo80"]) & (d["LST"] <= d["hi80"])).mean()), 3)
    out["by_season"] = []
    for s in SEASONS:
        g = d[d["season"] == s]
        if len(g):
            out["by_season"].append({"season": s, "dates": int(g["scene_id"].nunique()), **{"metrics": _metrics(g["LST"], g["pred"])},
                                     "predicted": _pcts(g["pred"]), "measured": _pcts(g["LST"])})
    # 2024 measured per region from the dataset (all clear dates, same cleaning as the trends page)
    prev = {}
    try:
        from app.v6 import trends
        sm = trends._season_means()
        p = sm[sm["year"] == 2024]
        w = p.groupby("region_id").apply(lambda g: np.average(g["LST"], weights=g["n_points"]))
        prev = {int(k): float(v) for k, v in w.items()}
    except Exception:
        prev = {}
    regs = []
    for rid, g in d.groupby("region_id"):
        rid = int(rid)
        regs.append({"region_id": f"R{rid}", "label": region_label(rid), "rows": int(len(g)),
                     "measured_2025_C": _r(g["LST"].mean(), 2), "predicted_2025_C": _r(g["pred"].mean(), 2),
                     "predicted_lo80_C": _r(g["lo80"].mean(), 2) if "lo80" in g else None,
                     "predicted_hi80_C": _r(g["hi80"].mean(), 2) if "hi80" in g else None,
                     "measured_p90_C": _r(np.percentile(g["LST"], 90), 2), "predicted_p90_C": _r(np.percentile(g["pred"], 90), 2),
                     "measured_2024_C": _r(prev.get(rid), 2), **_metrics(g["LST"], g["pred"])})
    out["by_region"] = regs
    out["by_date"] = [{"date": str(k), "season": g["season"].iloc[0], "measured_city_mean_C": _r(g["LST"].mean(), 2),
                       "predicted_city_mean_C": _r(g["pred"].mean(), 2), "weather_only_date_level_C": _r(g["scene_level_pred"].mean(), 2),
                       "MAE": _metrics(g["LST"], g["pred"]).get("MAE")}
                      for k, g in d.groupby("scene_id")]
    out["notes"] = ["Land-surface temperature at the ~10:30 Landsat overpass, pooled over every 100 m cell and 2025 date.",
                    "This replaces the old CatBoost '2025 forecast', which replayed 2024's weather (incl. a hot 2 May date) "
                    "and over-stated the hottest 10 % by ~6 degC."]
    _CACHE["summary"] = out
    return out


_XY: Dict[str, Any] = {}


def map_2025(max_points: int = 15000, value: str = "error", season: Optional[str] = None,
             region: Optional[str] = None) -> Dict[str, Any]:
    """Per-cell 2025 means (predicted, measured, error) for a map, optionally for one season / region."""
    d = _abs_frame("temporal")
    if d is None:
        return {"available": False, "error": "cv_predictions.parquet not found"}
    if season and season != "All":
        d = d[d["season"] == season]
    if region and region not in ("All", "ALL"):
        d = d[d["region_id"] == int(str(region).lstrip("Rr"))]
    if d.empty:
        return {"available": True, "cells": 0, "points": [], "error_percentiles": {}}
    if "xy" not in _XY:
        p = paths.find("pune_static.parquet")
        _XY["xy"] = pd.read_parquet(p, columns=["cell_id", "lat", "lon"]).drop_duplicates("cell_id").set_index("cell_id") if p else None
    xy = _XY["xy"]
    c = d.groupby("cell_id").agg(pred=("pred", "mean"), obs=("LST", "mean"), region=("region_id", "first"), n=("LST", "size"))
    c["err"] = c["pred"] - c["obs"]
    try:   # municipal area only (cells inside the 2017 ward boundary), same as the raster heatmaps
        from app.v6 import heatmaps
        inside = heatmaps._grid()["cells"]["inside"]
        c = c[inside.reindex(c.index).fillna(False).to_numpy(bool)]
    except Exception:
        pass
    if xy is not None:
        c = c.join(xy, how="inner")
    if len(c) > max_points:
        c = c.sample(max_points, random_state=0)
    return {"available": True, "cells": int(d["cell_id"].nunique()),
            "error_percentiles": _pcts(c["err"]),
            "points": [{"lat": _r(r.lat, 5), "lon": _r(r.lon, 5), "pred": _r(r.pred, 1), "obs": _r(r.obs, 1),
                        "err": _r(r.err, 2), "region": int(r.region), "dates": int(r.n)} for r in c.itertuples()]}


def model_vs_actual() -> Dict[str, Any]:
    """All CV sets: each model version against measured LST (for the validation page)."""
    if "mva" in _CACHE:
        return _CACHE["mva"]
    cv = _load()
    if cv is None:
        return {"available": False, "error": "cv_predictions.parquet not found"}
    out = {"available": True, "sets": []}
    labels = {"spatial": "Spatial CV 2020-24 (unseen 2 km blocks): within-date pattern",
              "temporal": "2025 hold-out (unseen year): absolute LST",
              "spatio-temporal": "2025 + unseen 2 km blocks (strictest): absolute LST"}
    for s in ("spatial", "temporal", "spatio-temporal"):
        g = cv[cv["set"] == s].drop_duplicates(["cell_id", "scene_id"])
        if g.empty:
            continue
        rows = []
        for name, col in COMPARE.items():
            if col not in g:
                continue
            if s == "spatial":       # pattern only: anomaly vs observed anomaly
                rows.append({"model": name, **_metrics(g["lst_anom"], g[col])})
            else:
                rows.append({"model": name, **_metrics(g["LST"], g["scene_level_pred"] + g[col])})
        if V5_ABS in g:
            if s == "spatial":
                rows.append({"model": "v5-style XGBoost (free)", **_metrics(g["lst_anom"], g[V5_ABS] - g["lst_scene_mean"])})
            else:
                rows.append({"model": "v5-style XGBoost (free)", **_metrics(g["LST"], g[V5_ABS])})
        # scatter sample of the main model
        smp = g.sample(min(len(g), 1500), random_state=0)
        if s == "spatial":
            sc = [{"obs": _r(a, 2), "pred": _r(b, 2)} for a, b in zip(smp["lst_anom"], smp[MAIN])]
        else:
            sc = [{"obs": _r(a, 2), "pred": _r(b, 2)} for a, b in zip(smp["LST"], smp["scene_level_pred"] + smp[MAIN])]
        by_season = []
        for se in SEASONS:
            gs = g[g["season"] == se]
            if len(gs):
                y = gs["lst_anom"] if s == "spatial" else gs["LST"]
                p = gs[MAIN] if s == "spatial" else gs["scene_level_pred"] + gs[MAIN]
                by_season.append({"season": se, **_metrics(y, p)})
        out["sets"].append({"set": s, "label": labels[s], "rows": int(len(g)), "models": rows,
                            "scatter": sc, "by_season": by_season, "target": "anomaly" if s == "spatial" else "absolute"})
    _CACHE["mva"] = out
    return out

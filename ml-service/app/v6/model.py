"""v6 physics-informed LST model (train_pune.py outputs), ported from notebook cell 1c-v6.

LST = date level + spatial anomaly
spatial anomaly = (T_phys - date mean of T_phys) + monotone-constrained XGBoost residual
T_phys = T_a + (1-EF) Rn* / (4 eps sigma T_a^3 + rho c_p / r_a)
"""
import glob
import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.v6 import paths
from app.v6.paths import r as _r

logger = logging.getLogger(__name__)

PHYS_FEATS = ["t_phys_anom", "phys_ef", "phys_ra", "rn_star"]
DERIVED = {"doy_sin", "doy_cos", "season_code", "absorbed_sw"} | set(PHYS_FEATS)
SEB_INPUTS = ["era5_t2m", "emissivity", "albedo", "era5_ssrd_wm2", "era5_strd_wm2", "wc_tree", "wc_grass", "wc_water",
              "canyon_hw", "frontal_area_index", "wind_speed"]
SEASONS = ["Winter", "Pre-Monsoon", "Monsoon", "Post-Monsoon"]
CLEAN = {"min_valid_frac": 0.90, "mad_k": 6.0, "albedo": (0.02, 0.50), "emissivity": (0.90, 1.0), "min_scene_share": 0.40}
PHYSICS_PSEUDO_FEATURE = "physics_baseline (T_phys anomaly)"

_MODEL: Optional[Dict[str, Any]] = None
_LOCK = threading.Lock()


def available() -> bool:
    md = paths.model_dir()
    return bool(md and os.path.exists(os.path.join(md, "model_main_q50.json")) and paths.dataset_path())


def load_model(with_folds: bool = True) -> Dict[str, Any]:
    """Boosters (q50/q10/q90 + CV fold models), physics coefficients and date centres, calibration, features, CV metrics."""
    global _MODEL
    with _LOCK:
        if _MODEL is not None:
            return _MODEL
        import xgboost as xgb
        mdir = paths.model_dir()
        if not mdir:
            raise FileNotFoundError("v6 model not found: physics_baseline.json / features.json / model_main_q50.json")
        t0 = time.perf_counter()
        with open(os.path.join(mdir, "features.json"), encoding="utf-8") as f:
            fj = json.load(f)
        with open(os.path.join(mdir, "physics_baseline.json"), encoding="utf-8") as f:
            pb = json.load(f)
        nthread = int(os.getenv("V6_NTHREAD", "0")) or os.cpu_count() or 4
        boosters = {}
        for key in ("model_main_q50", "model_main_q10", "model_main_q90"):
            p = os.path.join(mdir, f"{key}.json")
            if os.path.exists(p):
                b = xgb.Booster(model_file=p)
                b.set_param({"nthread": nthread})
                boosters[key] = b
        if "model_main_q50" not in boosters:
            raise FileNotFoundError(f"model_main_q50.json not found in {mdir}")
        folds = {}
        if with_folds:
            for fpath in sorted(glob.glob(os.path.join(mdir, "fold_models", "main_fold*.json"))):
                k = int(re.search(r"main_fold(\d+)", os.path.basename(fpath)).group(1))
                b = xgb.Booster(model_file=fpath)
                b.set_param({"nthread": nthread})
                folds[k] = b
        cal = paths.table("calibration.json") or {}
        cvm = paths.table("cv_metrics.csv")
        _MODEL = {
            "dir": mdir, "feats": list(fj["spatial_model"]), "groups": fj.get("groups", {}),
            "monotone": fj.get("monotone", {}), "reference_lcz": fj.get("reference_lcz"),
            "holdout_year": fj.get("holdout_year", 2025), "block_m": fj.get("block_m", 2000),
            "coef": [float(c) for c in pb["coef"]],
            "coef_names": pb.get("names", ["e_tree", "e_grass", "e_water", "a_ra", "b_morph"]),
            "centers": {str(k): float(v) for k, v in pb.get("date_centres_t_phys", {}).items()},
            "sigma": float(pb.get("sigma", 5.670374e-8)), "rho_cp": float(pb.get("rho_cp", 1200.0)),
            "min_wind": float(pb.get("min_wind", 0.5)), "boosters": boosters, "folds": folds,
            "conf_c": float(cal.get("conformal_factor", 1.0)), "sigma_date": float(cal.get("sigma_date_level_C", np.nan)),
            "cv_metrics": cvm, "xgb": xgb, "xgb_version": getattr(xgb, "__version__", "?"),
            "load_seconds": round(time.perf_counter() - t0, 1),
        }
        logger.info(f"[v6 model] loaded {len(_MODEL['feats'])} features, boosters {list(boosters)}, "
                    f"folds {sorted(folds)} in {_MODEL['load_seconds']}s")
        return _MODEL


def matrix(m: Dict[str, Any], X: pd.DataFrame) -> np.ndarray:
    return np.column_stack([X[f].to_numpy(np.float32) if f in X else np.full(len(X), np.nan, np.float32)
                            for f in m["feats"]])


def booster_predict(m: Dict[str, Any], booster, X: pd.DataFrame, A: Optional[np.ndarray] = None) -> np.ndarray:
    A = matrix(m, X) if A is None else A
    try:
        return np.asarray(booster.inplace_predict(A))
    except Exception:
        return booster.predict(m["xgb"].DMatrix(A, feature_names=m["feats"]))


def needed_columns(m: Dict[str, Any], have: set) -> List[str]:
    meta = ["cell_id", "scene_id", "year", "season", "region_id", "lat", "lon", "x", "y", "LST", "usable", "is_water",
            "valid_frac", "lcz", "population"]
    want = meta + [f for f in m["feats"] if f not in DERIVED] + SEB_INPUTS
    return [c for c in dict.fromkeys(want) if c in have]


def clean_rows(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """The training cleaning rules (train_pune.clean), each one logged."""
    log, n0 = [], len(df)

    def apply(keep, rule):
        nonlocal df
        keep = np.asarray(keep, bool)
        log.append({"rule": rule, "rows_removed": int((~keep).sum())})
        df = df.loc[keep].reset_index(drop=True)

    c = CLEAN
    apply(~df.duplicated(["cell_id", "scene_id"]).to_numpy(), "duplicate (cell, date)")
    if "usable" in df:
        apply(df["usable"].fillna(False).astype(bool), "dataset QA not usable")
    if "is_water" in df:
        apply(~df["is_water"].fillna(False).astype(bool), "water cell")
    apply(df["LST"].notna() & df["albedo"].notna(), "LST or albedo missing")
    if "valid_frac" in df:
        apply(df["valid_frac"] >= c["min_valid_frac"], f"valid_frac < {c['min_valid_frac']}")
    ok = np.ones(len(df), bool)
    for col in ["era5_t2m", "era5_ssrd_wm2", "era5_strd_wm2", "wind_speed", "emissivity", "wc_tree", "wc_grass", "wc_water"]:
        if col in df:
            ok &= df[col].notna().to_numpy()
    apply(ok, "energy-balance input missing")
    apply(df["emissivity"].between(*c["emissivity"]) & (df["wind_speed"] >= 0), "emissivity out of range / negative wind")
    apply(df["albedo"].between(*c["albedo"]), "albedo out of range")
    med = df.groupby("scene_id")["LST"].transform("median")
    mad = (df["LST"] - med).abs().groupby(df["scene_id"]).transform("median") * 1.4826
    apply(((df["LST"] - med).abs() <= c["mad_k"] * mad.clip(lower=0.5)).to_numpy(),
          f"LST > {c['mad_k']:g} robust SD from date median")
    n_by = df.groupby("scene_id")["cell_id"].transform("size")
    share = n_by / max(int(n_by.max()) if len(n_by) else 1, 1)
    apply((share >= c["min_scene_share"]).to_numpy(), f"date with < {c['min_scene_share']:.0%} of land cells left")
    log.append({"rule": "kept", "rows_removed": -int(len(df)), "of": int(n0)})
    return df, log


def seb(m: Dict[str, Any], X: pd.DataFrame, green_irrigated=None):
    """Fitted surface energy balance -> (T_s degC, EF, r_a, Rn*). `green_irrigated` = green-roof share evaporating like canopy."""
    e_tree, e_grass, e_water, a, b = m["coef"]
    g = lambda c: X[c].to_numpy(float)
    ta = g("era5_t2m") + 273.15
    eps = np.clip(g("emissivity"), 0.85, 1.0)
    rn = (1 - g("albedo")) * g("era5_ssrd_wm2") + eps * g("era5_strd_wm2") - eps * m["sigma"] * ta ** 4
    green = 0.0 if green_irrigated is None else green_irrigated
    ef = np.clip(e_tree * g("wc_tree") + e_grass * (g("wc_grass") - green) + e_tree * green + e_water * g("wc_water"), 0, 1)
    morph = np.nan_to_num((g("canyon_hw") if "canyon_hw" in X else 0) +
                          (g("frontal_area_index") if "frontal_area_index" in X else 0))
    ra = a * (1 + b * morph) / np.maximum(g("wind_speed"), m["min_wind"])
    ts = ta + (1 - ef) * rn / (4 * eps * m["sigma"] * ta ** 3 + m["rho_cp"] / ra)
    return ts - 273.15, ef, ra, rn


def prepare(m: Dict[str, Any], X: pd.DataFrame) -> pd.DataFrame:
    """Derived features exactly as in training: day-of-year terms, season code, absorbed shortwave, physics terms."""
    X["scene_id"] = X["scene_id"].astype(str)
    doy = pd.to_datetime(X["scene_id"]).dt.dayofyear.to_numpy()
    X["doy_sin"] = np.sin(2 * np.pi * doy / 365.25).astype("float32")
    X["doy_cos"] = np.cos(2 * np.pi * doy / 365.25).astype("float32")
    X["season_code"] = X["season"].astype(str).map({s: i for i, s in enumerate(SEASONS)}).fillna(-1).astype("int8")
    X["absorbed_sw"] = ((1 - X["albedo"]) * X["era5_ssrd_wm2"]).astype("float32")
    ts, ef, ra, rn = seb(m, X)
    sid = X["scene_id"].to_numpy()
    ctr = pd.Series(sid).map(m["centers"]).to_numpy(float)
    unseen = np.isnan(ctr)
    if unseen.any():
        ctr = np.where(unseen, pd.Series(ts).groupby(sid).transform("mean").to_numpy(), ctr)
    X["t_phys"], X["t_phys_anom"] = ts.astype("float32"), (ts - ctr).astype("float32")
    X["phys_ef"], X["phys_ra"], X["rn_star"] = ef.astype("float32"), ra.astype("float32"), rn.astype("float32")
    return X


def predict_anomaly(m: Dict[str, Any], X: pd.DataFrame):
    """(lo80, q50, hi80) within-date anomaly; the q10/q90 band is scaled by the conformal factor."""
    A = matrix(m, X)
    base = X["t_phys_anom"].to_numpy(float)
    q50 = base + booster_predict(m, m["boosters"]["model_main_q50"], X, A)
    if "model_main_q10" not in m["boosters"] or "model_main_q90" not in m["boosters"]:
        return q50, q50, q50
    r10 = base + booster_predict(m, m["boosters"]["model_main_q10"], X, A)
    r90 = base + booster_predict(m, m["boosters"]["model_main_q90"], X, A)
    lo = np.maximum(q50 - np.minimum(r10, r90), 0)
    hi = np.maximum(np.maximum(r10, r90) - q50, 0)
    return q50 - m["conf_c"] * lo, q50, q50 + m["conf_c"] * hi


def model_evaluation(m: Dict[str, Any]) -> Dict[str, Any]:
    """Out-of-sample skill and the ablation (physics only vs v5-style vs constrained vs main) from cv_metrics.csv."""
    cvm = m.get("cv_metrics")
    if cvm is None or cvm.empty:
        return {"available": False}
    rows = []
    for rec in cvm.to_dict("records"):
        rows.append({"set": rec.get("set"), "model": rec.get("model"), "n": paths.py(rec.get("n")),
                     "MAE": _r(rec.get("mae")), "RMSE": _r(rec.get("rmse")), "bias": _r(rec.get("bias")),
                     "R2": _r(rec.get("r2")), "RMSE_spatial": _r(rec.get("rmse_spatial")),
                     "R2_spatial": _r(rec.get("r2_spatial"))})
    main = cvm[cvm["model"].astype(str).str.contains("main", case=False)]
    pick = lambda s: main[main["set"] == s].mean(numeric_only=True)
    t, sp = pick("temporal"), pick("spatial")
    headline = {"source": "cv_metrics.csv (main model, out-of-sample)"}
    if len(main[main["set"] == "temporal"]):
        headline.update({"MAE": _r(t.get("mae")), "RMSE": _r(t.get("rmse")), "R2": _r(t.get("r2")), "bias": _r(t.get("bias")),
                         "test": f"{m['holdout_year']} hold-out dates, absolute LST with the date-level model"})
    if len(main[main["set"] == "spatial"]):
        headline.update({"spatial_R2": _r(sp.get("r2_spatial")), "spatial_RMSE": _r(sp.get("rmse_spatial")),
                         "spatial_test": "2 km blocks held out (GroupKFold), within-date pattern"})
    return {"available": True, "headline": headline, "ablation": rows}

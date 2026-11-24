"""Live cooling simulator (notebook section 1f / scenario_pune.py engine).

1. edit each selected cell's land cover / roofs / pavements / morphology (land-cover fractions keep their sum),
2. update the surface indices that follow land cover (NDVI, MNDWI ...) from scenario_config.json index relations,
3. re-compute the energy balance with the edited albedo / evaporation, and the residual XGBoost with the edited inputs,
4. dLST = edited - baseline prediction on every date of the season (main model; 80 % range from the CV fold models),
5. flag cells pushed outside the training range (extrapolation).
"""
import logging
import threading
import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.v6 import model as v6m
from app.v6 import paths
from app.v6.paths import r as _r

logger = logging.getLogger(__name__)

SIM_SEASON = "Pre-Monsoon"
SIM_MIN_YEAR = 2023            # recent dates = the city as it is now
CELL_AREA = 100.0 * 100.0
WC = ["wc_tree", "wc_shrub", "wc_grass", "wc_crop", "wc_built", "wc_bare", "wc_snow", "wc_water", "wc_wetland",
      "wc_mangrove", "wc_moss"]
OPEN = ["wc_bare", "wc_grass", "wc_crop", "wc_shrub"]
INDEX_TARGETS = ["NDVI", "MNDWI", "emissivity", "s2_veg_frac", "s2_ndvi_dry"]
INDEX_DRIVERS = ["wc_tree", "wc_grass", "wc_crop", "wc_shrub", "wc_bare", "wc_water"]
PHYSICS_ONLY = ["albedo", "emissivity"]
BENEFIT_THRESHOLD_C = 0.5

DEFAULTS = {
    "street_trees": {"max_canopy_add": 0.15, "plantable_use": 0.5},
    "cool_roofs": {"roof_suitable": 0.7, "albedo_cool": 0.60},
    "green_roofs": {"roof_suitable": 0.25, "albedo_veg": 0.20},
    "parks": {"min_open": 0.6, "max_bldg": 0.05, "convert": 0.8, "tree_share": 0.6},
    "water_restore": {"max_dist_water_m": 300, "min_open": 0.4, "elev_pct": 30, "add": 0.3, "max_water": 0.45},
    "cool_pavements": {"road_suitable": 0.5, "albedo_pave": 0.35},
    "ventilation": {"morph_reduce": 0.3},
}
COSTS = {"street_trees": 1500, "cool_roofs": 400, "green_roofs": 3500, "parks": 2500, "water_restore": 3000,
         "cool_pavements": 900}
LABELS = {"street_trees": "Street trees", "cool_roofs": "Cool roofs", "green_roofs": "Green roofs", "parks": "Parks",
          "water_restore": "Water / wetland restoration", "cool_pavements": "Cool pavements",
          "ventilation": "Ventilation corridors (experimental)"}
PARAM_HELP = {
    "max_canopy_add": "max tree-cover share added per cell (0-1)",
    "plantable_use": "share of plantable area actually planted (0-1)",
    "roof_suitable": "share of roof area suitable (0-1)",
    "albedo_cool": "albedo of a cool roof",
    "albedo_veg": "albedo of a green roof",
    "min_open": "min open-land share for eligibility",
    "max_bldg": "max building share for eligibility",
    "convert": "share of open land converted",
    "tree_share": "tree share of the new park (rest is grass)",
    "max_dist_water_m": "max distance to existing water (m)",
    "elev_pct": "only cells below this elevation percentile",
    "add": "water share added per cell",
    "max_water": "max total water share",
    "road_suitable": "share of road area treated",
    "albedo_pave": "albedo of a cool pavement",
    "morph_reduce": "relative cut in canyon H/W and frontal area",
}

COOLING_IDEAS = [
    {"idea": "Street trees / tree belts", "option": "street_trees", "status": "simulated",
     "model_inputs": "tree cover, NDVI, Sentinel-2 greenness, emissivity, 300/600 m tree share, evaporative fraction",
     "note": "needs plantable land (pavement edges, open plots) in the cell"},
    {"idea": "Parks / urban forest on open land", "option": "parks", "status": "simulated",
     "model_inputs": "tree + grass cover, distance to park, neighbourhood tree share",
     "note": "only open cells with almost no buildings"},
    {"idea": "Cool (reflective) roofs", "option": "cool_roofs", "status": "simulated",
     "model_inputs": "albedo in the energy balance",
     "note": "residual keeps measured albedo, so the estimate is conservative"},
    {"idea": "Green roofs (irrigated)", "option": "green_roofs", "status": "simulated",
     "model_inputs": "grass cover evaporating like canopy, albedo, NDVI",
     "note": "upper estimate: assumes irrigation and maintenance"},
    {"idea": "Cool pavements", "option": "cool_pavements", "status": "simulated",
     "model_inputs": "albedo of road area", "note": "small cell-level effect: roads are a small share of a 100 m cell"},
    {"idea": "Lake / wetland / nala restoration", "option": "water_restore", "status": "simulated",
     "model_inputs": "water cover, MNDWI, distance to water",
     "note": "often outside the training range (extrapolation) - check the flag"},
    {"idea": "Ventilation corridors (lower, more open building form)", "option": "ventilation",
     "status": "simulated (experimental)",
     "model_inputs": "canyon height/width and frontal area index (r_a in the energy balance + residual)",
     "note": "a redevelopment idea; the model has learned morphology only from today's city"},
    {"idea": "Combinations (trees + cool roofs, ...)", "option": "combo", "status": "simulated",
     "model_inputs": "all of the above at once", "note": "pick several options; their effects are not simply additive"},
    {"idea": "Shade sails / pergolas over streets", "option": None, "status": "not simulated",
     "model_inputs": "none (no shade-structure input)", "note": "would need a shade / sky-view-factor layer"},
    {"idea": "Misting, fountains, water sprays", "option": None, "status": "not simulated", "model_inputs": "none",
     "note": "affect air temperature / humidity at street level, not 100 m surface temperature"},
    {"idea": "Permeable / water-retaining pavements", "option": None, "status": "not simulated",
     "model_inputs": "only partly (albedo)", "note": "needs a soil-moisture input; approximate with cool pavements"},
    {"idea": "Green walls / reflective facades", "option": None, "status": "not simulated", "model_inputs": "none",
     "note": "Landsat sees roofs and ground, not walls"},
]

_STATE: Dict[str, Any] = {}
_LOCK = threading.Lock()


def sim_params() -> Dict[str, Dict[str, float]]:
    cfg = paths.table("scenario_config.json") or {}
    p = {k: dict(v) for k, v in DEFAULTS.items()}
    for k, v in (cfg.get("parameters") or {}).items():
        p.setdefault(k, {}).update(v)
    return p


def sim_costs() -> Dict[str, float]:
    cfg = paths.table("scenario_config.json") or {}
    return {**COSTS, **(cfg.get("costs_per_m2_inr") or {})}


def options_catalogue() -> Dict[str, Any]:
    params = sim_params()
    costs = sim_costs()
    cfg = paths.table("scenario_config.json") or {}
    return {
        "season": SIM_SEASON, "min_year": SIM_MIN_YEAR,
        "options": [{"key": k, "label": LABELS[k], "parameters": params.get(k, {}), "cost_inr_per_m2": costs.get(k)}
                    for k in LABELS],
        "parameter_help": PARAM_HELP,
        "ideas": COOLING_IDEAS,
        "costs_are_placeholders": bool(cfg.get("costs_are_placeholders", True)),
        "priorities": {"people": "residents x heat (default)", "hottest": "highest predicted anomaly", "all": "no ranking"},
        "ready": bool(_STATE),
    }


def _fit_index_relations(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
    rng = np.random.default_rng(0)
    s = df.iloc[rng.choice(len(df), min(len(df), 300_000), replace=False)]
    out = {}
    for t in INDEX_TARGETS:
        if t not in s:
            continue
        y, X = s[t].to_numpy(float), s[INDEX_DRIVERS].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(X).all(1)
        g = s["scene_id"].to_numpy()[ok]
        yc = y[ok] - pd.Series(y[ok]).groupby(g).transform("mean").to_numpy()
        Xc = X[ok] - pd.DataFrame(X[ok]).groupby(g).transform("mean").to_numpy()
        out[t] = dict(zip(INDEX_DRIVERS, map(float, np.linalg.lstsq(Xc, yc, rcond=None)[0])))
    return out


def setup() -> Dict[str, Any]:
    """Load the season's rows once: cells, baseline predictions (main + fold models), index relations, training ranges."""
    with _LOCK:
        if _STATE:
            return _STATE
        t0 = time.perf_counter()
        m = v6m.load_model()
        path = paths.dataset_path()
        have = set(pq.ParquetFile(path).schema.names)
        extra = WC + INDEX_TARGETS + ["row", "col", "x", "y", "roof_area_m2", "plantable_area_m2", "road_area_m2",
                                      "bldg_frac", "impervious_frac", "dist_park_m", "dist_water_m", "elevation",
                                      "canyon_hw", "frontal_area_index"]
        cols = [c for c in dict.fromkeys(v6m.needed_columns(m, have) + extra) if c in have]
        try:
            df = pd.read_parquet(path, columns=cols, filters=[("season", "==", SIM_SEASON)])
        except Exception:
            df = pd.read_parquet(path, columns=cols)
        df = df[df["season"].astype(str) == SIM_SEASON].reset_index(drop=True)
        for c in df.columns:
            if df[c].dtype == "float64":
                df[c] = df[c].astype("float32")
        df, _ = v6m.clean_rows(df)
        for c in WC:
            if c not in df:
                df[c] = 0.0
        cfg = paths.table("scenario_config.json") or {}
        rel = cfg.get("index_relations") or _fit_index_relations(df)
        rng_cols = WC + [t for t in INDEX_TARGETS if t not in PHYSICS_ONLY] + \
            ["impervious_frac", "wc_tree_300m", "wc_tree_600m", "wc_water_300m", "wc_water_600m", "canyon_hw",
             "frontal_area_index"]
        ranges = {c: tuple(np.nanpercentile(df[c].to_numpy(float), (0.5, 99.5))) for c in rng_cols if c in df}
        X = df[df["year"] >= SIM_MIN_YEAR].reset_index(drop=True)
        if X.empty:
            X = df[df["year"] == df["year"].max()].reset_index(drop=True)
        del df
        X = v6m.prepare(m, X)
        first = X.groupby("cell_id").first()
        ccols = [c for c in WC + ["row", "col", "region_id", "population", "roof_area_m2", "plantable_area_m2",
                                  "road_area_m2", "bldg_frac", "impervious_frac", "dist_park_m", "dist_water_m",
                                  "elevation", "lcz", "canyon_hw", "frontal_area_index", "lat", "lon"] if c in first]
        cells = first[ccols].copy()
        for c in ("roof_area_m2", "plantable_area_m2", "road_area_m2", "impervious_frac", "dist_park_m", "dist_water_m",
                  "elevation"):
            if c not in cells:
                cells[c] = 0.0 if c.endswith("m2") or c == "impervious_frac" else np.inf
        cells = cells.fillna({"roof_area_m2": 0, "plantable_area_m2": 0, "road_area_m2": 0, "impervious_frac": 0})
        cells["LST_observed"] = X.groupby("cell_id")["LST"].mean().reindex(cells.index)
        S = {"m": m, "X": X, "cells": cells, "rel": rel, "ranges": ranges, "params": sim_params(),
             "costs": sim_costs(), "dates": sorted(X["scene_id"].unique())}
        S["base"] = predict(S, X)
        base_cell = pd.Series(S["base"]["main"]).groupby(X["cell_id"].to_numpy()).mean().reindex(cells.index)
        cells["base_anomaly"] = base_cell
        cells["hottest20pct"] = base_cell >= base_cell.quantile(0.8)
        S["seconds_setup"] = round(time.perf_counter() - t0, 1)
        _STATE.update(S)
        logger.info(f"[simulator] {len(cells):,} cells x {len(S['dates'])} {SIM_SEASON} dates, "
                    f"folds {sorted(m['folds'])}, {S['seconds_setup']}s")
        return _STATE


def predict(S: Dict[str, Any], Xe: pd.DataFrame, measured: Optional[Dict[str, np.ndarray]] = None) -> Dict[str, np.ndarray]:
    """Within-date anomaly from the main model and every fold model. Edited albedo / emissivity reach the energy balance
    only; the residual sees the measured values (as in scenario_pune.py)."""
    m = S["m"]
    X = Xe.copy()
    X["absorbed_sw"] = ((1 - X["albedo"]) * X["era5_ssrd_wm2"]).astype("float32")
    green = X["_green_irrigated"].to_numpy(float) if "_green_irrigated" in X else None
    ts, ef, ra, rn = v6m.seb(m, X, green)
    ctr = X["scene_id"].astype(str).map(m["centers"]).to_numpy(float)
    ctr = np.where(np.isnan(ctr), pd.Series(ts).groupby(X["scene_id"].to_numpy()).transform("mean").to_numpy(), ctr)
    X["t_phys_anom"], X["phys_ef"], X["phys_ra"], X["rn_star"] = ts - ctr, ef, ra, rn
    for c, v in (measured or {}).items():
        X[c] = v
    A = v6m.matrix(m, X)
    base = X["t_phys_anom"].to_numpy(float)
    out = {"main": base + v6m.booster_predict(m, m["boosters"]["model_main_q50"], X, A)}
    for k, bst in m["folds"].items():
        out[f"fold{k}"] = base + v6m.booster_predict(m, bst, X, A)
    return out


def _take_from(c: pd.DataFrame, donors: List[str], need: np.ndarray):
    taken, takes = np.zeros(len(c)), {}
    for dname in donors:
        t = np.minimum(np.clip(c[dname].to_numpy(), 0, None), need - taken)
        c[dname] = c[dname].to_numpy() - t
        takes[dname] = t
        taken += t
    return taken, takes


def eligible(S: Dict[str, Any], opt: str, P: Dict[str, Dict[str, float]]) -> np.ndarray:
    c = S["cells"]
    if opt == "street_trees":
        return (c["plantable_area_m2"].to_numpy() > 0) & (c["wc_tree"].to_numpy() < 0.95)
    if opt in ("cool_roofs", "green_roofs"):
        return c["roof_area_m2"].to_numpy() > 0
    if opt == "cool_pavements":
        return c["road_area_m2"].to_numpy() > 0
    if opt == "parks":
        p = P["parks"]
        return (c[OPEN].sum(axis=1).to_numpy() >= p["min_open"]) & (c["bldg_frac"].fillna(0).to_numpy() <= p["max_bldg"])
    if opt == "water_restore":
        p = P["water_restore"]
        low = c["elevation"].to_numpy() <= np.nanpercentile(c["elevation"], p["elev_pct"])
        return low & (c[OPEN].sum(axis=1).to_numpy() >= p["min_open"]) & \
            (c["dist_water_m"].to_numpy() <= p["max_dist_water_m"])
    if opt == "ventilation":
        fai = c["frontal_area_index"] if "frontal_area_index" in c else pd.Series(0, index=c.index)
        return fai.fillna(0).to_numpy() > 0.05
    return np.zeros(len(c), bool)


def apply_edits(S, plan, P):
    """Cell-level edits. Returns edited cells, albedo mixes, park / water sources, treated area, morphology factor."""
    cells = S["cells"]
    c = cells.copy()
    mixes, area = [], pd.Series(0.0, index=c.index)
    park_src, water_src = np.zeros(len(c), bool), np.zeros(len(c), bool)
    morph = np.ones(len(c))
    for opt, mask in plan:
        mk = np.asarray(mask, bool)
        if not mk.any():
            continue
        p = P[opt]
        if opt == "street_trees":
            want = np.minimum(p["max_canopy_add"], p["plantable_use"] * c["plantable_area_m2"].to_numpy() / CELL_AREA)
            want = np.where(mk, np.clip(want, 0, 1 - c["wc_tree"].to_numpy()), 0)
            got, takes = _take_from(c, OPEN + ["wc_built"], want)
            c["wc_tree"] += got
            c["impervious_frac"] = np.clip(c["impervious_frac"] - takes["wc_built"], 0, 1)
            area += got * CELL_AREA
        elif opt == "cool_roofs":
            share = np.where(mk, p["roof_suitable"] * c["roof_area_m2"].to_numpy() / CELL_AREA, 0)
            mixes.append((np.clip(share, 0, 1), p["albedo_cool"]))
            area += share * CELL_AREA
        elif opt == "green_roofs":
            share = np.where(mk, p["roof_suitable"] * c["roof_area_m2"].to_numpy() / CELL_AREA, 0)
            got, _ = _take_from(c, ["wc_built"], share)
            c["wc_grass"] += got
            c["_green_roof"] = (c["_green_roof"] if "_green_roof" in c else 0.0) + got
            c["impervious_frac"] = np.clip(c["impervious_frac"] - got, 0, 1)
            mixes.append((got, p["albedo_veg"]))
            area += got * CELL_AREA
        elif opt == "parks":
            open_ = c[OPEN].sum(axis=1).to_numpy()
            ok = mk & (open_ >= p["min_open"]) & (c["bldg_frac"].fillna(0).to_numpy() <= p["max_bldg"])
            got, _ = _take_from(c, OPEN, np.where(ok, p["convert"] * open_, 0))
            c["wc_tree"] += got * p["tree_share"]
            c["wc_grass"] += got * (1 - p["tree_share"])
            park_src |= ok & (got > 0)
            area += got * CELL_AREA
        elif opt == "water_restore":
            open_ = c[OPEN].sum(axis=1).to_numpy()
            low = c["elevation"].to_numpy() <= np.nanpercentile(cells["elevation"], p["elev_pct"])
            ok = mk & low & (open_ >= p["min_open"]) & (c["dist_water_m"].to_numpy() <= p["max_dist_water_m"])
            add = np.where(ok, np.minimum(p["add"], p["max_water"] - c["wc_water"].to_numpy()).clip(0), 0)
            got, _ = _take_from(c, OPEN, add)
            c["wc_water"] += got
            water_src |= ok & (got > 0)
            area += got * CELL_AREA
        elif opt == "cool_pavements":
            share = np.where(mk, p["road_suitable"] * c["road_area_m2"].to_numpy() / CELL_AREA, 0)
            mixes.append((np.clip(share, 0, 1), p["albedo_pave"]))
            area += share * CELL_AREA
        elif opt == "ventilation":
            morph = np.where(mk, morph * (1 - p["morph_reduce"]), morph)
    return c, mixes, park_src, water_src, area, morph


def build_rows(S, X, edited, mixes, park_src, water_src, morph, mode="joint"):
    """Broadcast the cell edits to cell x date rows (incl. 300 / 600 m neighbourhood spill-over)."""
    from scipy.ndimage import distance_transform_edt, uniform_filter
    cells, rel = S["cells"], S["rel"]
    Xe = X.copy()
    pos = cells.index.get_indexer(Xe["cell_id"])
    dfrac = {k: (edited[k].to_numpy() - cells[k].to_numpy()) for k in WC}
    for k in WC:
        if k in Xe:
            Xe[k] = np.clip(X[k].to_numpy() + dfrac[k][pos], 0, 1)
    if "impervious_frac" in Xe:
        Xe["impervious_frac"] = np.clip(X["impervious_frac"].to_numpy()
                                        + (edited["impervious_frac"] - cells["impervious_frac"]).to_numpy()[pos], 0, 1)
    green = edited["_green_roof"].to_numpy() if "_green_roof" in edited else np.zeros(len(cells))
    for t, beta in rel.items():
        if t in Xe:
            dlt = sum(beta.get(k, 0.0) * dfrac[k] for k in INDEX_DRIVERS)
            if t in ("NDVI", "s2_veg_frac", "s2_ndvi_dry"):
                dlt = dlt + (beta.get("wc_tree", 0) - beta.get("wc_grass", 0)) * green
            lo, hi = (0.9, 0.995) if t == "emissivity" else ((0, 1) if t == "s2_veg_frac" else (-1, 1))
            Xe[t] = np.clip(X[t].to_numpy() + dlt[pos], lo, hi)
    Xe["_green_irrigated"] = green[pos]
    alb = X["albedo"].to_numpy(float).copy()
    for share, target in mixes:
        alb = alb + share[pos] * (target - alb)
    Xe["albedo"] = alb
    for col in ("canyon_hw", "frontal_area_index"):
        if col in Xe:
            Xe[col] = X[col].to_numpy(float) * morph[pos]
    has_grid = {"row", "col"} <= set(cells.columns)
    rr = cells["row"].to_numpy(int) if has_grid else None
    cc = cells["col"].to_numpy(int) if has_grid else None

    def grid(values, fill=0.0):
        G = np.full((rr.max() + 1, cc.max() + 1), fill, float)
        G[rr, cc] = values
        return G

    for base, rad in (("wc_tree", 3), ("wc_tree", 6), ("wc_water", 3), ("wc_water", 6)):
        col = f"{base}_{rad * 100}m"
        if col not in Xe:
            continue
        if mode == "joint" and has_grid:
            dv = uniform_filter(grid(dfrac[base]), size=2 * rad + 1, mode="constant")[rr, cc]
        else:
            dv = dfrac[base] / (2 * rad + 1) ** 2
        Xe[col] = np.clip(X[col].to_numpy() + dv[pos], 0, 1)
    for col, src in (("dist_park_m", park_src), ("dist_water_m", water_src)):
        if col not in Xe or not src.any():
            continue
        if mode == "joint" and has_grid:
            dist = distance_transform_edt(grid((~src).astype(float), fill=1.0)) * 100.0
            new = np.minimum(cells[col].to_numpy(), dist[rr, cc])
        else:
            new = np.where(src, 0.0, cells[col].to_numpy())
        Xe[col] = np.minimum(X[col].to_numpy(), new[pos])
    return Xe


def _date_subset(S: Dict[str, Any], max_dates: Optional[int]):
    """Optionally run on a subset of the season's dates (evenly spaced) to keep the simulator interactive on CPU."""
    dates = S["dates"]
    if not max_dates or max_dates >= len(dates):
        return S["X"], S["base"], dates
    pick = [dates[i] for i in np.unique(np.linspace(0, len(dates) - 1, int(max_dates)).round().astype(int))]
    sel = S["X"]["scene_id"].isin(pick).to_numpy()
    X = S["X"].loc[sel].reset_index(drop=True)
    base = {k: v[sel] for k, v in S["base"].items()}
    return X, base, pick


def run(options: List[str], overrides: Optional[Dict[str, Dict[str, float]]] = None, region: str = "All",
        priority: str = "people", coverage_pct: float = 100.0, mode: str = "joint",
        max_dates: Optional[int] = None, map_points: int = 40000) -> Dict[str, Any]:
    """Simulate `options` on the `coverage_pct` % highest-priority eligible cells of `region`."""
    t0 = time.perf_counter()
    S = setup()
    P = {k: dict(v) for k, v in S["params"].items()}
    for k, v in (overrides or {}).items():
        P.setdefault(k, {}).update({kk: float(vv) for kk, vv in (v or {}).items() if vv is not None})
    options = [o for o in (options or []) if o in P and o in LABELS]
    if not options:
        raise ValueError("Pick at least one cooling option.")
    cells = S["cells"]
    if region in (None, "", "All", "all"):
        inreg = np.ones(len(cells), bool)
    else:
        inreg = cells["region_id"].to_numpy() == int(str(region).lstrip("Rr"))
    elig = {o: eligible(S, o, P) & inreg for o in options}
    anyel = np.logical_or.reduce(list(elig.values()))
    if priority == "hottest":
        score = cells["base_anomaly"].to_numpy(float)
    elif priority == "people":
        score = cells["population"].fillna(0).to_numpy(float) * np.exp(cells["base_anomaly"].fillna(0).to_numpy(float) / 2.0)
    else:
        score = np.zeros(len(cells))
    idx = np.flatnonzero(anyel)
    idx = idx[np.argsort(-score[idx], kind="stable")]
    chosen = np.zeros(len(cells), bool)
    cov = float(np.clip(coverage_pct, 0, 100))
    chosen[idx[:int(np.ceil(len(idx) * cov / 100.0))]] = True
    plan = [(o, elig[o] & chosen) for o in options]
    edited, mixes, park_src, water_src, area, morph = apply_edits(S, plan, P)
    if not np.allclose(edited[WC].sum(axis=1), cells[WC].sum(axis=1), atol=1e-6):
        raise RuntimeError("land-cover fractions must keep their sum")
    X, base, dates = _date_subset(S, max_dates)
    Xe = build_rows(S, X, edited, mixes, park_src, water_src, morph, mode)
    pred = predict(S, Xe, {c: X[c].to_numpy(float) for c in PHYSICS_ONLY if c in X})
    D = pd.DataFrame({k: pred[k] - base[k] for k in pred})
    flag = np.zeros(len(X), bool)
    for c, (lo, hi) in S["ranges"].items():
        if c in Xe:
            changed = ~np.isclose(Xe[c].to_numpy(float), X[c].to_numpy(float), equal_nan=True)
            v = Xe[c].to_numpy(float)
            flag |= changed & ((v < lo - 1e-6) | (v > hi + 1e-6))
    D["cell_id"], D["flag"] = X["cell_id"].to_numpy(), flag
    g = D.groupby("cell_id")
    models = list(pred)
    per = g[models].mean().reindex(cells.index)
    res = cells[[c for c in ["region_id", "population", "LST_observed", "base_anomaly", "hottest20pct", "lat", "lon"]
                 if c in cells]].copy()
    res["dLST"] = per["main"]
    folds = [k for k in models if k.startswith("fold")]
    if len(folds) >= 2:
        ens, sd = per[folds].mean(axis=1), per[folds].std(axis=1)
        res["dLST_lo80"], res["dLST_hi80"] = ens - 1.2816 * sd, ens + 1.2816 * sd
    else:
        res["dLST_lo80"] = res["dLST_hi80"] = res["dLST"]
    res["extrapolated"] = (g["flag"].mean() > 0).reindex(cells.index).fillna(False)
    res["treated"] = chosen & np.logical_or.reduce([e for _, e in plan])
    res["area_m2"] = area
    res["LST_after"] = res["LST_observed"] + res["dLST"]
    opt_names = np.array([""] * len(res), dtype=object)
    for o, mk in plan:
        opt_names = np.where(mk, np.where(opt_names == "", o, opt_names + "+" + o), opt_names)
    res["options"] = opt_names
    costs = S["costs"]
    cost, cost_by_option = 0.0, {}
    for o, mk in plan:
        if o in costs:
            _, _, _, _, a_o, _ = apply_edits(S, [(o, mk)], P)
            c_o = float(a_o.sum()) * costs[o]
            cost_by_option[LABELS[o]] = _r(c_o / 1e7, 2)
            cost += c_o
    pop = res["population"].fillna(0)
    t = res[res["treated"]]
    hot_thr = float(res["LST_observed"].quantile(0.8))

    # by region
    by_region = []
    for rid, gg in res.groupby("region_id"):
        tt = gg[gg["treated"]]
        pp = gg["population"].fillna(0)
        by_region.append({
            "region_id": f"R{int(rid)}", "label": paths.region_label(int(rid)), "cells_treated": int(len(tt)),
            "area_treated_ha": _r(float(gg["area_m2"].sum()) / 1e4, 1),
            "mean_dLST_treated_C": _r(float(tt["dLST"].mean())) if len(tt) else None,
            "pop_weighted_dLST_C": _r(float((gg["dLST"].fillna(0) * pp).sum() / max(pp.sum(), 1))),
            "residents_cooled_ge_0_5C": int(pp[gg["dLST"] <= -BENEFIT_THRESHOLD_C].sum()),
        })

    # histogram of dLST over affected cells
    affected = res["dLST"][res["dLST"].abs() > 0.01].dropna()
    hist = []
    if len(affected):
        edges = np.linspace(min(affected.min(), -0.01), max(affected.max(), 0.01), 21)
        cnt, ed = np.histogram(affected, bins=edges)
        hist = [{"from": _r(ed[i], 2), "to": _r(ed[i + 1], 2), "cells": int(cnt[i])} for i in range(len(cnt))]

    # map: every treated / affected cell inside the municipal area (clipped like every other map)
    from app.v6 import heatmaps
    mp = res[(res["dLST"].abs() > 0.02) | res["treated"]].dropna(subset=["lat", "lon"])
    mp = mp[heatmaps.municipal(mp.index.to_numpy())]
    if len(mp) > map_points:
        mp = mp.reindex(mp["dLST"].abs().sort_values(ascending=False).index[:map_points])
    map_cells = [{"lat": _r(rw.lat, 5), "lon": _r(rw.lon, 5), "dLST": _r(rw.dLST, 2), "treated": bool(rw.treated),
                  "options": rw.options, "extrapolated": bool(rw.extrapolated),
                  "LST_before": _r(rw.LST_observed, 1), "LST_after": _r(rw.LST_after, 1),
                  "population": int(rw.population or 0) if np.isfinite(rw.population or 0) else 0}
                 for rw in mp.itertuples()]

    summary = {
        "options": [LABELS.get(o, o) for o in options], "option_keys": options, "region": region or "All",
        "priority": priority, "coverage_pct_of_eligible": cov,
        "mode": "joint (neighbour spill-over included)" if mode == "joint" else "own cell only",
        "season": SIM_SEASON, "dates": list(dates), "dates_total": len(S["dates"]),
        "parameters": {o: P[o] for o in options},
        "eligible_cells": int(anyel.sum()),
        "cells_treated": int(len(t)), "area_treated_ha": _r(float(res["area_m2"].sum()) / 1e4, 1),
        "mean_dLST_treated_C": _r(float(t["dLST"].mean())) if len(t) else None,
        "range80_treated_C": [_r(float(t["dLST_lo80"].mean())), _r(float(t["dLST_hi80"].mean()))] if len(t) else None,
        "strongest_cooling_C": _r(float(res["dLST"].min())),
        "cells_cooled_ge_0_5C": int((res["dLST"] <= -BENEFIT_THRESHOLD_C).sum()),
        "cells_cooled_outside_treated": int(((res["dLST"] <= -0.1) & ~res["treated"]).sum()),
        "residents_in_treated_cells": int(pop[res["treated"]].sum()),
        "residents_cooled_ge_0_5C": int(pop[res["dLST"] <= -BENEFIT_THRESHOLD_C].sum()),
        "city_pop_weighted_dLST_C": _r(float((res["dLST"].fillna(0) * pop).sum() / max(pop.sum(), 1))),
        "hot_cells_before": int((res["LST_observed"] >= hot_thr).sum()),
        "hot_cells_after": int((res["LST_after"] >= hot_thr).sum()),
        "hot_cell_threshold_C": _r(hot_thr, 1),
        "extrapolated_treated_pct": _r(100 * float(t["extrapolated"].mean()), 1) if len(t) else None,
        "cells_warmed_gt_0_05C": int((res["dLST"] > 0.05).sum()),
        "cost_crore_inr_placeholder": _r(cost / 1e7, 1), "cost_by_option_crore_inr": cost_by_option,
        "status": "model estimate (ML only), placeholder costs",
        "seconds": round(time.perf_counter() - t0, 1),
    }
    return {"summary": summary, "by_region": by_region, "histogram": hist, "map_cells": map_cells}


def status() -> Dict[str, Any]:
    if not _STATE:
        return {"ready": False}
    return {"ready": True, "cells": int(len(_STATE["cells"])), "dates": _STATE["dates"],
            "rows": int(len(_STATE["X"])), "fold_models": sorted(_STATE["m"]["folds"]),
            "seconds_setup": _STATE.get("seconds_setup")}

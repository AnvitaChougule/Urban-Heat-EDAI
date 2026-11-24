"""v6 offline evidence (notebook section 1e): heat stress & exposure, driver contributions, blanket scenarios,
optimised plan with cost-vs-cooling curve, and model validation. Reads outputs of hotspots_pune.py, train_pune.py and
scenario_pune.py by file name. Every summary says where its numbers come from and what they are NOT."""
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.v6 import paths
from app.v6.paths import py as _py, r as _r, recs as _recs, region_label

HOTSPOT_SEASON = "Pre-Monsoon"
SEASONS = ["Winter", "Pre-Monsoon", "Monsoon", "Post-Monsoon"]
EXTRAPOLATION_EXCLUDE_PCT = 50.0
BENEFIT_THRESHOLD_C = 0.5
TOP_CLUSTERS = 8
LCZ_NAMES = {1: "Compact high-rise", 2: "Compact mid-rise", 3: "Compact low-rise", 4: "Open high-rise",
             5: "Open mid-rise", 6: "Open low-rise", 7: "Lightweight low-rise", 8: "Large low-rise",
             9: "Sparsely built", 10: "Heavy industry", 11: "Dense trees", 12: "Scattered trees", 13: "Bush, scrub",
             14: "Low plants", 15: "Bare rock / paved", 16: "Bare soil / sand", 17: "Water"}


def _unavailable(what: str, files: List[str]) -> Dict[str, Any]:
    return {"available": False, "error": f"{what} outputs not found ({', '.join(files[:3])} ...)",
            "note": f"No {what} evidence is available; nothing is inferred or fabricated."}


# ------------------------------------------------------------------ heat stress & exposure (plan 5, 8.4)
def heat_stress_summary(season: Optional[str] = None) -> Dict[str, Any]:
    season = season or HOTSPOT_SEASON
    urban, citywide = paths.table("hotspot_summary_urban.csv"), paths.table("hotspot_summary.csv")
    main = urban if urban is not None else citywide
    if main is None:
        return _unavailable("hotspot / exposure", ["hotspot_summary_urban.csv", "exposure_by_region_urban.csv"])
    variant = "urban (LCZ 1-8, 10)" if urban is not None else "city-wide"
    reg = paths.table("exposure_by_region_urban.csv") if urban is not None else paths.table("exposure_by_region.csv")
    lcz = paths.table("exposure_by_lcz_urban.csv")
    clus = paths.table("hotspot_clusters_urban.csv") if urban is not None else paths.table("hotspot_clusters.csv")
    by_season = [{**r} for r in _recs(main)]
    citywide_rows = _recs(citywide) if citywide is not None else []
    regions = []
    if reg is not None:
        for r in _recs(reg[reg["season"] == season]):
            regions.append({"region_id": f"R{int(r['region_id'])}", "label": region_label(int(r["region_id"])),
                            **{k: v for k, v in r.items() if k not in ("season", "region_id")}})
        regions.sort(key=lambda x: -(x.get("people_in_hotspots") or 0))
    lcz_rows = _recs(lcz[lcz["season"] == season].sort_values("people_in_hotspots", ascending=False)) if lcz is not None else []
    clusters = _recs(clus.sort_values("people", ascending=False), None, TOP_CLUSTERS) if clus is not None else []
    seasons_available = sorted(set(reg["season"])) if reg is not None else []
    return {
        "available": True, "season_focus": season, "variant": variant, "seasons_available": seasons_available,
        "method": "Getis-Ord Gi* on each date's LST anomaly (500 m), Benjamini-Hochberg FDR; a persistent hotspot is hot "
                  "on >= 75 % of that season's dates (all years). People = WorldPop residents of those 100 m cells.",
        "by_season": by_season, "citywide_including_non_urban": citywide_rows,
        "regions": regions, "lcz": lcz_rows, "clusters": clusters,
        "limits": ["Hotspots are land-surface temperature at ~10:30, which is not the air temperature people feel.",
                   "Hotspot status is relative to the city on the same date (anomaly), so a cooler year still has hotspots.",
                   "Population is a modelled WorldPop grid; exposure counts are estimates.",
                   "UTCI / heat index is not computed in this build (air-temperature downscaling needs CPCB stations).",
                   "UTCI is not computed per cell (needs CPCB stations for air-temperature downscaling); the NOAA heat "
                   "index below is city-wide, from ERA5."],
    }


_SEASON_COL = {"Pre-Monsoon": "pre_monsoon", "Monsoon": "monsoon", "Post-Monsoon": "post_monsoon", "Winter": "winter",
               "All": "all"}


def hotspot_cells(season: Optional[str] = None, max_points: int = 60000, include_cold: bool = True) -> Dict[str, Any]:
    """Cell-level hotspot classes for a map (from hotspot_cells_urban.parquet)."""
    hc = paths.table("hotspot_cells_urban.parquet")
    if hc is None:
        hc = paths.table("hotspot_cells.parquet")
    if hc is None:
        return _unavailable("hotspot cell map", ["hotspot_cells_urban.parquet"])
    season = season or HOTSPOT_SEASON
    key = _SEASON_COL.get(season, "pre_monsoon")
    ccol, scol = f"{key}_class", f"{key}_hot_share"
    if ccol not in hc:
        return {"available": False, "error": f"no class column for {season}"}
    d = hc[["cell_id", "lat", "lon", "region_id", "lcz", "population", ccol] + ([scol] if scol in hc else [])].copy()
    d = d.rename(columns={ccol: "cls", scol: "hot_share"})
    from app.v6 import heatmaps
    d = d[heatmaps.municipal(d["cell_id"].to_numpy())]          # municipal area, like every other map
    counts = {str(k): int(v) for k, v in d["cls"].value_counts().items()}
    if not include_cold:     # include_cold=False: hotspot classes only; default: every classified urban cell
        d = d[d["cls"].astype(str).str.contains("hotspot")]
    if len(d) > max_points:
        d = d.sample(max_points, random_state=0)
    pts = [{"lat": _r(r.lat, 5), "lon": _r(r.lon, 5), "cls": r.cls, "region": int(r.region_id),
            "lcz": LCZ_NAMES.get(int(r.lcz), str(r.lcz)) if pd.notna(r.lcz) else None,
            "population": int(r.population) if pd.notna(r.population) else 0,
            "hot_share": _r(getattr(r, "hot_share", np.nan), 2)} for r in d.itertuples()]
    return {"available": True, "season": season, "class_counts": counts, "points": pts,
            "classes": ["persistent hotspot", "frequent hotspot", "persistent coldspot", "frequent coldspot"]}


# ------------------------------------------------------------------ driver contributions (plan 7)
def driver_contributions() -> Dict[str, Any]:
    reg, sea = paths.table("drivers_by_region.csv"), paths.table("drivers_by_season.csv")
    rs = paths.table("drivers_by_region_season.csv")
    if reg is None and sea is None:
        return _unavailable("driver contribution", ["drivers_by_region.csv", "drivers_by_season.csv"])
    skip = {"Sum of groups", "Physics terms (as features)"}
    totals = ("Total vs reference (model)", "LST vs reference (observed)")

    def pivot(df, keys, fmt):
        out = []
        if df is None:
            return out
        for k, g in df.groupby(keys):
            rows = g[~g["group"].isin(skip)]
            groups = [{"group": r["group"], "mean_C": _py(r["mean_C"]), "lo90_C": _py(r["lo90_C"]), "hi90_C": _py(r["hi90_C"])}
                      for _, r in rows.iterrows() if r["group"] not in totals]
            groups.sort(key=lambda x: -abs(x["mean_C"] or 0))
            tot = rows[rows["group"] == totals[0]]["mean_C"]
            obs = rows[rows["group"] == totals[1]]["mean_C"]
            out.append({**fmt(k), "groups": groups,
                        "total_vs_reference_model_C": _py(tot.iloc[0]) if len(tot) else None,
                        "observed_vs_reference_C": _py(obs.iloc[0]) if len(obs) else None,
                        "largest_warming_group": next((x["group"] for x in groups if (x["mean_C"] or 0) > 0), None),
                        "largest_cooling_group": next((x["group"] for x in groups if (x["mean_C"] or 0) < 0), None)})
        return out

    by_region = pivot(reg, "region_id", lambda k: {"region_id": f"R{int(k)}", "label": region_label(int(k))})
    by_season = pivot(sea, "season", lambda k: {"season": str(k)})
    by_season.sort(key=lambda x: SEASONS.index(x["season"]) if x["season"] in SEASONS else 99)
    if rs is not None and "region_season" in rs and "region_id" not in rs:
        parts = rs["region_season"].astype(str).str.split("|", n=1, expand=True)
        rs = rs.assign(region_id=pd.to_numeric(parts[0].str.strip(), errors="coerce"), season=parts[1].str.strip())
        rs = rs.dropna(subset=["region_id"])
    by_region_season = pivot(rs, ["region_id", "season"],
                             lambda k: {"region_id": f"R{int(k[0])}", "season": str(k[1])}) if rs is not None else []
    perm = paths.table("permutation_importance.csv")
    perm_rows = []
    if perm is not None:
        perm = perm.rename(columns={perm.columns[0]: "group"})
        perm_rows = _recs(perm.sort_values("rmse_increase_C", ascending=False))
    city_rank = {}
    for rec in by_region:
        for g in rec["groups"]:
            city_rank.setdefault(g["group"], []).append(g["mean_C"] or 0)
    ranking = sorted([{"group": k, "mean_C": _r(float(np.mean(v)))} for k, v in city_rank.items()],
                     key=lambda x: -abs(x["mean_C"] or 0))
    return {
        "available": True,
        "reference": "tree-covered cells (LCZ A dense trees / LCZ B scattered trees) on the same date",
        "method": "Per cell: exact TreeSHAP of the residual model plus the energy-balance terms (each input set to the "
                  "reference cells' value), summed by driver group; mean per region / season with 90 % block-bootstrap ranges.",
        "city_ranking": ranking, "by_region": by_region, "by_season": by_season, "by_region_season": by_region_season,
        "permutation_importance_spatial_cv": perm_rows,
        "reading_guide": "+2.0 degC for 'Vegetation' means: this region is about 2 degC warmer than tree-covered cells "
                         "because it has less vegetation. Groups add up to the model's total difference from the reference.",
        "limits": ["Contributions describe the fitted model on observed data; they are associations constrained by physics, "
                   "not experimentally verified causes.",
                   "Ranges show sampling uncertainty only, not model-structure uncertainty."],
    }


# ------------------------------------------------------------------ scenarios (plan 8.1-8.2)
def scenario_results() -> Dict[str, Any]:
    b, br = paths.table("blanket_by_intervention.csv"), paths.table("blanket_by_region.csv")
    cfg = paths.table("scenario_config.json") or {}
    if b is None:
        return _unavailable("scenario", ["blanket_by_intervention.csv", "scenario_config.json"])
    rows = []
    for r in _recs(b):
        ext = r.get("extrapolated_cells_%") or 0
        r["usable_for_advice"] = bool(ext <= EXTRAPOLATION_EXCLUDE_PCT)
        if not r["usable_for_advice"]:
            r["exclusion_reason"] = (f"{ext:.0f}% of treated cells are outside the training range (extrapolation)")
        rows.append(r)
    rows.sort(key=lambda r: (not r["usable_for_advice"], r.get("dLST_treated_cells_C") or 0))
    regional = []
    if br is not None:
        for r in _recs(br):
            regional.append({**r, "region_id": f"R{int(r['region_id'])}"})
    return {
        "available": True,
        "validation_status": "model estimate (ML only) - not yet cross-checked with InVEST Urban Cooling or SOLWEIG",
        "season": cfg.get("season"), "dates": cfg.get("dates") or [],
        "parameters": cfg.get("parameters") or {}, "costs_per_m2_inr": cfg.get("costs_per_m2_inr") or {},
        "blanket_scenarios": rows, "by_region": regional,
        "index_checks": cfg.get("index_checks") or [],
        "costs_are_placeholders": bool(cfg.get("costs_are_placeholders", True)),
        "columns_explained": {
            "dLST_treated_cells_C": "mean change in land-surface temperature of the treated cells (negative = cooler)",
            "range80_treated_C": "80 % range across the 5 spatial-CV model versions",
            "city_pop_weighted_dLST_C": "average change felt by residents across the whole city",
            "people_cooled_ge_threshold": f"residents in cells cooled by at least {BENEFIT_THRESHOLD_C} degC",
            "extrapolated_cells_%": "treated cells pushed outside the training range of a feature"},
        "limits": ["Surface temperature at ~10:30, not air temperature or felt heat.",
                   "Green-roof cooling assumes irrigated, well-kept vegetation (upper estimate).",
                   "Effects are for the season's average date; extreme days may differ."],
    }


# ------------------------------------------------------------------ optimal plan (plan 8.3)
def optimal_plan() -> Dict[str, Any]:
    cv, pr = paths.table("cost_vs_cooling.csv"), paths.table("plan_by_region.csv")
    cfg = paths.table("scenario_config.json") or {}
    if cv is None and pr is None:
        return _unavailable("optimiser plan", ["cost_vs_cooling.csv", "plan_by_region.csv"])
    out = {"available": True, "objective": cfg.get("objective", "people"),
           "objective_explained": {"people": "cool where people live (population-weighted), with extra weight on the "
                                             "hottest 20 % of cells",
                                   "hot_area": "cool the largest hot area, ignoring population"}.get(cfg.get("objective", "people")),
           "budget_fraction": cfg.get("chosen_budget_fraction"), "costs_per_m2_inr": cfg.get("costs_per_m2_inr") or {},
           "costs_are_placeholders": bool(cfg.get("costs_are_placeholders", True)),
           "validation_status": "model estimate (ML only)",
           "method": "Multiple-choice knapsack: each cell gets at most one option (or a pair); greedy on benefit per "
                     "rupee, then a pass to use the leftover budget. The chosen plan is re-evaluated jointly "
                     "(neighbour spill-over); q10 (pessimistic) cooling gives the robust curve."}
    if cv is not None and len(cv):
        out["cost_curve"] = [{"budget_fraction": _py(r.budget_fraction), "budget_crore_inr": _r(r.budget_crore_inr, 1),
                              "spent_crore_inr": _r(r.spent_crore_inr, 1), "cells_treated": _py(r.cells_treated),
                              "city_dLST_C": _r(r.city_dLST_C), "city_dLST_robust_C": _r(r.city_dLST_robust_C)}
                             for r in cv.itertuples()]
        ch = cv.iloc[(cv["budget_fraction"] - (cfg.get("chosen_budget_fraction") or 0.1)).abs().argsort()[:1]].iloc[0]
        out["chosen"] = {"budget_fraction": _py(ch.budget_fraction), "budget_crore_inr": _r(ch.budget_crore_inr, 1),
                         "spent_crore_inr": _r(ch.spent_crore_inr, 1), "cells_treated": _py(ch.cells_treated),
                         "city_dLST_C": _r(ch.city_dLST_C), "city_dLST_robust_C": _r(ch.city_dLST_robust_C)}
    if pr is not None:
        regions = []
        for r in _recs(pr):
            mix = []
            for part in str(r.get("interventions (cells)") or "").split(";"):
                if ":" in part:
                    name, n = part.rsplit(":", 1)
                    try:
                        mix.append({"option": name.strip(), "cells": int(n.strip())})
                    except ValueError:
                        pass
            lo = hi = None
            rng = str(r.get("range80_C") or "")
            if " to " in rng:
                try:
                    lo, hi = [float(x) for x in rng.split(" to ")]
                except ValueError:
                    pass
            regions.append({"region_id": f"R{int(r['region_id'])}", "label": region_label(int(r["region_id"])),
                            "mix": mix, "area_treated_ha": r.get("area_treated_ha"), "cost_crore_inr": r.get("cost_crore_inr"),
                            "pop_weighted_dLST_C": r.get("region_pop_weighted_dLST_C"), "range80_C": [lo, hi],
                            "people_cooled_ge_threshold": r.get("people_cooled_ge_threshold")})
        out["by_region"] = regions
        totals: Dict[str, int] = {}
        for rg in regions:
            for x in rg["mix"]:
                totals[x["option"]] = totals.get(x["option"], 0) + x["cells"]
        out["option_totals"] = [{"option": k, "cells": v} for k, v in sorted(totals.items(), key=lambda kv: -kv[1])]
    eff = paths.table("plan_effect_on_hotspots_urban.csv")
    eff = eff if eff is not None else paths.table("plan_effect_on_hotspots.csv")
    if eff is not None:
        out["effect_on_hotspots"] = [{**r, "region_id": str(r["region_id"])} for r in _recs(eff)]
        out["effect_on_hotspots_note"] = (f"{HOTSPOT_SEASON} persistent hotspots before vs after the plan, scored against "
                                          "the same fixed thresholds (urban cells).")
    out["limits"] = ["Costs are placeholder unit costs (INR per m2); replace them with PMC schedule-of-rates before "
                     "using rupee figures.",
                     "Cooling is modelled land-surface temperature (ML only); street-level air temperature / UTCI is not validated.",
                     "Feasibility (ownership, roof strength, water for green roofs, utilities under streets) is not checked."]
    return out


# ------------------------------------------------------------------ validation (plan 6.3)
def validation() -> Dict[str, Any]:
    from app.v6 import model as v6m
    out: Dict[str, Any] = {"available": False}
    cvm = paths.table("cv_metrics.csv")
    if cvm is not None:
        fake = {"cv_metrics": cvm, "holdout_year": 2025}
        out = v6m.model_evaluation(fake)
    pb = paths.table("physics_baseline.json") or {}
    fj = paths.table("features.json") or {}
    if pb:
        out["physics"] = {"formula": (fj.get("physics") or {}).get("formula",
                                                                 "T_s = T_a + (1-EF) Rn* / (4 eps sigma T_a^3 + rho c_p / r_a)"),
                          "coefficients": {k: _r(v, 4) for k, v in (pb.get("coefficients") or {}).items()},
                          "at_bound": pb.get("at_bound", []), "fitted_on": pb.get("fitted_on"),
                          "n_rows": pb.get("n_rows")}
    if fj:
        out["monotone_constraints"] = [{"feature": k, "direction": v} for k, v in (fj.get("monotone") or {}).items()]
        out["feature_groups"] = fj.get("groups", {})
    cov = paths.table("coverage.csv")
    if cov is not None:
        out["interval_coverage"] = _recs(cov)
    cal = paths.table("calibration.json")
    if cal:
        out["calibration"] = cal
    shp = paths.table("shap_residual_global.csv")
    if shp is not None:
        shp = shp.rename(columns={shp.columns[0]: "feature"})
        out["shap_residual_global"] = _recs(shp.sort_values("mean_abs_shap", ascending=False), None, 20)
    ale = paths.table("ale.json")
    if ale:
        out["ale"] = {f: {"edges": [_r(x, 4) for x in v.get("edges", [])], "ale_C": [_r(x, 3) for x in v.get("ale_C", [])]}
                      for f, v in ale.items()}
    clog = paths.table("cleaning_log.csv")
    if clog is not None:
        out["cleaning_log"] = _recs(clog)
    out["notes"] = ["Temporal = train 2020-2024, test 2025 dates. Spatial = 2 km x 2 km blocks, 5-fold GroupKFold.",
                    "Leave-one-city-out and ECOSTRESS / CPCB checks need the other cities and ground data (not in this build).",
                    "Ablation compares physics only, v5-style free XGBoost, constrained XGBoost and baseline + constrained residual."]
    return out


# ------------------------------------------------------------------ plan placement per cell (cell_options.parquet)
_CELL_XY: Optional[pd.DataFrame] = None


def _cell_coords() -> Optional[pd.DataFrame]:
    """cell_id -> lat / lon from the static layer (or the dataset as a fallback)."""
    global _CELL_XY
    if _CELL_XY is not None:
        return _CELL_XY
    p = paths.find("pune_static.parquet")
    try:
        if p:
            xy = pd.read_parquet(p, columns=["cell_id", "lat", "lon"])
        else:
            xy = pd.read_parquet(paths.dataset_path(), columns=["cell_id", "lat", "lon"])
        _CELL_XY = xy.drop_duplicates("cell_id").set_index("cell_id")
    except Exception:
        _CELL_XY = None
    return _CELL_XY


OPTION_COLS = {"street_trees": "Street trees", "cool_roofs": "Cool roofs", "green_roofs": "Green roofs", "parks": "Parks",
               "water_restore": "Water / wetland restoration", "cool_pavements": "Cool pavements",
               "street_trees+cool_roofs": "Street trees + Cool roofs",
               "cool_roofs+cool_pavements": "Cool roofs + Cool pavements",
               "street_trees+cool_pavements": "Street trees + Cool pavements"}


def plan_placement(max_points: int = 15000, option: Optional[str] = None, region: Optional[str] = None) -> Dict[str, Any]:
    """Which intervention the optimiser places in each cell, with its estimated dLST (from scenario_pune.py)."""
    co = paths.table("cell_options.parquet")
    if co is None:
        return _unavailable("plan placement", ["cell_options.parquet"])
    pop = co["population"].fillna(0)
    treated = co[co["plan_option"] != "none"]
    summary = {
        "cells_total": int(len(co)), "cells_treated": int(len(treated)),
        "option_counts": [{"option": k, "cells": int(v)} for k, v in treated["plan_option"].value_counts().items()],
        "people_living_in_treated_cells": int(pop[treated.index].sum()),
        "people_cooled_ge_threshold": int(pop[co["plan_dLST"] <= -BENEFIT_THRESHOLD_C].sum()),
        "pop_weighted_dLST_C": _r(float((co["plan_dLST"].fillna(0) * pop).sum() / max(pop.sum(), 1))),
        "pop_weighted_range80_C": [_r(float((co["plan_dLST_lo80"].fillna(0) * pop).sum() / max(pop.sum(), 1))),
                                   _r(float((co["plan_dLST_hi80"].fillna(0) * pop).sum() / max(pop.sum(), 1)))]
        if "plan_dLST_lo80" in co else None,
        "share_of_treated_in_hottest20pct_%": _r(100 * float(treated["hottest20pct"].mean()), 1)
        if "hottest20pct" in treated and len(treated) else None,
        "cells_warmed_gt_0_05C": int((co["plan_dLST"] > 0.05).sum()),
        "mean_dLST_treated_C": _r(float(treated["plan_dLST"].mean())) if len(treated) else None,
    }
    # best single option per cell (blanket estimates) - "what would work best here"
    best = []
    for key, label in OPTION_COLS.items():
        c = f"{key}__dLST"
        if c in co:
            v = co[c]
            best.append({"option": label, "cells_with_estimate": int(v.notna().sum()),
                         "mean_dLST_C": _r(float(v.mean())), "best_dLST_C": _r(float(v.min()))})
    d = treated
    if option and option != "All":
        d = d[d["plan_option"] == option]
    if region and region not in ("All", "all"):
        d = d[d["region_id"] == int(str(region).lstrip("Rr"))]
    xy = _cell_coords()
    pts = []
    if len(d):
        from app.v6 import heatmaps
        d = d[heatmaps.municipal(d["cell_id"].to_numpy())]
    if xy is not None and len(d):
        d = d.join(xy, on="cell_id").dropna(subset=["lat", "lon"])
        if len(d) > max_points:
            d = d.sample(max_points, random_state=0)
        pts = [{"lat": _r(rw.lat, 5), "lon": _r(rw.lon, 5), "option": rw.plan_option, "dLST": _r(rw.plan_dLST, 2),
                "lo80": _r(getattr(rw, "plan_dLST_lo80", np.nan), 2), "hi80": _r(getattr(rw, "plan_dLST_hi80", np.nan), 2),
                "region": int(rw.region_id), "population": int(rw.population) if pd.notna(rw.population) else 0,
                "LST": _r(rw.LST_mean_observed, 1), "hottest20pct": bool(rw.hottest20pct)} for rw in d.itertuples()]
    return {"available": True, "summary": summary, "options": [o["option"] for o in summary["option_counts"]],
            "single_option_estimates": best, "points": pts, "points_note":
            "Treated cells only; colour = intervention placed by the optimiser at the chosen budget.",
            "coords_available": xy is not None}


# ------------------------------------------------------------------ NOAA heat index per date (heat_index_by_date.csv)
def heat_index(year: Optional[int] = None) -> Dict[str, Any]:
    hi = paths.table("heat_index_by_date.csv")
    if hi is None:
        return _unavailable("heat index", ["heat_index_by_date.csv"])
    h = hi.copy()
    h["year"] = pd.to_datetime(h["scene_id"]).dt.year
    years = sorted(int(y) for y in h["year"].unique())
    sel = h[h["year"] == int(year)] if year else h
    by_season = []
    for s, gs in sel.groupby("season"):
        k = gs["heat_index_peak_C"].idxmax()
        by_season.append({"season": s, "dates": int(len(gs)), "mean_t2m_C": _r(gs["t2m_C"].mean(), 1),
                          "max_heat_index_peak_C": _r(gs.loc[k, "heat_index_peak_C"], 1),
                          "worst_category_peak": gs.loc[k, "category_peak"], "worst_date": str(gs.loc[k, "scene_id"]),
                          "max_heat_index_overpass_C": _r(gs["heat_index_overpass_C"].max(), 1),
                          "days_danger_or_worse_peak": int(gs["category_peak"].astype(str).str.contains("Danger").sum())})
    by_season.sort(key=lambda x: SEASONS.index(x["season"]) if x["season"] in SEASONS else 99)
    return {"available": True, "year": year, "years": years, "by_season": by_season,
            "dates": _recs(sel.drop(columns=["year"]).sort_values("scene_id")),
            "categories": ["No warning", "Caution", "Extreme caution", "Danger", "Extreme danger"],
            "note": "NOAA heat index from ERA5 air temperature and humidity, at the ~10:30 overpass hour and at the "
                    "day's peak. A city-wide air-temperature comfort index (not per cell); UTCI is not computed."}

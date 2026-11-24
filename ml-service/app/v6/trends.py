"""Multi-year historical trends (Theil-Sen + year-jump flags) and seasonal hot / cold zones (notebook 1b, 1d).
Deterministic, no LLM. Built from the v6 parquet (usable land rows only)."""
import threading
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.v6 import paths
from app.v6.paths import py as _py, region_label

SEASON_ORDER = ["Pre-Monsoon", "Monsoon", "Post-Monsoon", "Winter"]
TREND_MIN_YEARS = 3
HOTSPOT_TOP_K = 2
HOTSPOT_MIN_SHARE = 0.6
YEAR_JUMP_FLAG_C = 2.0
METRIC_SOURCES = [("LST", "LST", 1), ("NDVI", "NDVI", 1), ("NDBI", "NDBI", 1), ("MNDWI", "NDWI", 1),
                  ("bldg_frac", "building_density_pct", 100), ("wc_tree", "tree_cover_pct", 100),
                  ("impervious_frac", "impervious_pct", 100), ("albedo", "albedo", 1), ("era5_t2m", "air_temp_C", 1)]

_SM: Optional[pd.DataFrame] = None
_LOCK = threading.Lock()


def _season_means() -> pd.DataFrame:
    """year x region x season means of each metric (cached)."""
    global _SM
    with _LOCK:
        if _SM is not None:
            return _SM
        path = paths.dataset_path()
        if not path:
            raise FileNotFoundError("pune_dataset.parquet not found")
        have = set(pq.ParquetFile(path).schema.names)
        cols = [c for c in ["year", "season", "region_id", "usable", "is_water"] + [s for s, _, _ in METRIC_SOURCES]
                if c in have]
        d = pd.read_parquet(path, columns=cols)
        keep = d["usable"].fillna(False).astype(bool) if "usable" in d else pd.Series(True, index=d.index)
        if "is_water" in d:
            keep &= ~d["is_water"].fillna(False).astype(bool)
        d = d.loc[keep & d["LST"].notna() & d["region_id"].between(1, 8)]
        for src, name, scale in METRIC_SOURCES:
            if src in d:
                v = d[src].astype("float32")
                if name in ("NDVI", "NDBI", "NDWI"):
                    v = v.where(v.between(-1, 1))
                d[name] = v * scale
        d["season"] = d["season"].astype(str)
        names = [n for _, n, _ in METRIC_SOURCES if n in d]
        g = d.groupby(["year", "region_id", "season"])
        sm = g[names].mean()
        sm["n_points"] = g.size()
        sm["LST_p90"] = g["LST"].quantile(0.9)
        _SM = sm.reset_index()
        _SM["year"] = _SM["year"].astype(int)
        _SM["region_id"] = _SM["region_id"].astype(int)
        return _SM


def _theil_sen(years: List[int], values: List[float]):
    pts = [(y, v) for y, v in zip(years, values) if v is not None and np.isfinite(v)]
    if len(pts) < TREND_MIN_YEARS:
        return None
    x, y = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    i, j = np.triu_indices(len(x), 1)
    dx = x[j] - x[i]
    ok = dx != 0
    return float(np.median((y[j] - y[i])[ok] / dx[ok])) if ok.any() else None


def _ols(years: List[int], values: List[float]):
    pts = [(y, v) for y, v in zip(years, values) if v is not None and np.isfinite(v)]
    if len(pts) < TREND_MIN_YEARS:
        return None
    x, y = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    return float(np.polyfit(x, y, 1)[0])


def _year_jumps(years, values, limit):
    out = []
    pts = [(int(y), float(v)) for y, v in zip(years, values) if v is not None and np.isfinite(v)]
    for (y0, v0), (y1, v1) in zip(pts, pts[1:]):
        if abs(v1 - v0) > limit:
            out.append({"from": y0, "to": y1, "change": round(v1 - v0, 2)})
    return out


def historical_trends(year: Optional[int] = None) -> Dict[str, Any]:
    sm = _season_means()
    if year:
        sm = sm[sm["year"] <= int(year)]
    if sm.empty:
        return {"available": False, "reason": "no data"}
    metrics = [n for _, n, _ in METRIC_SOURCES if n in sm]
    seasons_by_year = {int(y): sorted(set(g["season"])) for y, g in sm.groupby("year")}
    common = sorted(set.intersection(*[set(v) for v in seasons_by_year.values()])) if seasons_by_year else []
    basis = common if common else sorted(set(sm["season"]))
    dd = sm[sm["season"].isin(basis)]
    ann = dd.groupby(["year", "region_id"])[metrics].mean().reset_index()      # equal weight per season
    cnt = dd.groupby(["year", "region_id"])["n_points"].sum().rename("n_points").reset_index()
    ann = ann.merge(cnt, on=["year", "region_id"], how="left")
    years = sorted(int(y) for y in ann["year"].unique())
    ann["rank_hot"] = ann.groupby("year")["LST"].rank(ascending=False, method="min")
    ann["rank_cool"] = ann.groupby("year")["LST"].rank(ascending=True, method="min")
    regions = []
    for rid, g in ann.groupby("region_id"):
        g = g.sort_values("year")
        ys = [int(v) for v in g["year"]]
        rec: Dict[str, Any] = {"region_id": f"R{int(rid)}", "label": region_label(int(rid)), "years": ys}
        for m in metrics:
            vals = list(g[m].astype(float))
            rec[f"{m}_by_year"] = {str(y): _py(v) for y, v in zip(ys, vals)}
            s = _theil_sen(ys, vals)
            rec[f"{m}_slope_per_year"] = _py(round(s, 4)) if s is not None else None
        o = _ols(ys, list(g["LST"].astype(float)))
        rec["LST_linear_slope_per_year"] = _py(round(o, 4)) if o is not None else None
        n_years = len(ys)
        hot_years = [int(y) for y, rk in zip(g["year"], g["rank_hot"]) if rk <= HOTSPOT_TOP_K]
        cool_years = [int(y) for y, rk in zip(g["year"], g["rank_cool"]) if rk <= HOTSPOT_TOP_K]
        rec.update({
            "years_in_top_hot": hot_years, "years_in_top_cool": cool_years,
            "persistent_hotspot": n_years >= TREND_MIN_YEARS and len(hot_years) / n_years >= HOTSPOT_MIN_SHARE,
            "persistent_cool_zone": n_years >= TREND_MIN_YEARS and len(cool_years) / n_years >= HOTSPOT_MIN_SHARE,
            "points_by_year": {str(int(y)): int(n) for y, n in zip(g["year"], g["n_points"])},
            "LST_year_jumps": _year_jumps(ys, list(g["LST"].astype(float)), YEAR_JUMP_FLAG_C),
        })
        s = rec.get("LST_slope_per_year")
        rec["lst_trend_direction"] = ("insufficient years" if s is None else "warming" if s > 0.05 else
                                      "cooling" if s < -0.05 else "stable")
        regions.append(rec)
    city_ann = ann.groupby("year")[metrics].mean()
    yrs = list(city_ann.index.astype(int))
    city = {"years": yrs, "by_year": [{"year": int(y), **{m: _py(city_ann.loc[y, m]) for m in metrics}} for y in city_ann.index]}
    for m in ("LST", "NDVI", "tree_cover_pct", "impervious_pct", "air_temp_C"):
        if m in city_ann:
            city[f"{m}_slope_per_year"] = _py(_theil_sen(yrs, list(city_ann[m])))
    city["LST_linear_slope_per_year"] = _py(_ols(yrs, list(city_ann["LST"])))
    city["LST_year_jumps"] = _year_jumps(yrs, list(city_ann["LST"]), YEAR_JUMP_FLAG_C)
    notes = [f"Trend basis: seasons present in every year ({', '.join(basis)})." if common else
             "No season is present in every year; trends use all seasons and may be biased by changing season mix.",
             "Slopes are Theil-Sen (median of pairwise slopes), robust to one unusual year; the least-squares slope is "
             "shown next to it.",
             f"Year-to-year jumps larger than {YEAR_JUMP_FLAG_C} degC are flagged for checking (cloud cover, dates, "
             "season mix) rather than read as real change.",
             f"Persistent = in the top {HOTSPOT_TOP_K} hottest / coolest regions in at least "
             f"{int(HOTSPOT_MIN_SHARE * 100)}% of years. Trends are measured associations, not causes."]
    missing = {str(y): sorted(set(basis) - set(s)) for y, s in seasons_by_year.items() if set(basis) - set(s)}
    if missing:
        notes.append(f"Seasons missing by year: {missing}.")
    return {"available": True, "years": years, "season_basis": basis, "metrics": metrics,
            "seasons_by_year": {str(k): v for k, v in seasons_by_year.items()},
            "city": city, "regions": regions,
            "persistent_hotspots": [r["region_id"] for r in regions if r["persistent_hotspot"]],
            "persistent_cool_zones": [r["region_id"] for r in regions if r["persistent_cool_zone"]],
            "notes": notes}


def seasonal_zones(year: int) -> Dict[str, Any]:
    """Which region is hottest / coldest in each season of `year` vs the previous year, and is it persistent?"""
    sm = _season_means()
    year = int(year)
    cur, prev = sm[sm["year"] == year], sm[sm["year"] == year - 1]
    if cur.empty:
        return {"available": False, "reason": f"no data for {year}", "years": sorted(sm["year"].unique().tolist())}
    present = set(cur["season"])
    seasons = [s for s in SEASON_ORDER if s in present] + sorted(present - set(SEASON_ORDER))
    by_season = []
    for s in seasons:
        g = cur[cur["season"] == s].set_index("region_id")
        p = prev[prev["season"] == s].set_index("region_id")
        rows = []
        for rid, rw in g.iterrows():
            lp = p["LST"].get(rid) if len(p) else None
            rows.append({"region_id": f"R{int(rid)}", "label": region_label(int(rid)), "LST_curr": _py(rw["LST"]),
                         "LST_prev": _py(lp), "LST_change": _py(rw["LST"] - lp) if lp is not None and pd.notna(lp) else None,
                         "LST_p90": _py(rw.get("LST_p90")), "n_points": int(rw["n_points"]),
                         "NDVI": _py(rw.get("NDVI")), "NDBI": _py(rw.get("NDBI")), "NDWI": _py(rw.get("NDWI")),
                         "tree_cover_pct": _py(rw.get("tree_cover_pct")), "impervious_pct": _py(rw.get("impervious_pct"))})
        rows.sort(key=lambda x: -(x["LST_curr"] or -1e9))
        rec: Dict[str, Any] = {"season": s, "ranking_hot_to_cold": rows}
        if len(rows) >= 2:
            hot, cold = rows[0], rows[-1]
            mean = lambda k: _py(np.nanmean([x[k] for x in rows if x[k] is not None])) if any(x[k] is not None for x in rows) else None
            rec.update({"hottest": hot, "coldest": cold, "hot_cold_spread": _py(hot["LST_curr"] - cold["LST_curr"]),
                        "city_mean_LST_curr": mean("LST_curr"), "city_mean_LST_prev": mean("LST_prev"),
                        "city_mean_LST_change": mean("LST_change")})
            sig = {}
            for k in ("NDVI", "NDBI", "NDWI", "tree_cover_pct", "impervious_pct"):
                mk = mean(k)
                sig[k] = {"hottest_vs_city": _py(hot[k] - mk) if hot[k] is not None and mk is not None else None,
                          "coldest_vs_city": _py(cold[k] - mk) if cold[k] is not None and mk is not None else None}
            rec["signature_vs_city_mean"] = sig
            hist = sm[sm["season"] == s]
            hy, cy = {}, {}
            for yr, gg in hist.groupby("year"):
                if gg["region_id"].nunique() >= 2:
                    hy[str(int(yr))] = f"R{int(gg.loc[gg['LST'].idxmax(), 'region_id'])}"
                    cy[str(int(yr))] = f"R{int(gg.loc[gg['LST'].idxmin(), 'region_id'])}"
            if hy:
                top_h = max(set(hy.values()), key=list(hy.values()).count)
                top_c = max(set(cy.values()), key=list(cy.values()).count)
                rec["history"] = {"hottest_region_by_year": hy, "coldest_region_by_year": cy,
                                  "most_frequent_hottest": top_h,
                                  "hottest_consistency_pct": round(100 * list(hy.values()).count(top_h) / len(hy)),
                                  "most_frequent_coldest": top_c,
                                  "coldest_consistency_pct": round(100 * list(cy.values()).count(top_c) / len(cy))}
        else:
            rec["note"] = "Fewer than two regions have valid LST; ranking is not meaningful."
        by_season.append(rec)
    ok = [r for r in by_season if "hottest" in r]
    city = {}
    if ok:
        hs = max(ok, key=lambda r: r["city_mean_LST_curr"] or -1e9)
        cs = min(ok, key=lambda r: r["city_mean_LST_curr"] or 1e9)
        city = {"hottest_season": hs["season"], "hottest_season_mean_LST": hs["city_mean_LST_curr"],
                "coldest_season": cs["season"], "coldest_season_mean_LST": cs["city_mean_LST_curr"],
                "season_with_largest_spread": max(ok, key=lambda r: r["hot_cold_spread"] or 0)["season"]}
    return {"available": True, "year": year, "previous_year": year - 1, "seasons": seasons,
            "years_available": sorted(int(y) for y in sm["year"].unique()), "city": city, "by_season": by_season,
            "note": "Region means of usable land rows; LST is ~10:30 land-surface temperature."}

"""Pune heat report from the v6 results, plus data exports.

The report is built once as a list of blocks (heading / text / bullets / table / image / note) and rendered to
Markdown and to a self-contained HTML page (inline CSS, embedded heatmaps, print-ready for PDF), so every format
shows the same content. Exports: a ZIP of all tables as CSV (incl. cell-level 2025 values).
"""
import base64
import csv
import datetime as dt
import html
import io
import logging
import zipfile
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.v6 import evidence, holdout, paths, trends
from app.v6.paths import r as _r

logger = logging.getLogger(__name__)

SEASONS = ["Pre-Monsoon", "Post-Monsoon", "Winter"]


def _f(v, d=1, sign=False, unit=""):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    s = f"{x:+,.{d}f}" if sign else f"{x:,.{d}f}"
    return s + unit


def _i(v):
    try:
        return f"{int(round(float(v))):,}"
    except (TypeError, ValueError):
        return "—"


def _safe(fn, *a, **k):
    try:
        out = fn(*a, **k)
        return out if isinstance(out, dict) and out.get("available", True) else None
    except Exception as exc:  # pragma: no cover - a missing section must not break the report
        logger.warning(f"[report] {getattr(fn, '__name__', fn)}: {exc}")
        return None


# ------------------------------------------------------------------ content
def build(llm: Optional[Dict[str, Any]] = None, news: Optional[List[Dict[str, Any]]] = None,
          news_status: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    h = _safe(holdout.summary_2025)
    hs = _safe(evidence.heat_stress_summary, "Pre-Monsoon")
    dr = _safe(evidence.driver_contributions)
    tr = _safe(trends.historical_trends)
    sc = _safe(evidence.scenario_results)
    pl = _safe(evidence.optimal_plan)
    hi = _safe(evidence.heat_index, 2025)
    pp = _safe(evidence.plan_placement, 100)
    val = _safe(evidence.validation)
    today = dt.date.today().isoformat()
    B: List[Dict[str, Any]] = []
    add = lambda kind, **kw: B.append({"kind": kind, **kw})

    # --- headline numbers (also returned as cards for the page)
    cards = []
    if h:
        m = h["metrics"]
        cards += [{"label": "2025 city mean LST", "value": _f(h["predicted"]["mean"], 1, unit=" °C"),
                   "sub": f"measured {_f(h['measured']['mean'], 1, unit=' °C')}"},
                  {"label": "Hottest 10 % (P90)", "value": _f(h["predicted"]["P90"], 1, unit=" °C"),
                   "sub": f"measured {_f(h['measured']['P90'], 1, unit=' °C')}"},
                  {"label": "Model accuracy", "value": f"R² {_f(m['R2'], 3)}", "sub": f"MAE {_f(m['MAE'], 2, unit=' °C')}, never saw 2025"}]
    pm = next((r for r in (hs or {}).get("by_season", []) if r.get("season") == "Pre-Monsoon"), None)
    if pm:
        cards.append({"label": "People in hotspots", "value": _i(pm.get("people")),
                      "sub": f"{_f(pm.get('share_of_city_people_%'), 1)} % of residents, Pre-Monsoon"})
    if pl and pl.get("chosen"):
        c = pl["chosen"]
        cards.append({"label": "Optimised plan", "value": _f(c["city_dLST_C"], 2, True, " °C"),
                      "sub": f"per resident, ₹{_i(c['budget_crore_inr'])} crore (placeholder costs)"})

    add("title", text="Pune Urban Heat Assessment 2025",
        sub=f"Land-surface temperature, hotspots, drivers and cooling options · EDAI v6 · generated {today}")
    add("cards", items=cards)

    # --- 1. summary
    add("h2", text="Summary")
    bl = []
    if h:
        bl.append(f"Across the {h['n_dates']} clear Landsat dates of 2025, Pune's mean land-surface temperature at the "
                  f"~10:30 overpass was **{_f(h['measured']['mean'], 1)} °C** and the hottest 10 % of the city exceeded "
                  f"**{_f(h['measured']['P90'], 1)} °C**. The v6 model, trained on 2020–2024 only, predicted "
                  f"{_f(h['predicted']['mean'], 1)} °C and {_f(h['predicted']['P90'], 1)} °C (MAE {_f(h['metrics']['MAE'], 2)} °C).")
    if tr and tr.get("city"):
        c = tr["city"]
        bl.append(f"From {tr['years'][0]} to {tr['years'][-1]} the city LST trend is **{_f(c.get('LST_slope_per_year'), 2, True)} °C per year** "
                  f"(Theil–Sen, seasons present every year); persistent hotspot regions: "
                  f"**{', '.join(tr['persistent_hotspots']) or 'none'}**, persistent cool regions: {', '.join(tr['persistent_cool_zones']) or 'none'}.")
    if pm:
        bl.append(f"In the Pre-Monsoon season **{_i(pm.get('persistent_hotspot_ha'))} ha** of urban land are persistent hotspots, "
                  f"home to **{_i(pm.get('people'))} people** ({_f(pm.get('share_of_city_people_%'), 1)} % of residents).")
    if dr and dr.get("city_ranking"):
        top = [g for g in dr["city_ranking"] if (g["mean_C"] or 0) > 0][:2]
        cool = [g for g in dr["city_ranking"] if (g["mean_C"] or 0) < 0][:1]
        if top:
            bl.append("Compared with tree-covered areas, the city is warmer mainly because of "
                      + " and ".join(f"**{g['group'].lower()}** ({_f(g['mean_C'], 1, True)} °C)" for g in top)
                      + (f"; {cool[0]['group'].lower()} offsets {_f(cool[0]['mean_C'], 1, True)} °C." if cool else "."))
    if pl and pl.get("chosen"):
        c = pl["chosen"]
        eff = next((r for r in pl.get("effect_on_hotspots") or [] if r.get("region_id") == "City"), None)
        bl.append(f"An optimised plan of **{_i(c['cells_treated'])} cells** (budget ₹{_i(c['budget_crore_inr'])} crore, placeholder unit costs) "
                  f"lowers the surface temperature where people live by **{_f(abs(c['city_dLST_C'] or 0), 2)} °C** on average (pessimistic {_f(abs(c['city_dLST_robust_C'] or 0), 2)} °C)"
                  + (f" and takes **{_i(eff.get('people_removed_from_hotspots'))} people** out of persistent hotspots." if eff else "."))
    add("bullets", items=bl or ["Results unavailable — check that the data files are present (scripts/fetch_data.py --check)."])

    # --- 2. method
    add("h2", text="Data and model")
    add("text", text="Landsat 8/9 land-surface temperature on a 100 m grid (one row per cell and clear date, 2020–2025), with "
                     "ERA5-Land weather at the overpass hour, Sentinel-2 indices, ESA WorldCover land cover, building morphology and "
                     "WorldPop population. The **v6 model** combines a fitted surface energy balance with an XGBoost residual whose "
                     "monotone constraints keep physics directions (more trees, water or wind never predicts warmer). The 2025 results "
                     "are out-of-sample: the model never saw 2025; each date's city level comes from its weather.")

    # --- 3. maps
    add("h2", text="Heat maps (2025)")
    add("image", src=("Pre-Monsoon", "comparison"), caption="Pre-Monsoon 2025: v6 predicted, Landsat measured and prediction error per 100 m cell (2017 PMC wards).")
    add("image", src=("All", "predicted"), caption="All 2025 dates: v6 predicted land-surface temperature.")

    # --- 4. by region
    if h:
        add("h2", text="Temperature by region")
        rows = [[r["label"], _f(r.get("measured_2024_C"), 1), _f(r["measured_2025_C"], 1), _f(r["predicted_2025_C"], 1),
                 f"{_f(r.get('predicted_lo80_C'), 1)}–{_f(r.get('predicted_hi80_C'), 1)}", _f(r["measured_p90_C"], 1), _f(r["MAE"], 2)]
                for r in h["by_region"]]
        add("table", head=["Region", "2024 measured", "2025 measured", "2025 v6", "80 % range", "2025 P90 measured", "MAE"],
            rows=rows, note="°C, mean over all clear Landsat dates. Regions R1–R8: 4 latitude bands × west / east.")
        rows = [[s["season"], s["dates"], _f(s["measured"]["mean"], 1), _f(s["predicted"]["mean"], 1), _f(s["measured"]["P90"], 1),
                 _f(s["predicted"]["P90"], 1), _f(s["metrics"]["MAE"], 2)] for s in h["by_season"]]
        add("table", head=["Season", "Dates", "Measured mean", "v6 mean", "Measured P90", "v6 P90", "MAE"], rows=rows)

    # --- 5. hotspots
    if hs:
        add("h2", text="Hotspots and exposure")
        rows = [[r["season"], _i(r.get("persistent_hotspot_ha")), _i(r.get("people")), _f(r.get("share_of_city_people_%"), 1),
                 _i(r.get("persistent_coldspot_ha"))] for r in hs["by_season"] if r.get("classified_cells")]
        add("table", head=["Season", "Persistent hotspot (ha)", "People in hotspots", "% of residents", "Persistent coldspot (ha)"], rows=rows,
            note=hs["method"])
        rows = [[r["label"], _i(r.get("persistent_hotspot_ha")), _f(r.get("hotspot_share_of_area_%"), 1), _i(r.get("people_in_hotspots")),
                 _f(r.get("share_of_region_people_%"), 1)] for r in hs["regions"]]
        add("table", head=["Region (Pre-Monsoon)", "Hotspot (ha)", "% of area", "People", "% of residents"], rows=rows)
        if hs.get("clusters"):
            rows = [[c["cluster"], c.get("regions"), _i(c.get("area_ha")), _i(c.get("people")), _f(c.get("LST_above_city_mean_C"), 1, True)]
                    for c in hs["clusters"][:6]]
            add("table", head=["Cluster", "Regions", "Area (ha)", "People", "°C above city"], rows=rows)
    if hi and hi.get("by_season"):
        rows = [[s["season"], s["dates"], _f(s["mean_t2m_C"], 1), _f(s["max_heat_index_peak_C"], 1), s["worst_category_peak"], s["worst_date"]]
                for s in hi["by_season"]]
        add("table", head=["Season 2025", "Dates", "Air temp (°C)", "Max heat index (°C)", "NOAA category", "Worst date"], rows=rows,
            note="City-wide NOAA heat index from ERA5 air temperature and humidity at the day's peak.")

    # --- 6. drivers
    if dr:
        add("h2", text="What drives the heat")
        add("text", text=dr["reading_guide"])
        add("table", head=["Driver group", "City mean (°C vs tree cover)"], rows=[[g["group"], _f(g["mean_C"], 2, True)] for g in dr["city_ranking"]])
        rows = []
        for r in dr["by_region"]:
            g = {x["group"]: x for x in r["groups"]}
            rows.append([r["label"], r.get("largest_warming_group") or "—",
                         _f((g.get(r.get("largest_warming_group")) or {}).get("mean_C"), 2, True),
                         r.get("largest_cooling_group") or "—", _f(r.get("total_vs_reference_model_C"), 2, True)])
        add("table", head=["Region", "Largest warming driver", "°C", "Largest cooling driver", "Total vs reference"], rows=rows)

    # --- 7. trends
    if tr:
        add("h2", text="Trends 2020–2025")
        yrs = tr["years"]
        rows = [[r["label"]] + [_f(r["LST_by_year"].get(str(y)), 1) for y in yrs] +
                [_f(r.get("LST_slope_per_year"), 2, True), r["lst_trend_direction"]] for r in tr["regions"]]
        add("table", head=["Region"] + [str(y) for y in yrs] + ["°C / yr", "Direction"], rows=rows, note=" ".join(tr["notes"][:3]))

    # --- 8. cooling options
    if sc:
        add("h2", text="Cooling options (each applied to every suitable cell)")
        rows = [[r["scenario"], _i(r.get("area_treated_ha")), _f(r.get("dLST_treated_cells_C"), 2, True), r.get("range80_treated_C"),
                 _f(r.get("city_pop_weighted_dLST_C"), 2, True), _i(r.get("people_cooled_ge_threshold")), "yes" if r["usable_for_advice"] else "excluded"]
                for r in sc["blanket_scenarios"]]
        add("table", head=["Option", "Area (ha)", "ΔLST treated (°C)", "80 % range", "Per resident (°C)", "People cooled ≥ 0.5 °C", "Usable"], rows=rows,
            note=f"{sc['validation_status']}. Season: {sc.get('season')}.")

    # --- 9. plan
    if pl:
        add("h2", text="Optimised cooling plan")
        obj = (pl.get("objective_explained") or "").strip()
        add("text", text=f"Objective: {obj[:1].upper() + obj[1:]}. {pl.get('method', '')}" if obj else pl.get("method", ""))
        if pp and pp.get("summary"):
            s = pp["summary"]
            add("bullets", items=[f"Cells treated: **{_i(s['cells_treated'])}** of {_i(s['cells_total'])}; residents living in them: {_i(s['people_living_in_treated_cells'])}.",
                                  f"Average change per resident: **{_f(s['pop_weighted_dLST_C'], 2, True)} °C** (80 %: {_f((s.get('pop_weighted_range80_C') or [None])[0], 2)} to {_f((s.get('pop_weighted_range80_C') or [None, None])[1], 2)} °C).",
                                  "Interventions placed: " + "; ".join(f"{o['option']} {_i(o['cells'])}" for o in s["option_counts"]) + "."])
        if pl.get("by_region"):
            rows = [[r["label"], "; ".join(f"{m['option']} {_i(m['cells'])}" for m in r["mix"][:3]), _f(r.get("area_treated_ha"), 0),
                     _f(r.get("cost_crore_inr"), 0), _f(r.get("pop_weighted_dLST_C"), 2, True), _i(r.get("people_cooled_ge_threshold"))]
                    for r in pl["by_region"]]
            add("table", head=["Region", "Main interventions (cells)", "Area (ha)", "₹ crore", "ΔLST / resident", "People cooled ≥ 0.5 °C"], rows=rows)
        if pl.get("cost_curve"):
            rows = [[_i(c["budget_crore_inr"]), _i(c["cells_treated"]), _f(c["city_dLST_C"], 3, True), _f(c["city_dLST_robust_C"], 3, True)]
                    for c in pl["cost_curve"]]
            add("table", head=["Budget (₹ crore)", "Cells", "City ΔLST (°C)", "Pessimistic (°C)"], rows=rows)
        add("note", text=" ".join(pl.get("limits", [])))

    # --- 10. AI analysis (only if already computed)
    lst = (llm or {}).get("recommendation_list") or []
    ai = [r for r in lst if r.get("llm_diagnosis") or r.get("llm_recommendations")]
    if ai:
        add("h2", text="AI analysis")
        add("note", text=f"Generated by {ai[0].get('llm_model') or 'an LLM'} from the regional LST and SHAP summary. Check it against the model "
                         "evidence above; °C reductions quoted by the LLM are not model results.")
        for r in ai:
            items = [r.get("llm_diagnosis") or ""] + [f"→ {x}" for x in (r.get("llm_recommendations") or [])[:4]]
            add("h3", text=f"{r['region_id']} — {r.get('severity_level', '')}" + (f" · priority {r['llm_priority']}" if r.get("llm_priority") else ""))
            add("bullets", items=[x for x in items if x])

    # --- 11. news
    if news:
        add("h2", text="Related news")
        live = bool((news_status or {}).get("used_live_events"))
        rows = [[(e.get("title") or "")[:110], e.get("category") or "—", e.get("publication_date") or e.get("event_date") or "—",
                 ", ".join(f"R{x}" for x in (e.get("analysis_region_ids") or [])) or "—", e.get("source_url") or e.get("source") or "—"]
                for e in news[:15]]
        add("table", head=["Event", "Category", "Date", "Regions", "Source"], rows=rows,
            note="Live search results extracted by the LLM." if live else "Curated reference events (live news search not run or unavailable).")

    # --- 12. validation & limits
    add("h2", text="Validation and limits")
    vb = []
    if val and val.get("headline"):
        hd = val["headline"]
        vb.append(f"2025 hold-out (unseen year): RMSE {_f(hd.get('RMSE'), 2)} °C, R² {_f(hd.get('R2'), 3)}; unseen 2 km blocks: within-city pattern R² {_f(hd.get('spatial_R2'), 3)}.")
    if h and h.get("strict_spatio_temporal"):
        vb.append(f"Strictest test (unseen year and unseen block): R² {_f(h['strict_spatio_temporal']['metrics']['R2'], 3)}, MAE {_f(h['strict_spatio_temporal']['metrics']['MAE'], 2)} °C.")
    vb += ["Temperatures are land-surface temperature at the ~10:30 Landsat overpass, not air temperature or felt heat (UTCI is not modelled).",
           "Cooling effects are model estimates (ML only), not yet cross-checked with InVEST Urban Cooling or SOLWEIG; unit costs are placeholders.",
           "Feasibility (land ownership, roof strength, irrigation water, utilities) is not assessed.",
           "The ventilation-corridor scenario currently predicts slight warming and is not used for advice."]
    add("bullets", items=vb)
    n = 0
    for b in B:                      # number sections in order (optional ones may be absent)
        if b["kind"] == "h2":
            n += 1
            b["text"] = f"{n}. {b['text']}"
    return {"generated": today, "cards": cards, "blocks": B,
            "sections": [b["text"] for b in B if b["kind"] == "h2"], "has_ai": bool(ai), "has_news": bool(news)}


# ------------------------------------------------------------------ renderers
def _md_inline(s: str) -> str:
    return str(s)


def to_markdown(rep: Dict[str, Any]) -> str:
    out = []
    for b in rep["blocks"]:
        k = b["kind"]
        if k == "title":
            out += [f"# {b['text']}", "", f"_{b['sub']}_", ""]
        elif k == "cards":
            out += ["| " + " | ".join(c["label"] for c in b["items"]) + " |", "|" + "---|" * len(b["items"]),
                    "| " + " | ".join(f"**{c['value']}**<br>{c['sub']}" for c in b["items"]) + " |", ""]
        elif k == "h2":
            out += [f"## {b['text']}", ""]
        elif k == "h3":
            out += [f"### {b['text']}", ""]
        elif k == "text":
            out += [b["text"], ""]
        elif k == "note":
            out += [f"> {b['text']}", ""]
        elif k == "bullets":
            out += [f"- {x}" for x in b["items"]] + [""]
        elif k == "table":
            out += ["| " + " | ".join(b["head"]) + " |", "|" + "---|" * len(b["head"])]
            out += ["| " + " | ".join(str(c).replace("|", "/") for c in row) + " |" for row in b["rows"]]
            out += [""] + ([f"_{b['note']}_", ""] if b.get("note") else [])
        elif k == "image":
            season, kind = b["src"]
            out += [f"![{b['caption']}](pune_2025_{season.replace('-', '').lower()}_{kind}.png)", "", f"_{b['caption']}_", ""]
    return "\n".join(out)


def _bold(s: str) -> str:
    s = html.escape(str(s))
    parts = s.split("**")
    return "".join(f"<strong>{p}</strong>" if i % 2 else p for i, p in enumerate(parts))


CSS = """
:root{--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--accent:#ea580c;--soft:#fff7ed}
*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:var(--ink);font:14px/1.55 'Segoe UI',system-ui,-apple-system,sans-serif}
.page{max-width:1040px;margin:24px auto;background:#fff;padding:44px 52px;border-radius:14px;box-shadow:0 10px 30px rgba(15,23,42,.08)}
h1{font-size:28px;margin:0 0 4px;letter-spacing:-.01em}.sub{color:var(--muted);margin:0 0 22px}
h2{font-size:19px;margin:34px 0 10px;padding-bottom:6px;border-bottom:2px solid var(--line);color:var(--ink)}
h3{font-size:15px;margin:18px 0 6px;color:#334155}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:8px 0 6px}
.card{background:var(--soft);border:1px solid #fed7aa;border-radius:12px;padding:12px 14px}
.card .l{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#9a3412;font-weight:600}
.card .v{font-size:22px;font-weight:700;margin:2px 0}.card .s{font-size:12px;color:var(--muted)}
table{width:100%;border-collapse:collapse;margin:8px 0 4px;font-size:12.5px}
th{background:#f8fafc;text-align:left;font-weight:600;color:#334155;border-bottom:2px solid var(--line);padding:7px 8px}
td{border-bottom:1px solid var(--line);padding:6px 8px;vertical-align:top}tr:nth-child(even) td{background:#fcfcfd}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tnote{font-size:11.5px;color:var(--muted);margin:2px 0 12px}
.note{background:#f8fafc;border-left:3px solid #94a3b8;padding:8px 12px;color:#475569;font-size:12.5px;margin:10px 0}
ul{padding-left:20px;margin:6px 0 10px}li{margin:4px 0}
figure{margin:12px 0}figure img{width:100%;border:1px solid var(--line);border-radius:8px}
figcaption{font-size:12px;color:var(--muted);margin-top:4px}
a{color:#0369a1;word-break:break-all}.foot{margin-top:30px;color:var(--muted);font-size:11.5px;border-top:1px solid var(--line);padding-top:10px}
@media print{body{background:#fff}.page{box-shadow:none;margin:0;max-width:none;padding:0 6mm}h2{break-after:avoid}table,figure{break-inside:avoid}
@page{size:A4;margin:14mm}}
"""


def _is_num(s) -> bool:
    t = str(s).replace(",", "").replace("+", "").replace("−", "-").replace("–", "").replace(" °C", "").strip()
    try:
        float(t.split(" ")[0])
        return True
    except ValueError:
        return False


def to_html(rep: Dict[str, Any], images: Optional[Dict[tuple, bytes]] = None) -> str:
    o = []
    for b in rep["blocks"]:
        k = b["kind"]
        if k == "title":
            o.append(f"<h1>{html.escape(b['text'])}</h1><p class='sub'>{html.escape(b['sub'])}</p>")
        elif k == "cards":
            o.append("<div class='cards'>" + "".join(
                f"<div class='card'><div class='l'>{html.escape(c['label'])}</div><div class='v'>{html.escape(c['value'])}</div>"
                f"<div class='s'>{html.escape(c['sub'])}</div></div>" for c in b["items"]) + "</div>")
        elif k == "h2":
            o.append(f"<h2>{html.escape(b['text'])}</h2>")
        elif k == "h3":
            o.append(f"<h3>{html.escape(b['text'])}</h3>")
        elif k == "text":
            o.append(f"<p>{_bold(b['text'])}</p>")
        elif k == "note":
            o.append(f"<div class='note'>{_bold(b['text'])}</div>")
        elif k == "bullets":
            o.append("<ul>" + "".join(f"<li>{_bold(x)}</li>" for x in b["items"]) + "</ul>")
        elif k == "table":
            numcol = [all(_is_num(r[j]) or str(r[j]) == "—" for r in b["rows"]) for j in range(len(b["head"]))] if b["rows"] else []
            head = "".join(f"<th class='{'n' if (numcol and numcol[j] and j) else ''}'>{html.escape(str(x))}</th>" for j, x in enumerate(b["head"]))
            rows = []
            for r in b["rows"]:
                cells = []
                for j, c in enumerate(r):
                    s = str(c)
                    inner = f"<a href='{html.escape(s)}'>{html.escape(s[:60])}…</a>" if s.startswith("http") else html.escape(s)
                    cells.append(f"<td class='{'n' if (numcol and numcol[j] and j) else ''}'>{inner}</td>")
                rows.append("<tr>" + "".join(cells) + "</tr>")
            o.append(f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>")
            if b.get("note"):
                o.append(f"<div class='tnote'>{html.escape(b['note'])}</div>")
        elif k == "image":
            data = (images or {}).get(tuple(b["src"]))
            if data:
                o.append(f"<figure><img src='data:image/png;base64,{base64.b64encode(data).decode()}' alt='{html.escape(b['caption'])}'>"
                         f"<figcaption>{html.escape(b['caption'])}</figcaption></figure>")
    o.append(f"<div class='foot'>EDAI v6 · Pune Urban Heat platform · generated {rep['generated']} · land-surface temperature from Landsat 8/9; "
             "model estimates, not air temperature.</div>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Pune Urban Heat Assessment 2025</title><style>{CSS}</style></head><body><div class='page'>{''.join(o)}</div></body></html>")


def images_for(rep: Dict[str, Any]) -> Dict[tuple, bytes]:
    from app.v6 import heatmaps
    out = {}
    for b in rep["blocks"]:
        if b["kind"] == "image":
            try:
                out[tuple(b["src"])] = heatmaps.render(*b["src"])
            except Exception as exc:  # pragma: no cover
                logger.warning(f"[report] image {b['src']}: {exc}")
    return out


# ------------------------------------------------------------------ data export
def _df_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def tables_zip() -> bytes:
    """All report tables as CSV (+ cell-level 2025 values) in one ZIP."""
    files: Dict[str, bytes] = {}
    h = _safe(holdout.summary_2025)
    if h:
        files["regions_2025.csv"] = _df_csv(pd.DataFrame(h["by_region"]))
        files["seasons_2025.csv"] = _df_csv(pd.json_normalize(h["by_season"]))
        files["dates_2025.csv"] = _df_csv(pd.DataFrame(h["by_date"]))
    d = holdout._abs_frame("temporal") if holdout.available() else None
    if d is not None:
        from app.v6 import heatmaps
        g = d.groupby(["cell_id", "season"]).agg(region_id=("region_id", "first"), v6_predicted_C=("pred", "mean"),
                                                   measured_C=("LST", "mean"), dates=("LST", "size")).reset_index()
        g["error_C"] = g["v6_predicted_C"] - g["measured_C"]
        g = g[heatmaps.municipal(g["cell_id"].to_numpy())]
        xy = evidence._cell_coords()
        if xy is not None:
            g = g.join(xy, on="cell_id")
        files["cells_2025_by_season.csv"] = _df_csv(g.round(4))
    hs = _safe(evidence.heat_stress_summary, "Pre-Monsoon")
    if hs:
        files["hotspots_by_season.csv"] = _df_csv(pd.DataFrame(hs["by_season"]))
        files["hotspots_by_region_premonsoon.csv"] = _df_csv(pd.DataFrame(hs["regions"]))
        files["hotspot_clusters.csv"] = _df_csv(pd.DataFrame(hs["clusters"]))
        files["exposure_by_lcz_premonsoon.csv"] = _df_csv(pd.DataFrame(hs["lcz"]))
    dr = _safe(evidence.driver_contributions)
    if dr:
        rows = [{"region_id": r["region_id"], **g} for r in dr["by_region"] for g in r["groups"]]
        files["drivers_by_region.csv"] = _df_csv(pd.DataFrame(rows))
        rows = [{"season": r["season"], **g} for r in dr["by_season"] for g in r["groups"]]
        files["drivers_by_season.csv"] = _df_csv(pd.DataFrame(rows))
    tr = _safe(trends.historical_trends)
    if tr:
        rows = [{"region_id": r["region_id"], "year": int(y), **{m: r.get(f"{m}_by_year", {}).get(y) for m in tr["metrics"]}}
                for r in tr["regions"] for y in r["LST_by_year"]]
        files["trends_by_region_year.csv"] = _df_csv(pd.DataFrame(rows))
        files["trend_slopes_by_region.csv"] = _df_csv(pd.DataFrame([{k: v for k, v in r.items() if not isinstance(v, (dict, list))}
                                                                    for r in tr["regions"]]))
    sc = _safe(evidence.scenario_results)
    if sc:
        files["scenarios_blanket.csv"] = _df_csv(pd.DataFrame(sc["blanket_scenarios"]))
        files["scenarios_by_region.csv"] = _df_csv(pd.DataFrame(sc["by_region"]))
    pl = _safe(evidence.optimal_plan)
    if pl:
        files["plan_cost_vs_cooling.csv"] = _df_csv(pd.DataFrame(pl.get("cost_curve", [])))
        files["plan_by_region.csv"] = _df_csv(pd.DataFrame([{**{k: v for k, v in r.items() if k != "mix"},
                                                             "mix": "; ".join(f"{m['option']}: {m['cells']}" for m in r["mix"])}
                                                            for r in pl.get("by_region", [])]))
        files["plan_effect_on_hotspots.csv"] = _df_csv(pd.DataFrame(pl.get("effect_on_hotspots", [])))
    co = paths.table("cell_options.parquet")
    if co is not None:
        from app.v6 import heatmaps
        t = co[co["plan_option"] != "none"][["cell_id", "region_id", "population", "plan_option", "plan_dLST", "plan_dLST_lo80", "plan_dLST_hi80"]]
        t = t[heatmaps.municipal(t["cell_id"].to_numpy())]
        xy = evidence._cell_coords()
        files["plan_cells.csv"] = _df_csv((t.join(xy, on="cell_id") if xy is not None else t).round(4))
    hi = _safe(evidence.heat_index)
    if hi:
        files["heat_index_by_date.csv"] = _df_csv(pd.DataFrame(hi["dates"]))
    val = _safe(evidence.validation)
    if val and val.get("ablation"):
        files["validation_cv_metrics.csv"] = _df_csv(pd.DataFrame(val["ablation"]))
    readme = ("Pune Urban Heat Assessment - data export (EDAI v6)\n"
              f"Generated {dt.date.today().isoformat()}.\n\nAll temperatures are Landsat land-surface temperature at ~10:30 (degC).\n"
              "2025 'v6_predicted' values are out-of-sample (model trained on 2020-2024).\n"
              "Regions R1-R8: 4 latitude bands x west/east. Cell files: 100 m cells inside the 2017 PMC ward boundary.\n"
              "Plan costs are placeholder unit costs.\n\nFiles:\n" + "\n".join(f"  {k}" for k in sorted(files)))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", readme)
        for k, v in files.items():
            z.writestr(k, v)
    return buf.getvalue()


def export_catalogue() -> Dict[str, Any]:
    from app.v6 import heatmaps
    seasons = heatmaps.SEASONS
    return {"report": [{"format": "html", "label": "Report (HTML, print to PDF)", "path": "/v6/report.html"},
                       {"format": "md", "label": "Report (Markdown)", "path": "/v6/report.md"}],
            "data": [{"format": "zip", "label": "All tables (CSV, ZIP)", "path": "/v6/export/tables.zip"}],
            "maps": [{"season": s, "kind": k, "path": f"/v6/heatmap/{s}/{k}.png"} for s in seasons for k in heatmaps.KINDS]}

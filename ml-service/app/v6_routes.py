"""FastAPI routes for the EDAI v6 layer: heat stress & hotspots, drivers, scenarios, optimised plan,
validation, trends / seasonal zones and the live cooling simulator."""
import logging
import os
import threading
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.v6 import evidence, paths, simulator, trends
from app.v6 import model as v6m

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v6", tags=["v6"])


def _guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # pragma: no cover - defensive
        logger.error(f"[v6] {getattr(fn, '__name__', fn)} failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")


@router.get("/status")
def v6_status():
    return {"model_available": v6m.available(), "dataset": paths.dataset_path(), "model_dir": paths.model_dir(),
            "inventory": paths.inventory(), "simulator": simulator.status()}


@router.get("/heat-stress")
def v6_heat_stress(season: Optional[str] = Query(None)):
    return _guard(evidence.heat_stress_summary, season)


@router.get("/hotspot-cells")
def v6_hotspot_cells(season: Optional[str] = Query(None), max_points: int = Query(60000, ge=100, le=80000),
                     include_cold: bool = Query(True)):
    return _guard(evidence.hotspot_cells, season, max_points, include_cold)


@router.get("/drivers")
def v6_drivers():
    return _guard(evidence.driver_contributions)


@router.get("/scenarios")
def v6_scenarios():
    return _guard(evidence.scenario_results)


@router.get("/plan")
def v6_plan():
    return _guard(evidence.optimal_plan)


@router.get("/plan/placement")
def v6_plan_placement(max_points: int = Query(15000, ge=100, le=80000), option: Optional[str] = Query(None),
                      region: Optional[str] = Query(None)):
    return _guard(evidence.plan_placement, max_points, option, region)


@router.get("/heat-index")
def v6_heat_index(year: Optional[int] = Query(None)):
    return _guard(evidence.heat_index, year)


@router.get("/holdout-2025")
def v6_holdout_2025():
    from app.v6 import holdout
    return _guard(holdout.summary_2025)


@router.get("/holdout-2025/map")
def v6_holdout_2025_map(max_points: int = Query(15000, ge=100, le=80000), season: Optional[str] = Query(None),
                        region: Optional[str] = Query(None)):
    from app.v6 import holdout
    return _guard(holdout.map_2025, max_points, "error", season, region)


@router.get("/heatmap/info")
def v6_heatmap_info():
    from app.v6 import heatmaps
    return _guard(heatmaps.info)


@router.get("/heatmap/{season}/{kind}.png")
def v6_heatmap_png(season: str, kind: str, refresh: bool = False):
    from fastapi.responses import Response
    from app.v6 import heatmaps
    data = _guard(heatmaps.render, season, kind, refresh)
    return Response(content=data, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


def _report():
    """Build the report with whatever AI analysis / news is already in memory (never triggers a slow LLM call)."""
    from app.v6 import report
    llm, news, status = None, None, None
    try:
        from app import main as _main
        from app.news_extractor import NewsExtractor
        llm = (_main._AGENTIC_CACHE or {}).get("value")
        news = NewsExtractor._cached_events
        status = NewsExtractor.last_status
    except Exception:
        pass
    return report.build(llm=llm, news=news, news_status=status)


@router.get("/report")
def v6_report():
    from app.v6 import report
    rep = _guard(_report)
    return {**rep, "markdown": report.to_markdown(rep), "exports": report.export_catalogue()}


@router.get("/report.html")
def v6_report_html(download: bool = False):
    from fastapi.responses import HTMLResponse
    from app.v6 import report
    rep = _guard(_report)
    body = report.to_html(rep, report.images_for(rep))
    headers = {"Content-Disposition": 'attachment; filename="pune_heat_assessment_2025.html"'} if download else {}
    return HTMLResponse(body, headers=headers)


@router.get("/report.md")
def v6_report_md():
    from fastapi.responses import Response
    from app.v6 import report
    md = report.to_markdown(_guard(_report))
    return Response(md, media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="pune_heat_assessment_2025.md"'})


@router.get("/export/tables.zip")
def v6_export_tables():
    from fastapi.responses import Response
    from app.v6 import report
    data = _guard(report.tables_zip)
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="pune_heat_data_2025.zip"'})


@router.get("/model-vs-actual")
def v6_model_vs_actual():
    from app.v6 import holdout
    return _guard(holdout.model_vs_actual)


@router.get("/validation")
def v6_validation():
    return _guard(evidence.validation)


@router.get("/trends")
def v6_trends(year: Optional[int] = Query(None)):
    return _guard(trends.historical_trends, year)


@router.get("/seasonal-zones")
def v6_seasonal_zones(year: int = Query(2025)):
    return _guard(trends.seasonal_zones, year)


@router.get("/simulator/options")
def v6_sim_options():
    return _guard(simulator.options_catalogue)


@router.get("/simulator/status")
def v6_sim_status():
    return simulator.status()


class SimRequest(BaseModel):
    options: List[str] = Field(..., min_length=1)
    overrides: Optional[Dict[str, Dict[str, float]]] = None
    region: str = "All"
    priority: str = "people"
    coverage_pct: float = Field(100.0, ge=0, le=100)
    mode: str = "joint"
    max_dates: Optional[int] = Field(3, ge=1, le=50)


@router.post("/simulator/run")
def v6_sim_run(req: SimRequest):
    if not v6m.available():
        raise HTTPException(status_code=404, detail="v6 model or dataset not found (see /v6/status)")
    return _guard(simulator.run, req.options, req.overrides, req.region, req.priority, req.coverage_pct,
                  req.mode, req.max_dates)


def warm_up_in_background():
    """Load the model and the simulator's season rows in the background so the first simulation is quick."""
    if os.getenv("V6_WARM_SIMULATOR", "true").lower() != "true" or not v6m.available():
        return

    def _work():
        try:
            simulator.setup()
            trends._season_means()
        except Exception as e:  # pragma: no cover - defensive
            logger.error(f"[v6] warm-up failed: {e}", exc_info=True)

    threading.Thread(target=_work, name="v6-warmup", daemon=True).start()

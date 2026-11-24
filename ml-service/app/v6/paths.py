"""Locate v6 files by name under a few search roots (same idea as the notebook's v6_find)."""
import glob
import json
import logging
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

CITY = "Pune"


def search_roots() -> List[Path]:
    env = os.getenv("V6_SEARCH_ROOTS", "")
    roots = [Path(p) for p in env.split(os.pathsep) if p.strip()]
    base = settings.BASE_DIR
    v6 = settings.DATA_DIR / "v6"
    # data/v6/{dataset, model, outputs} is the standard layout; the legacy folder names still work if present
    roots += [v6 / "dataset", v6 / "model", v6 / "outputs", settings.DATA_DIR,
              base / "pune", base / "pune_", base / "pune_v2_model"]
    seen, out = set(), []
    for r in roots:
        if r.is_dir() and str(r) not in seen:
            seen.add(str(r))
            out.append(r)
    return out


_FILE_CACHE: Dict[str, Optional[str]] = {}


def find(filename: str) -> Optional[str]:
    """First match of a file name under the search roots (cached)."""
    if filename in _FILE_CACHE:
        return _FILE_CACHE[filename]
    hit = None
    top = settings.BASE_DIR / filename          # files dropped at the repo root (not searched recursively)
    if top.is_file():
        hit = str(top)
    for root in ([] if hit else search_roots()):
        found = sorted(glob.glob(os.path.join(str(root), "**", filename), recursive=True))
        if found:
            hit = found[0]
            break
    _FILE_CACHE[filename] = hit
    return hit


def dataset_path() -> Optional[str]:
    if settings.DATASET_PATH.exists():
        return str(settings.DATASET_PATH)
    return find("pune_dataset.parquet")


def model_dir() -> Optional[str]:
    p = find("physics_baseline.json")
    return os.path.dirname(p) if p else None


_TABLES: Dict[str, Any] = {}


def table(name: str):
    """Read an offline output by file name (cached). None when it is not present."""
    if name in _TABLES:
        return _TABLES[name]
    p, t = find(name), None
    if p:
        try:
            if name.endswith(".csv"):
                t = pd.read_csv(p)
            elif name.endswith(".parquet"):
                t = pd.read_parquet(p)
            elif name.endswith(".json"):
                with open(p, encoding="utf-8") as f:
                    t = json.load(f)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(f"[v6] could not read {p}: {exc}")
    _TABLES[name] = t
    return t


def py(v):
    """numpy / NaN -> JSON-safe python."""
    if v is None:
        return None
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if (math.isnan(v) or math.isinf(v)) else round(float(v), 3)
    return v


def r(v, d: int = 3):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(f) else round(f, d)


def recs(df: Optional[pd.DataFrame], cols: Optional[List[str]] = None, n: Optional[int] = None) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    d = df[[c for c in (cols or df.columns) if c in df.columns]]
    d = d.head(n) if n else d
    return [{k: py(v) for k, v in row.items()} for row in d.to_dict("records")]


LAT_BANDS = ["southern", "south-central", "north-central", "northern"]
LON_BANDS = ["western", "eastern"]


def region_label(region_id: int) -> str:
    row, col = (region_id - 1) % 4, (region_id - 1) // 4
    return f"R{region_id} ({LAT_BANDS[row]}-{LON_BANDS[col]})"


def inventory() -> Dict[str, Any]:
    files = {
        "dataset": ["pune_dataset.parquet", "pune_static.parquet", "pune_scenes.csv"],
        "model": ["physics_baseline.json", "features.json", "model_main_q50.json", "model_main_q10.json",
                  "model_main_q90.json", "calibration.json", "cv_metrics.csv"],
        "hotspots": ["hotspot_summary.csv", "hotspot_summary_urban.csv", "exposure_by_region.csv",
                     "exposure_by_region_urban.csv", "exposure_by_lcz_urban.csv", "hotspot_clusters_urban.csv",
                     "hotspot_cells_urban.parquet", "plan_effect_on_hotspots_urban.csv"],
        "drivers": ["drivers_by_region.csv", "drivers_by_season.csv", "drivers_by_region_season.csv"],
        "scenarios": ["blanket_by_intervention.csv", "blanket_by_region.csv", "cost_vs_cooling.csv",
                      "plan_by_region.csv", "scenario_config.json", "cell_options.parquet"],
        "heat_index": ["heat_index_by_date.csv"],
        "validation_extra": ["cv_predictions.parquet"],
    }
    out = {k: {f: find(f) is not None for f in fs} for k, fs in files.items()}
    md = model_dir()
    out["fold_models"] = len(glob.glob(os.path.join(md, "fold_models", "main_fold*.json"))) if md else 0
    out["search_roots"] = [str(p) for p in search_roots()]
    return out

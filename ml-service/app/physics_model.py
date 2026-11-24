import numpy as np
import pandas as pd
from typing import Dict, Any, List

PHYSICS_REQUIRED_COLS = [
    "era5_t2m", "era5_ssrd_wm2", "era5_strd_wm2",
    "albedo", "emissivity", "wind_speed",
    "wc_tree", "wc_grass", "wc_water",
    "canyon_hw", "frontal_area_index"
]

SIGMA = 5.670374419e-8
RHO_CP = 1225.0

def calculate_physics_lst(df: pd.DataFrame, phys_params: Dict[str, float]) -> np.ndarray:
    """
    Computes physics-based Land Surface Temperature Ts_phys in Celsius.
    Reproduces the exact formulation from Cell 9 of the EDAI Pune notebook.
    
    Formula:
      ta_c = era5_t2m
      ta_k = ta_c + 273.15
      wind = max(wind_speed, 0.1)
      fevap = clip(c_tree*wc_tree + c_grass*wc_grass + c_water*wc_water, 0, 0.95)
      morph = 0.5 * max(canyon_hw, 0) + 0.5 * max(frontal_area_index, 0)
      ra = max(a_drag / (wind * (1 + c_morph * morph)), 5)
      abs_sw = (1 - albedo) * era5_ssrd_wm2
      net_lw = emissivity * era5_strd_wm2 - emissivity * SIGMA * (ta_k**4)
      latent = -fevap * max(abs_sw + net_lw, 0)
      denom = max(4 * emissivity * SIGMA * (ta_k**3) + RHO_CP / ra, 1e-6)
      Ts_phys = ta_c + (abs_sw + net_lw + latent) / denom
    """
    for col in PHYSICS_REQUIRED_COLS:
        if col not in df.columns:
            raise ValueError(f"Missing required physics column: {col}")

    p = phys_params
    ta_c = df["era5_t2m"].to_numpy(dtype=float)
    ta_k = ta_c + 273.15

    sw = df["era5_ssrd_wm2"].to_numpy(dtype=float)
    lw = df["era5_strd_wm2"].to_numpy(dtype=float)
    alb = df["albedo"].to_numpy(dtype=float)
    eps = df["emissivity"].to_numpy(dtype=float)

    wind = np.maximum(df["wind_speed"].to_numpy(dtype=float), 0.1)

    c_tree = float(p.get("c_tree", 0.6903228202423147))
    c_grass = float(p.get("c_grass", 0.24455025810166736))
    c_water = float(p.get("c_water", 0.9499999880719012))
    a_drag = float(p.get("a_drag", 59.1617844729534))
    c_morph = float(p.get("c_morph", 1.1431231629170735))

    fevap = np.clip(
        c_tree * df["wc_tree"].to_numpy(dtype=float) +
        c_grass * df["wc_grass"].to_numpy(dtype=float) +
        c_water * df["wc_water"].to_numpy(dtype=float),
        0.0, 0.95
    )

    morph = 0.5 * np.maximum(df["canyon_hw"].to_numpy(dtype=float), 0.0) + \
            0.5 * np.maximum(df["frontal_area_index"].to_numpy(dtype=float), 0.0)

    ra = np.maximum(a_drag / (wind * (1.0 + c_morph * morph)), 5.0)

    abs_sw = (1.0 - alb) * sw
    net_lw = eps * lw - eps * SIGMA * (ta_k ** 4)
    latent = -fevap * np.maximum(abs_sw + net_lw, 0.0)

    denom = np.maximum(4.0 * eps * SIGMA * (ta_k ** 3) + RHO_CP / ra, 1e-6)

    ts_phys = ta_c + (abs_sw + net_lw + latent) / denom
    return ts_phys

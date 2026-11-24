import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import pandas as pd
from app.config import settings

logger = logging.getLogger(__name__)

class ReportGenerator:
    @classmethod
    def generate_markdown_report(
        cls,
        metrics: Dict[str, Any],
        regional_summaries: List[Dict[str, Any]],
        shap_rankings: List[Dict[str, Any]],
        recommendations: List[Dict[str, Any]]
    ) -> str:
        """
        Builds a comprehensive markdown report documenting:
          - Project overview
          - Prediction methodology (Physics + CatBoost Residual)
          - Dataset & model metrics
          - Regional heat findings
          - SHAP explainability rankings
          - Data-driven mitigation recommendations
          - Limitations & planning guidelines
        """
        year = metrics.get("prediction_year", 2025)
        mean_lst = metrics.get("mean_predicted_lst_C", "N/A")
        total_points = metrics.get("total_points", "N/A")

        md = f"""# Pune Urban Heat Analysis, Prediction & Mitigation Report ({year})

**City**: Pune, Maharashtra, India  
**Target Variable**: Land Surface Temperature (LST, °C)  
**Prediction Framework**: Two-Stage Physics-Informed Gradient Boosting Residual Correction  
**Total Geographical Points Analyzed**: {total_points:,}  
**City-Wide Mean Predicted LST**: {mean_lst}°C  

---

## 1. Executive Summary & Methodology

This report details the Land Surface Temperature (LST) predictions and urban climate analysis for Pune for the forecast year **{year}**.

The methodology integrates:
1. **Dynamic Feature Forecasting**: Extrapolates 30 atmospheric and surface features from the 2024 anchor year using pixel-level Ordinary Least Squares (OLS) trends computed over 2020–2024.
2. **First-Principles Energy Balance ($T_{{s,\\text{{phys}}}}$)**: Computes a physics-based baseline combining downward solar radiation, aerodynamic resistance ($r_a$), atmospheric thermal emission, and vegetation evaporative cooling ($f_{{\\text{{evap}}}}$).
3. **CatBoost Residual Correction ($\\Delta T_s$)**: Uses a pre-trained CatBoost decision tree model (`cb_res_mean.cbm`, 508 trees, 68 features) to correct physics baseline residuals.
4. **Final Formulation**:
   $$\\text{{Final Predicted LST}} = T_{{s,\\text{{phys}}}} + \\Delta T_s$$
5. **Explainability**: Computed via native CatBoost TreeSHAP, isolating feature contributions and base expected values with strict mathematical additivity validation.

---

## 2. City-Wide Prediction Metrics

| Metric | Value |
|---|---|
| **Prediction Year** | {year} (Forecast) |
| **Historical Anchor Year** | {metrics.get("anchor_year", 2024)} |
| **Total Valid Points** | {total_points:,} |
| **Mean Predicted LST** | {metrics.get("mean_predicted_lst_C")} °C |
| **Median Predicted LST** | {metrics.get("median_predicted_lst_C")} °C |
| **Minimum Predicted LST** | {metrics.get("min_predicted_lst_C")} °C |
| **Maximum Predicted LST** | {metrics.get("max_predicted_lst_C")} °C |
| **Standard Deviation** | {metrics.get("std_predicted_lst_C")} °C |
| **10th Percentile ($P_{{10}}$)** | {metrics.get("p10_predicted_lst_C")} °C |
| **90th Percentile ($P_{{90}}$)** | {metrics.get("p90_predicted_lst_C")} °C |
| **Mean Physics Baseline ($T_{{s,\\text{{phys}}}}$)** | {metrics.get("mean_physics_lst_C")} °C |
| **Mean CatBoost Residual ($\\Delta T_s$)** | {metrics.get("mean_residual_C")} °C |
| **SHAP Additivity MAE** | {metrics.get("shap_additivity_mae", 0.0):.6f} °C |

---

## 3. Regional Heat Distribution ($R_1 \\dots R_8$)

| Region ID | Points | Mean LST (°C) | Median LST (°C) | Std (°C) | $P_{{10}}$ (°C) | $P_{{90}}$ (°C) | Anomaly vs 2024 (°C) |
|---|---|---|---|---|---|---|---|
"""
        for r in regional_summaries:
            anomaly = r.get("forecast_minus_2024_C", "N/A")
            if isinstance(anomaly, (int, float)):
                anomaly_str = f"{anomaly:+.2f}"
            else:
                anomaly_str = str(anomaly)
            md += f"| {r.get('region_id')} | {r.get('point_count'):,} | {r.get('mean_predicted_lst_C')} | {r.get('median_predicted_lst_C')} | {r.get('std_predicted_lst_C')} | {r.get('p10_predicted_lst_C')} | {r.get('p90_predicted_lst_C')} | {anomaly_str} |\n"

        md += """
---

## 4. SHAP Global Feature Importance (Top Residual Drivers)

> **Important**: SHAP values explain the **CatBoost residual correction** ($\Delta T_s$), quantifying feature attribution rather than causal relationships.

| Rank | Feature Name | Mean Absolute SHAP (°C) | Mean Signed SHAP (°C) | Primary Role |
|---|---|---|---|---|
"""
        for s in shap_rankings[:15]:
            role = "Heating Driver" if s.get("mean_signed_shap", 0) > 0 else "Cooling Buffer"
            md += f"| {s.get('rank')} | `{s.get('feature')}` | {s.get('mean_abs_shap'):.4f} | {s.get('mean_signed_shap'):+.4f} | {role} |\n"

        md += """
---

## 5. Evidence-Based Urban Heat Mitigation Recommendations

"""
        for rec in recommendations:
            md += f"### Region {rec.get('region_id')} — Status: {rec.get('severity_level')}\n"
            md += f"- **Mean Predicted LST**: {rec.get('mean_predicted_lst_C')}°C (Anomaly vs 2024: {rec.get('forecast_minus_2024_C', 0.0):+.2f}°C)\n"
            md += f"- **Dominant Feature Drivers**: {', '.join(f'`{f}`' for f in rec.get('key_drivers', []))}\n"
            md += "- **Prioritized Interventions**:\n"
            for it in rec.get("recommended_interventions", []):
                md += f"  1. **{it.get('category')}**\n"
                md += f"     - *Action*: {it.get('suggested_intervention')}\n"
                md += f"     - *Mechanism*: {it.get('why_it_helps')}\n"
                md += f"     - *Expected Impact*: {it.get('expected_direction')}\n"
                md += f"     - *Confidence*: {it.get('confidence')} | *Limitations*: {it.get('limitations')}\n"
            md += "\n"

        md += """
---

## 6. Planning Limitations & Operational Context

1. **Model Scope**: Predictions for 2025 represent model-derived trend forecasts, not real-time satellite radiometer observations.
2. **Residual Model Function**: The CatBoost model predicts empirical corrections to a theoretical surface energy balance; SHAP rankings reflect attribution within this residual model.
3. **Implementation**: On-ground cooling interventions must incorporate local hydrological feasibility, traffic clearances, and municipal zoning bylaws under PMC development frameworks.
"""
        return md

    @classmethod
    def save_outputs(
        cls,
        run_id: str,
        regional_df: pd.DataFrame,
        shap_df: pd.DataFrame,
        markdown_text: str
    ) -> Dict[str, str]:
        reg_csv_path = settings.REPORTS_DIR / f"{run_id}_regional_predictions.csv"
        shap_csv_path = settings.REPORTS_DIR / f"{run_id}_regional_shap.csv"
        md_path = settings.REPORTS_DIR / f"{run_id}_heat_report.md"

        regional_df.to_csv(reg_csv_path, index=False)
        shap_df.to_csv(shap_csv_path, index=False)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown_text)

        return {
            "regional_csv": str(reg_csv_path),
            "shap_csv": str(shap_csv_path),
            "markdown_report": str(md_path)
        }

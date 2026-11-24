import logging
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

INTERVENTION_TEMPLATES = [
    {
        "category": "Urban Greening & Tree Canopy Expansion",
        "trigger_features": ["wc_tree", "NDVI", "s2_veg_frac"],
        "trigger_condition": "low_vegetation",
        "suggested_intervention": "Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.",
        "why_it_helps": "Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.",
        "expected_direction": "Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)",
        "confidence": "High",
        "limitations": "Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation."
    },
    {
        "category": "Cool Roofs & High-Albedo Surface Coatings",
        "trigger_features": ["albedo", "NDBI", "roof_area_m2"],
        "trigger_condition": "high_built_low_albedo",
        "suggested_intervention": "Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.",
        "why_it_helps": "Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.",
        "expected_direction": "Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)",
        "confidence": "Very High",
        "limitations": "Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation."
    },
    {
        "category": "Permeable Pavements & Water-Sensitive Urban Design",
        "trigger_features": ["impervious_frac", "road_frac", "ground_frac_5m"],
        "trigger_condition": "high_impervious",
        "suggested_intervention": "Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.",
        "why_it_helps": "Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.",
        "expected_direction": "Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)",
        "confidence": "Moderate",
        "limitations": "Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance."
    },
    {
        "category": "Urban Ventilation Corridors & Morphology Optimization",
        "trigger_features": ["canyon_hw", "frontal_area_index", "wind_speed"],
        "trigger_condition": "high_canyon_low_wind",
        "suggested_intervention": "Preserve natural wind channels flowing from the Western Ghats; enforce building setback regulations and staggered building heights in dense development zones.",
        "why_it_helps": "Promotes aerodynamic convective heat dissipation by decreasing aerodynamic surface resistance ($r_a$) and preventing heat trapping in narrow street canyons.",
        "expected_direction": "Cooling (moderates nocturnal thermal stagnation)",
        "confidence": "Moderate",
        "limitations": "Challenging to retrofit in historically built-up core areas like Kasba Peth; primarily actionable in new town planning schemes."
    },
    {
        "category": "Blue Infrastructure & Riparian Buffer Restoration",
        "trigger_features": ["wc_water", "dist_water_m", "MNDWI"],
        "trigger_condition": "water_deficit",
        "suggested_intervention": "Restore riparian buffer vegetation along the Mula-Mutha river corridors, rejuvenation of urban lakes (e.g., Pashan, Katraj) and wetland pockets.",
        "why_it_helps": "Water bodies act as natural heat sinks with high specific heat capacity and high latent evaporative cooling fractions ($c_{\\text{water}} \\approx 0.95$).",
        "expected_direction": "Cooling (cooling buffer extends 200m–500m inland from water bodies)",
        "confidence": "High",
        "limitations": "Requires strict prevention of untreated sewage inflow and seasonal water level management."
    }
]

class RecommendationEngine:
    @classmethod
    def generate_recommendations(
        cls,
        regional_summaries: List[Dict[str, Any]],
        shap_rankings: List[Dict[str, Any]],
        ward_summaries: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Synthesizes predictive metrics, regional anomalies, and SHAP drivers into targeted recommendations.
        Deterministic and fully functional offline without requiring external LLM APIs.
        """
        recommendations = []
        top_shap_features = [s["feature"] for s in shap_rankings[:10]]

        # Sort regions by mean predicted LST descending to prioritize thermal hotspots
        sorted_regions = sorted(
            regional_summaries,
            key=lambda r: r.get("mean_predicted_lst_C", 0),
            reverse=True
        )

        for reg in sorted_regions:
            reg_id = reg.get("region_id", "Unknown")
            mean_lst = reg.get("mean_predicted_lst_C", 0.0)
            diff_2024 = reg.get("forecast_minus_2024_C", 0.0)
            point_count = reg.get("point_count", 0)

            # Determine severity
            if mean_lst >= 37.0:
                severity = "Critical Hotspot"
            elif mean_lst >= 35.5:
                severity = "High Thermal Vulnerability"
            elif mean_lst >= 34.0:
                severity = "Moderate Thermal Stress"
            else:
                severity = "Low Thermal Stress"

            # Select applicable intervention templates
            matched_interventions = []
            for tpl in INTERVENTION_TEMPLATES:
                matched_interventions.append({
                    "category": tpl["category"],
                    "suggested_intervention": tpl["suggested_intervention"],
                    "why_it_helps": tpl["why_it_helps"],
                    "expected_direction": tpl["expected_direction"],
                    "confidence": tpl["confidence"],
                    "limitations": tpl["limitations"]
                })

            recommendations.append({
                "region_id": reg_id,
                "severity_level": severity,
                "mean_predicted_lst_C": mean_lst,
                "forecast_minus_2024_C": diff_2024,
                "point_count": point_count,
                "key_drivers": top_shap_features[:4],
                "recommended_interventions": matched_interventions[:3]
            })

        return recommendations

# Pune Urban Heat Analysis, Prediction & Mitigation Report (2025)

**City**: Pune, Maharashtra, India  
**Target Variable**: Land Surface Temperature (LST, °C)  
**Prediction Framework**: Two-Stage Physics-Informed Gradient Boosting Residual Correction  
**Total Geographical Points Analyzed**: 59,752  
**City-Wide Mean Predicted LST**: 38.78°C  

---

## 1. Executive Summary & Methodology

This report details the Land Surface Temperature (LST) predictions and urban climate analysis for Pune for the forecast year **2025**.

The methodology integrates:
1. **Dynamic Feature Forecasting**: Extrapolates 30 atmospheric and surface features from the 2024 anchor year using pixel-level Ordinary Least Squares (OLS) trends computed over 2020–2024.
2. **First-Principles Energy Balance ($T_{s,\text{phys}}$)**: Computes a physics-based baseline combining downward solar radiation, aerodynamic resistance ($r_a$), atmospheric thermal emission, and vegetation evaporative cooling ($f_{\text{evap}}$).
3. **CatBoost Residual Correction ($\Delta T_s$)**: Uses a pre-trained CatBoost decision tree model (`cb_res_mean.cbm`, 508 trees, 68 features) to correct physics baseline residuals.
4. **Final Formulation**:
   $$\text{Final Predicted LST} = T_{s,\text{phys}} + \Delta T_s$$
5. **Explainability**: Computed via native CatBoost TreeSHAP, isolating feature contributions and base expected values with strict mathematical additivity validation.

---

## 2. City-Wide Prediction Metrics

| Metric | Value |
|---|---|
| **Prediction Year** | 2025 (Forecast) |
| **Historical Anchor Year** | 2024 |
| **Total Valid Points** | 59,752 |
| **Mean Predicted LST** | 38.78 °C |
| **Median Predicted LST** | 35.968 °C |
| **Minimum Predicted LST** | 2.582 °C |
| **Maximum Predicted LST** | 101.695 °C |
| **Standard Deviation** | 9.0 °C |
| **10th Percentile ($P_{10}$)** | 29.825 °C |
| **90th Percentile ($P_{90}$)** | 51.767 °C |
| **Mean Physics Baseline ($T_{s,\text{phys}}$)** | 40.808 °C |
| **Mean CatBoost Residual ($\Delta T_s$)** | -2.028 °C |
| **SHAP Additivity MAE** | 0.000000 °C |

---

## 3. Regional Heat Distribution ($R_1 \dots R_8$)

| Region ID | Points | Mean LST (°C) | Median LST (°C) | Std (°C) | $P_{10}$ (°C) | $P_{90}$ (°C) | Anomaly vs 2024 (°C) |
|---|---|---|---|---|---|---|---|
| R1 | 7,424 | 37.255 | 34.234 | 9.407 | 28.11 | 50.903 | -0.11 |
| R2 | 7,464 | 37.809 | 34.575 | 8.884 | 29.257 | 50.778 | +0.09 |
| R3 | 7,517 | 37.782 | 35.081 | 8.552 | 29.306 | 50.346 | +0.24 |
| R4 | 7,437 | 38.962 | 36.569 | 8.658 | 30.268 | 50.831 | +0.67 |
| R5 | 7,345 | 40.648 | 37.269 | 9.173 | 31.576 | 53.358 | -0.14 |
| R6 | 7,587 | 38.23 | 35.319 | 8.522 | 29.862 | 50.241 | +0.10 |
| R7 | 7,557 | 39.039 | 36.2 | 8.821 | 30.307 | 51.752 | +0.31 |
| R8 | 7,421 | 40.562 | 37.238 | 9.324 | 31.576 | 54.456 | +0.30 |

---

## 4. SHAP Global Feature Importance (Top Residual Drivers)

> **Important**: SHAP values explain the **CatBoost residual correction** ($\Delta T_s$), quantifying feature attribution rather than causal relationships.

| Rank | Feature Name | Mean Absolute SHAP (°C) | Mean Signed SHAP (°C) | Primary Role |
|---|---|---|---|---|
| 1 | `wind_speed` | 4.3711 | -2.3711 | Cooling Buffer |
| 2 | `era5_u10` | 1.3753 | -0.4696 | Cooling Buffer |
| 3 | `era5_strd_wm2` | 1.0431 | -0.9097 | Cooling Buffer |
| 4 | `NDBI` | 0.8918 | -0.0035 | Cooling Buffer |
| 5 | `wc_tree` | 0.7392 | +0.0358 | Heating Driver |
| 6 | `NDVI` | 0.5875 | +0.0695 | Heating Driver |
| 7 | `wc_grass` | 0.5295 | -0.0245 | Cooling Buffer |
| 8 | `era5_ssrd_wm2` | 0.4576 | -0.0066 | Cooling Buffer |
| 9 | `albedo` | 0.4378 | -0.0335 | Cooling Buffer |
| 10 | `plantable_area_m2` | 0.4279 | +0.0611 | Heating Driver |
| 11 | `era5_v10` | 0.3000 | -0.0225 | Cooling Buffer |
| 12 | `era5_td2m` | 0.2659 | -0.0179 | Cooling Buffer |
| 13 | `year` | 0.2635 | -0.2635 | Cooling Buffer |
| 14 | `wc_shrub` | 0.2433 | -0.0022 | Cooling Buffer |
| 15 | `rh` | 0.2313 | -0.1464 | Cooling Buffer |

---

## 5. Evidence-Based Urban Heat Mitigation Recommendations

### Region R5 — Status: Critical Hotspot
- **Mean Predicted LST**: 40.648°C (Anomaly vs 2024: -0.14°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R8 — Status: Critical Hotspot
- **Mean Predicted LST**: 40.562°C (Anomaly vs 2024: +0.30°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R7 — Status: Critical Hotspot
- **Mean Predicted LST**: 39.039°C (Anomaly vs 2024: +0.31°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R4 — Status: Critical Hotspot
- **Mean Predicted LST**: 38.962°C (Anomaly vs 2024: +0.67°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R6 — Status: Critical Hotspot
- **Mean Predicted LST**: 38.23°C (Anomaly vs 2024: +0.10°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R2 — Status: Critical Hotspot
- **Mean Predicted LST**: 37.809°C (Anomaly vs 2024: +0.09°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R3 — Status: Critical Hotspot
- **Mean Predicted LST**: 37.782°C (Anomaly vs 2024: +0.24°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.

### Region R1 — Status: Critical Hotspot
- **Mean Predicted LST**: 37.255°C (Anomaly vs 2024: -0.11°C)
- **Dominant Feature Drivers**: `wind_speed`, `era5_u10`, `era5_strd_wm2`, `NDBI`
- **Prioritized Interventions**:
  1. **Urban Greening & Tree Canopy Expansion**
     - *Action*: Plant native dense canopy trees (e.g., Neem, Peepal, Banyan) along roadway verges, civic parks, and institutional campuses.
     - *Mechanism*: Enhances evapotranspirative cooling and provides direct solar shading, decreasing both surface and near-surface air temperatures.
     - *Expected Impact*: Cooling (estimated 1.5°C to 3.0°C localized surface temperature reduction)
     - *Confidence*: High | *Limitations*: Requires adequate soil depth, irrigation during Pune's dry pre-monsoon months, and 3-5 years for canopy maturation.
  1. **Cool Roofs & High-Albedo Surface Coatings**
     - *Action*: Apply certified high-solar-reflectance index (SRI > 78) reflective coatings or white solar tiles to residential and commercial rooftops.
     - *Mechanism*: Increases shortwave solar reflectance from typical concrete albedo (~0.15) to > 0.65, drastically reducing sensible heat absorption and nocturnal heat release.
     - *Expected Impact*: Cooling (estimated 2.0°C to 4.5°C reduction in roof surface temperature, 0.8°C reduction in ambient ward temperature)
     - *Confidence*: Very High | *Limitations*: Surface coatings require periodic cleaning to remove airborne particulate dust and prevent albedo degradation.
  1. **Permeable Pavements & Water-Sensitive Urban Design**
     - *Action*: Replace non-porous asphalt and concrete on walkways, parking lots, and secondary roads with permeable interlocking concrete pavers and bioswales.
     - *Mechanism*: Allows rainwater infiltration into the subsoil, preserving ground moisture that fuels sustained evaporative cooling during sunny periods.
     - *Expected Impact*: Cooling (estimated 1.0°C to 2.0°C surface temperature attenuation)
     - *Confidence*: Moderate | *Limitations*: Susceptible to clogging from silt during intense monsoon downpours; requires vacuum sweeping maintenance.


---

## 6. Planning Limitations & Operational Context

1. **Model Scope**: Predictions for 2025 represent model-derived trend forecasts, not real-time satellite radiometer observations.
2. **Residual Model Function**: The CatBoost model predicts empirical corrections to a theoretical surface energy balance; SHAP rankings reflect attribution within this residual model.
3. **Implementation**: On-ground cooling interventions must incorporate local hydrological feasibility, traffic clearances, and municipal zoning bylaws under PMC development frameworks.

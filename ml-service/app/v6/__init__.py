"""EDAI v6 layer ported from the analysis notebook.

- paths:      find the v6 dataset, model bundle and offline scenario / hotspot outputs
- model:      physics-informed LST model (energy balance + monotone XGBoost residual)
- simulator:  live cooling simulator (edit the surface, re-run the model, read dLST)
- evidence:   heat stress & exposure, driver contributions, blanket scenarios, optimised plan, validation
- trends:     multi-year Theil-Sen trends and seasonal hot / cold zones
"""

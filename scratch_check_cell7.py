import json

with open("reference/EDAI_Pune_2025_Forecast_CatBoost_SHAP_LangGraph_Gradio_FIXED_v2.ipynb", "r", encoding="utf-8") as f:
    nb = json.load(f)

src = "".join(nb["cells"][7].get("source", []))
for idx, line in enumerate(src.split("\n")):
    if any(k in line for k in ["anchor", "2024", "season", "filter", "usable"]):
        print(f"{idx}: {line}")

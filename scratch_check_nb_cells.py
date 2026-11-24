import json

with open("reference/EDAI_Pune_2025_Forecast_CatBoost_SHAP_LangGraph_Gradio_FIXED_v2.ipynb", "r", encoding="utf-8") as f:
    nb = json.load(f)

for idx, cell in enumerate(nb["cells"]):
    if idx in [7, 8, 9, 16]:
        src = "".join(cell.get("source", []))
        print(f"--- CELL {idx} ---")
        lines = src.split("\n")
        for line in lines[:25]:
            print(line)
        if len(lines) > 25:
            print("...")
            for line in lines[-10:]:
                print(line)

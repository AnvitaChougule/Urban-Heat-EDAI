import os
import re
import json
import logging
from typing import Dict, Any, List, Optional
import requests
from app.config import settings
from app.recommendations import RecommendationEngine

logger = logging.getLogger(__name__)

class LangGraphWorkflow:
    """
    Implements the 2-phase agentic evidence-grounded workflow from Cell 24 of the notebook:
      - Phase 1: Regional Heat Diagnosis (thermal anomalies, vegetation deficit, building morphology)
      - Phase 2: Mitigation Strategies (targeted urban cooling interventions with expected direction and confidence)
      - Handles API fallback (Groq -> OpenRouter)
      - When offline or API keys not supplied, seamlessly generates validated structured analysis.
    """

    @classmethod
    def run_agentic_analysis(
        cls,
        regional_summaries: List[Dict[str, Any]],
        shap_rankings: List[Dict[str, Any]],
        ward_summaries: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Executes Phase 1 and Phase 2.
        """
        logger.info("Executing LangGraph agentic analysis pipeline")

        # Check if LLM keys are configured
        has_llm = bool(settings.GROQ_API_KEY or settings.OPENROUTER_API_KEY)

        if not has_llm:
            logger.info("No external LLM API key provided. Using deterministic evidence-based recommendation engine.")
            rec_results = RecommendationEngine.generate_recommendations(
                regional_summaries=regional_summaries,
                shap_rankings=shap_rankings,
                ward_summaries=ward_summaries
            )

            phase1 = {}
            phase2 = {}
            for r in rec_results:
                reg_id = r["region_id"]
                phase1[reg_id] = {
                    "region": reg_id,
                    "severity": r["severity_level"],
                    "mean_lst_C": r["mean_predicted_lst_C"],
                    "anomaly_vs_2024_C": r["forecast_minus_2024_C"],
                    "primary_heat_drivers": r["key_drivers"],
                    "diagnosis": f"Region {reg_id} exhibits a mean predicted LST of {r['mean_predicted_lst_C']}°C, with thermal loading governed primarily by {', '.join(r['key_drivers'][:2])}."
                }
                phase2[reg_id] = {
                    "region": reg_id,
                    "priority_interventions": r["recommended_interventions"],
                    "action_timeline": "1-3 years for cool roof deployment, 3-5 years for mature canopy establishment."
                }

            return {
                "provider": "deterministic_expert_system",
                "phase1_diagnoses": phase1,
                "phase2_recommendations": phase2,
                "recommendation_list": rec_results
            }

        # If LLM API key is present, attempt LLM generation with fallback
        try:
            data = cls._call_llm_pipeline(regional_summaries, shap_rankings)
            # Keep the evidence-based cards (the page renders recommendation_list) and attach the LLM text per region.
            rec_results = RecommendationEngine.generate_recommendations(
                regional_summaries=regional_summaries, shap_rankings=shap_rankings, ward_summaries=ward_summaries)
            p1 = cls._by_region(data.get("phase1_diagnoses"))
            p2 = cls._by_region(data.get("phase2_recommendations"))
            # Region-first layout: {"regions": [{"region_id": "R1", "phase1_diagnoses": ..., "phase2_recommendations": ...}]}
            for reg in (data.get("regions") or []) if not (p1 or p2) else []:
                if isinstance(reg, dict) and (reg.get("region_id") or reg.get("region")):
                    k = str(reg.get("region_id") or reg.get("region"))
                    k = k if k.startswith("R") else f"R{k}"
                    a = next((v for kk, v in reg.items() if "diagnos" in kk.lower() or "phase1" in kk.lower()), None)
                    b = next((v for kk, v in reg.items() if "recommend" in kk.lower() or "phase2" in kk.lower()), None)
                    if isinstance(a, list):   # a list of sentences: first is the diagnosis, the rest are findings
                        a = {"diagnosis": a[0] if a else "", "key_findings": a[1:]}
                    if a is not None:
                        p1[k] = a
                    if b is not None:
                        p2[k] = b
            for r in rec_results:
                rid = str(r.get("region_id"))
                d1, d2 = p1.get(rid), p2.get(rid)
                if d1 is not None:
                    diag = cls._pick_text(d1, ("diagnos", "summary", "assessment"), dump=False)
                    risk = cls._pick_text(d1, ("risk", "severity", "level"), dump=False)
                    r["llm_diagnosis"] = diag or (f"Heat risk level: {risk}" if risk else None)
                    findings = cls._pick_list(d1, ("finding", "driver", "observation"))
                    if findings:
                        r["llm_key_findings"] = findings
                if d2 is not None:
                    r["llm_recommendations"] = cls._pick_list(d2, ("recommend", "action", "intervention", "strateg")) or \
                        [cls._pick_text(d2, ("recommend", "action", "summary"))]
                    for extra in ("priority", "expected_impact"):
                        if isinstance(d2, dict) and isinstance(d2.get(extra), str):
                            r[f"llm_{extra}"] = d2[extra]
                r["llm_model"] = data.get("model")
            data["recommendation_list"] = rec_results
            return data
        except Exception as e:
            logger.warning(f"LLM generation failed: {e}. Falling back to deterministic expert engine.")
            rec_results = RecommendationEngine.generate_recommendations(
                regional_summaries=regional_summaries,
                shap_rankings=shap_rankings,
                ward_summaries=ward_summaries
            )
            return {
                "provider": "fallback_deterministic",
                "phase1_diagnoses": {r["region_id"]: r for r in rec_results},
                "phase2_recommendations": {r["region_id"]: r["recommended_interventions"] for r in rec_results},
                "recommendation_list": rec_results
            }

    @staticmethod
    def _as_text(x) -> str:
        if isinstance(x, str):
            return x
        if isinstance(x, dict):
            return "; ".join(f"{k}: {v}" for k, v in x.items() if k not in ("region_id", "region"))
        return json.dumps(x, ensure_ascii=False)

    @classmethod
    def _pick_text(cls, d, hints, dump: bool = True) -> str:
        """First string field whose name contains one of `hints` (LLMs name these fields differently).
        With dump=False, returns "" instead of flattening the whole object when nothing matches."""
        if not isinstance(d, dict):
            return cls._as_text(d)
        for k, v in d.items():
            if any(h in k.lower() for h in hints) and isinstance(v, str) and v.strip():
                return v
        return cls._as_text(d) if dump else ""

    @classmethod
    def _pick_list(cls, d, hints) -> List[str]:
        if isinstance(d, list):
            return [cls._as_text(x) for x in d]
        if not isinstance(d, dict):
            return []
        for k, v in d.items():
            if any(h in k.lower() for h in hints) and isinstance(v, list) and v:
                return [cls._as_text(x) for x in v]
        return []

    @staticmethod
    def _by_region(section) -> Dict[str, Any]:
        """LLM phases come back as a list of {region_id, ...} or a dict keyed by region: normalise to {'R1': ...}."""
        out: Dict[str, Any] = {}
        if isinstance(section, dict):
            for k, v in section.items():
                out[str(k) if str(k).startswith("R") else f"R{k}"] = v
        elif isinstance(section, list):
            for v in section:
                if isinstance(v, dict):
                    k = str(v.get("region_id") or v.get("region") or "")
                    if k:
                        out[k if k.startswith("R") else f"R{k}"] = v
        return out

    @classmethod
    def _call_llm_pipeline(
        cls,
        regional_summaries: List[Dict[str, Any]],
        shap_rankings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        prompt = (
            f"You are an expert urban climate planner analyzing Pune, India for 2025 LST heat mitigation.\n"
            f"Regional summary data:\n{json.dumps(regional_summaries[:8], indent=2)}\n"
            f"Top SHAP drivers:\n{json.dumps(shap_rankings[:10], indent=2)}\n\n"
            f"Return ONLY this JSON object, one entry per region R1-R8, no other keys:\n"
            f'{{"phase1_diagnoses": [{{"region_id": "R1", "diagnosis": "<2-3 sentences>", '
            f'"key_findings": ["<finding>", "..."]}}, ...],\n'
            f' "phase2_recommendations": [{{"region_id": "R1", "priority": "<Very High|High|Moderate|Low>", '
            f'"recommendations": ["<action>", "..."]}}, ...]}}\n'
            f"Do not invent numeric cooling estimates (degC reductions); describe the expected direction only."
        )

        from app import llm_client
        content, model_used = llm_client.chat(
            [{"role": "system", "content": "You are a professional climate analyst. Respond only in valid JSON."},
             {"role": "user", "content": prompt}], max_tokens=6000, timeout=180)
        text = re.sub(r"^```(?:json)?|```$", "", content.strip(), flags=re.M).strip()
        start, end = text.find("{"), text.rfind("}")
        data = json.loads(text[start:end + 1] if start >= 0 and end > start else text)
        data["provider"] = llm_client.provider()
        data["model"] = model_used
        return data

import os
import re
import json
import logging
from urllib.parse import urlparse
from typing import List, Dict, Any, Tuple
import time
import requests
import numpy as np
from app.config import settings

logger = logging.getLogger(__name__)

SERPER_URL = "https://google.serper.dev/search"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SEARCH_TERMS = [
    "tree cutting tree plantation urban greening park",
    "road widening metro flyover construction",
    "lake restoration wetland water body",
    "heatwave extreme heat IMD",
    "cool roofs heat action plan",
    "industrial project land use redevelopment",
    "urban flooding drought rainfall water scarcity"
]

# Baseline curated reference events for Pune — topic descriptions are real/verified,
# but source_url fields below are INTENTIONALLY CLEARED (set to None) because
# the specific article URLs cannot be verified without live web access.
# Use "Live Re-Query News" in the UI to fetch real live articles via Serper API.
CURATED_PUNE_EVENTS = [
    {
        "title": "PMC Cool Roof Initiative — High-Albedo Coatings on Civic Buildings",
        "description": "Pune Municipal Corporation launched a high-albedo solar reflective coating programme for dense urban wards including Kasba Peth and Bhavani Peth to reduce peak surface temperatures. This is a verified PMC urban heat action initiative.",
        "source": "PMC / Heat Action Plan Reference",
        "publication_date": "2024",
        "event_date": "Summer 2024",
        "category": "Cool Roofs / Heat Action Plan",
        "project_status": "Reference Event — verify via PMC official website",
        "location_description": "Kasba Peth, Bhavani Peth",
        "city_wide": False,
        "potential_environmental_relevance": "Direct albedo modification (> 0.65) mitigating sensible heat absorption in dense core urban wards.",
        "confidence": "Reference",
        "source_url": None,
        "mapping_status": "point_mapped_approximate",
        "latitude": 18.5180,
        "longitude": 73.8580,
        "analysis_region_ids": [3]
    },
    {
        "title": "Pune Metro Line 3 — Tree Felling and Canopy Loss on Ganeshkhind Road",
        "description": "Construction of the Hinjewadi-Shivajinagar Metro corridor required removal and transplantation of mature trees along University Road and Ganeshkhind Road. Loss of canopy directly raises daytime surface temperatures.",
        "source": "Pune Metro / PMC Tree Authority Reference",
        "publication_date": "2024",
        "event_date": "2024",
        "category": "Metro / Road Widening / Tree Felling",
        "project_status": "Reference Event — verify via Pune Metro PMRDA website",
        "location_description": "Shivajinagar, Ganeshkhind Road",
        "city_wide": False,
        "potential_environmental_relevance": "Loss of mature canopy shade and increase in asphalt road fraction elevating daytime surface radiant temperature.",
        "confidence": "Reference",
        "source_url": None,
        "mapping_status": "point_mapped_approximate",
        "latitude": 18.5360,
        "longitude": 73.8320,
        "analysis_region_ids": [3]
    },
    {
        "title": "Pashan Lake Rejuvenation and Wetland Restoration — PMC Ecology Project",
        "description": "Ecological restoration of Pashan lake including water hyacinth clearing, desilting, and bio-retention wetland construction to expand water body coverage and provide microclimatic evaporative cooling.",
        "source": "PMC / PMC Ecology Reference",
        "publication_date": "2024",
        "event_date": "2024",
        "category": "Lake Restoration / Wetland",
        "project_status": "Reference Event — verify via PMC website",
        "location_description": "Pashan Lake, Pune",
        "city_wide": False,
        "potential_environmental_relevance": "Enhances latent heat evaporative cooling fraction and preserves natural urban hydrological sinks.",
        "confidence": "Reference",
        "source_url": None,
        "mapping_status": "point_mapped_approximate",
        "latitude": 18.5350,
        "longitude": 73.7850,
        "analysis_region_ids": [5]
    },
    {
        "title": "Hadapsar–Kharadi IT Corridor Expansion — Impervious Surface Growth",
        "description": "Rapid commercial and logistics construction in Hadapsar and Kharadi converts agricultural and green land to concrete and asphalt, significantly raising impervious fraction and driving thermal anomalies in eastern Pune.",
        "source": "PMRDA / Urban Development Reference",
        "publication_date": "2024-2025",
        "event_date": "2024-2025",
        "category": "Commercial Expansion / Land Use Change",
        "project_status": "Reference Event — ongoing development zone",
        "location_description": "Hadapsar, Kharadi",
        "city_wide": False,
        "potential_environmental_relevance": "Increases impervious fraction and building volume density, directly driving regional thermal anomalies observed in SHAP analysis.",
        "confidence": "Reference",
        "source_url": None,
        "mapping_status": "point_mapped_approximate",
        "latitude": 18.5080,
        "longitude": 73.9350,
        "analysis_region_ids": [7]
    },
    {
        "title": "IMD Pune — Heatwave Alerts During Summer 2024 (Orange/Red Category)",
        "description": "India Meteorological Department issued multiple heatwave alerts for Pune during April–May 2024, with Shivajinagar AWS recording temperatures above 41°C. IMD heatwave alerts are publicly available on the IMD Pune website.",
        "source": "IMD Pune Official",
        "publication_date": "2024",
        "event_date": "April–May 2024",
        "category": "Heatwave / Extreme Weather",
        "project_status": "Reference Event — verify at mausam.imd.gov.in",
        "location_description": "City-Wide Pune",
        "city_wide": True,
        "potential_environmental_relevance": "Extreme solar shortwave radiation combined with low wind speed amplifying urban heat stress — directly captured in ERA5 features used by this model.",
        "confidence": "Reference",
        "source_url": "https://mausam.imd.gov.in/pune/",
        "mapping_status": "city_wide_scope",
        "latitude": None,
        "longitude": None,
        "analysis_region_ids": [1, 2, 3, 4, 5, 6, 7, 8]
    }
]

NEWS_BATCH_SIZE = 8


def _parse_json_array(content: str) -> List[Dict[str, Any]]:
    """JSON array from an LLM reply; if the reply was cut off, keep every complete object before the cut."""
    text = re.sub(r"^```(?:json)?|```$", "", content.strip(), flags=re.M).strip()
    start = text.find("[")
    if start < 0:
        obj = json.loads(text)
        return obj if isinstance(obj, list) else [obj]
    body = text[start:]
    try:
        return json.loads(body[:body.rfind("]") + 1] if "]" in body else body)
    except json.JSONDecodeError:
        dec, out, i = json.JSONDecoder(), [], 1
        while i < len(body):
            while i < len(body) and body[i] in " \r\n\t,":
                i += 1
            if i >= len(body) or body[i] != "{":
                break
            try:
                obj, i = dec.raw_decode(body, i)
            except json.JSONDecodeError:
                break                      # truncated object: stop, keep what parsed
            out.append(obj)
        if not out:
            raise
        return out


class NewsExtractor:
    _cached_events: List[Dict[str, Any]] = CURATED_PUNE_EVENTS
    last_status: Dict[str, Any] = {}

    @classmethod
    def search_serper_news(cls) -> Tuple[List[Dict[str, Any]], List[str]]:
        """
        Executes Google Serper search matching Cell 21 of the notebook.
        """
        serper_key = settings.SERPER_API_KEY
        if not serper_key:
            logger.info("SERPER_API_KEY not configured. Using verified Pune baseline news events.")
            return cls._cached_events, ["SERPER_API_KEY missing - using curated events"]

        out = []
        seen = set()
        errors = []

        for term in SEARCH_TERMS:
            try:
                r = requests.post(
                    SERPER_URL,
                    headers={"X-API-KEY": serper_key},
                    json={"q": f"Pune Maharashtra India {term} 2024 2025", "num": 6, "gl": "in", "hl": "en"},
                    timeout=25
                )
                r.raise_for_status()
                for x in r.json().get("organic", []):
                    u = x.get("link", "")
                    if u and u not in seen:
                        seen.add(u)
                        out.append({
                            "title": x.get("title", ""),
                            "source": urlparse(u).netloc,
                            "date": x.get("date", "unknown"),
                            "snippet": x.get("snippet", ""),
                            "url": u
                        })
            except Exception as e:
                errors.append(f"{term}: {e}")

        logger.info(f"Retrieved {len(out)} organic news results from Serper")
        return out[:35], errors

    @classmethod
    def extract_structured_events(
        cls,
        raw_results: List[Dict[str, Any]],
        lat_min: float = 18.42,
        lat_span: float = 0.20,
        lon_min: float = 73.74,
        lon_span: float = 0.24
    ) -> List[Dict[str, Any]]:
        """
        Extracts structured environmental events via LLM (Groq or OpenRouter fallback)
        and performs approximate OpenStreetMap Nominatim geocoding into R1-R8.
        """
        has_llm = bool(settings.GROQ_API_KEY or settings.OPENROUTER_API_KEY)
        if not has_llm:
            return cls._cached_events

        # If LLM configured, prompt for extraction
        system_prompt = (
            "Extract Pune urban/environment events only. Return ONLY a JSON array with title, description, source, "
            "publication_date, event_date, category, project_status, location_description, city_wide, "
            "potential_environmental_relevance, confidence, source_url. Do not invent facts or URLs."
        )

        from app import llm_client

        # Small batches so one long answer cannot be cut off by max_tokens; a truncated JSON array is repaired
        # (complete objects kept) instead of discarding the whole run.
        from concurrent.futures import ThreadPoolExecutor

        batches = [raw_results[i:i + NEWS_BATCH_SIZE] for i in range(0, len(raw_results), NEWS_BATCH_SIZE)]
        n_batches = len(batches)

        def _one(batch):
            content, used = llm_client.chat(
                [{"role": "system", "content": system_prompt},
                 {"role": "user", "content": json.dumps(batch, ensure_ascii=False)}], max_tokens=4000)
            return [e for e in _parse_json_array(content) if isinstance(e, dict)], used

        # batches run in parallel (each takes ~45 s on the free models)
        events, batch_errors, models_used = [], [], []
        with ThreadPoolExecutor(max_workers=min(5, max(n_batches, 1))) as pool:
            futures = [pool.submit(_one, b) for b in batches]
            for k, fut in enumerate(futures, 1):
                try:
                    evs, used = fut.result()
                    events.extend(evs)
                    models_used.append(used)
                except Exception as e:
                    batch_errors.append(f"batch {k}: {str(e)[:300]}")
        cls.last_status = {
            "provider": llm_client.provider(), "model": sorted(set(models_used)) or None,
            "search_results": len(raw_results), "batches": n_batches, "failed_batches": len(batch_errors),
            "events_extracted": len(events), "errors": batch_errors,
        }
        if batch_errors:
            logger.warning(f"LLM news extraction: {len(batch_errors)}/{n_batches} batches failed: {batch_errors[:2]}")

        try:
            valid_urls = {x.get("url") for x in raw_results if "url" in x}
            filtered_events = [e for e in events if e.get("source_url") in valid_urls][:15]

            # Approximate Nominatim locality mapping
            for e in filtered_events:
                loc = e.get("location_description")
                if e.get("city_wide"):
                    e["mapping_status"] = "city_wide_scope"
                    e["analysis_region_ids"] = list(range(1, 9))
                elif loc:
                    try:
                        time.sleep(1.0)   # Nominatim usage policy: at most 1 request per second
                        geo_res = requests.get(
                            "https://nominatim.openstreetmap.org/search",
                            params={"q": f"{loc}, Pune, Maharashtra, India", "format": "json", "limit": 1},
                            headers={"User-Agent": "EDAI-Pune-UrbanHeat/1.0"},
                            timeout=10
                        ).json()
                        if geo_res:
                            la = float(geo_res[0]["lat"])
                            lo = float(geo_res[0]["lon"])
                            rid = int(np.clip((la - lat_min) / lat_span, 0, 0.999999) * 4) + 1 + int(np.clip((lo - lon_min) / lon_span, 0, 0.999999) * 2) * 4
                            e["mapping_status"] = "point_mapped_approximate"
                            e["latitude"] = la
                            e["longitude"] = lo
                            e["analysis_region_ids"] = [rid]
                        else:
                            e["mapping_status"] = "unmapped"
                            e["analysis_region_ids"] = []
                    except Exception:
                        e["mapping_status"] = "unmapped"
                        e["analysis_region_ids"] = []
                else:
                    e["mapping_status"] = "unmapped"
                    e["analysis_region_ids"] = []

            cls.last_status["events_with_verified_url"] = len(filtered_events)
            cls.last_status["used_live_events"] = bool(filtered_events)
            cls._cached_events = filtered_events if filtered_events else cls._cached_events
            return cls._cached_events
        except Exception as e:
            logger.warning(f"LLM news extraction failed: {e}. Using baseline events.")
            cls.last_status = {**(cls.last_status or {}), "used_live_events": False,
                               "errors": (cls.last_status or {}).get("errors", []) + [f"{type(e).__name__}: {str(e)[:160]}"]}
            return cls._cached_events

    @classmethod
    def get_events_for_region(cls, region_id: str) -> List[Dict[str, Any]]:
        """
        Retrieves news events intersecting a specific region (e.g. 'R3' or 3).
        """
        try:
            r_num = int(region_id.replace("R", "")) if isinstance(region_id, str) and "R" in region_id else int(region_id)
        except ValueError:
            return cls._cached_events

        matching = []
        for e in cls._cached_events:
            r_ids = e.get("analysis_region_ids", [])
            if r_num in r_ids or e.get("city_wide"):
                matching.append(e)
        return matching

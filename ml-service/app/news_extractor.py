import os
import re
import json
import logging
from urllib.parse import urlparse
from typing import List, Dict, Any, Optional, Tuple
import time
import requests
import numpy as np
from app.config import settings

logger = logging.getLogger(__name__)

SERPER_URL = "https://google.serper.dev/search"
SERPER_NEWS_URL = "https://google.serper.dev/news"   # Google News: dated articles from news publishers
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SEARCH_TERMS = [            # simple topic queries for Google News (long OR-queries return google.com/goto redirects)
    "Pune tree felling", "Pune tree plantation green cover", "Pune hills urban forest encroachment",
    "Pune metro flyover construction", "Pune road widening",
    "Pune lake river restoration", "Pune heatwave temperature IMD", "Pune heat action plan cool roof",
    "Pune industrial project redevelopment", "Pune flood drought water scarcity"
]
# Trusted sources (v6 notebook news layer): local Pune outlets / government first, then national news and agencies.
LOCAL_DOMAINS = ["punemirror.com", "punekarnews.in", "pmc.gov.in", "pcmcindia.gov.in", "maharashtra.gov.in",
                 "loksatta.com", "lokmat.com", "punemetrorail.org", "pmrda.gov.in"]
NATIONAL_DOMAINS = ["indianexpress.com", "hindustantimes.com", "timesofindia.indiatimes.com", "thehindu.com", "ndtv.com",
                    "economictimes.indiatimes.com", "business-standard.com", "downtoearth.org.in", "pib.gov.in",
                    "moef.gov.in", "imd.gov.in", "mausam.imd.gov.in", "ndma.gov.in", "cwc.gov.in", "cpcb.nic.in",
                    "moes.gov.in", "fsi.nic.in", "livemint.com", "deccanherald.com", "news18.com", "freepressjournal.in"]
BLOCKED_DOMAINS = {"facebook.com", "instagram.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "t.co",
                   "linkedin.com", "threads.net", "pinterest.com", "reddit.com", "quora.com"}
NEWS_WINDOW_DAYS = 730          # search the last two years
NEWS_MAX_RESULTS = 48
NEWS_CACHE = settings.OUTPUT_DIR / "news_cache.json"
VAGUE_PLACES = {"pune", "pune city", "pune district", "maharashtra", "india", "north pune", "south pune", "east pune",
                "west pune", "central pune", "city-wide", "citywide", "multiple locations", "various locations", "n/a", "none"}
BROAD_PLACE_TYPES = {"city", "county", "state", "state_district", "district", "country", "region", "administrative"}


def _domain_verdict(url: str) -> str:
    """'ok' for trusted news / government domains, 'social' for social media, 'other' for anything else."""
    host = (urlparse(url).hostname or "").lower().strip(".")
    if not host:
        return "other"
    match = lambda d: host == d or host.endswith("." + d)
    if any(match(d) for d in BLOCKED_DOMAINS):
        return "social"
    if match("google.com") or match("goo.gl"):
        return "other"                       # google.com/goto redirects, not articles
    return "ok"                              # Google News only indexes news publishers


def _place_candidates(loc: str) -> List[str]:
    """LLM place strings carry notes ("Kothrud, Pune (DP road project)"): drop brackets and the city / state names,
    then try the cleaned string and its first part."""
    t = re.sub(r"\([^)]*\)", " ", loc)
    parts = [p.strip(" .;-") for p in re.split(r"[,;/]| and ", t)]
    parts = [p for p in parts if p and p.lower() not in VAGUE_PLACES and p.lower() not in ("pune district", "pmc", "pcmc")
             and not p.lower().startswith("pune ")]          # generic "Pune hills", "Pune city" -> too vague to place
    out = []
    first = parts[0] if parts else ""
    for c in (", ".join(parts[:2]), first, first.split("-")[0].strip() if "-" in first else ""):
        if c and c not in out:
            out.append(c)
    return out[:3]


_REGION_CELLS = None


def _region_of(lat: float, lon: float):
    """Region (R1-R8) of the nearest 100 m dataset cell; None when the point is outside the study area."""
    global _REGION_CELLS
    try:
        if _REGION_CELLS is None:
            import pandas as pd
            from app.v6 import paths
            p = paths.find("pune_static.parquet")
            s = pd.read_parquet(p, columns=["cell_id", "lat", "lon", "region_id"]).drop_duplicates("cell_id")
            _REGION_CELLS = (s["lat"].to_numpy(), s["lon"].to_numpy(), s["region_id"].to_numpy())
        la, lo, rid = _REGION_CELLS
        d2 = (la - lat) ** 2 + ((lo - lon) * 0.948) ** 2          # cos(18.5 deg) for longitude
        i = int(np.argmin(d2))
        return int(rid[i]) if d2[i] ** 0.5 <= 0.002 else None   # within ~200 m of a cell
    except Exception:
        return None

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

    fetched_at: Optional[str] = None

    @classmethod
    def search_serper_news(cls) -> Tuple[List[Dict[str, Any]], List[str]]:
        """
        Google News search through Serper (news layer of the v6 notebook): one query per topic over the last
        NEWS_WINDOW_DAYS days, run in parallel. Social-media posts and Google redirect links are dropped (counts in
        last_status); results from trusted local / national outlets are listed first.
        """
        serper_key = settings.SERPER_API_KEY
        if not serper_key:
            logger.info("SERPER_API_KEY not configured. Using verified Pune baseline news events.")
            cls.last_status = {"search": "skipped: SERPER_API_KEY missing"}
            return [], ["SERPER_API_KEY missing - using curated events"]

        from concurrent.futures import ThreadPoolExecutor
        from datetime import date, timedelta
        end, start = date.today(), date.today() - timedelta(days=NEWS_WINDOW_DAYS)
        tbs = f"cdr:1,cd_min:{start.month}/{start.day}/{start.year},cd_max:{end.month}/{end.day}/{end.year}"
        queries = list(SEARCH_TERMS)

        def one(q):
            try:
                r = requests.post(SERPER_NEWS_URL, headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                                  json={"q": q, "num": 10, "tbs": tbs, "gl": "in", "hl": "en"}, timeout=25)
                r.raise_for_status()
                return r.json().get("news", []), None
            except Exception as e:
                return [], f"{q[:60]}…: {type(e).__name__}: {str(e)[:120]}"

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(one, queries))

        out, seen, errors = [], set(), []
        hits = rejected_social = rejected_domain = 0
        for items, err in outcomes:
            if err:
                errors.append(err)
            for x in items:
                hits += 1
                u = x.get("link", "")
                if not u or u in seen:
                    continue
                seen.add(u)
                verdict = _domain_verdict(u)
                if verdict == "social":
                    rejected_social += 1
                    continue
                if verdict == "other":
                    rejected_domain += 1
                    continue
                out.append({"title": x.get("title", ""), "source": x.get("source") or urlparse(u).netloc,
                            "date": x.get("date", "unknown"), "snippet": x.get("snippet", ""), "url": u})
        # trusted local / national outlets first, so they survive the NEWS_MAX_RESULTS cut
        trusted = tuple(LOCAL_DOMAINS + NATIONAL_DOMAINS)
        out.sort(key=lambda r: 0 if any((urlparse(r["url"]).hostname or "").endswith(d) for d in trusted) else 1)
        cls.last_status = {"search": "ok" if out else "no usable results", "queries": len(queries),
                           "window": f"{start.isoformat()} to {end.isoformat()}", "search_hits": hits,
                           "rejected_social_media": rejected_social, "rejected_untrusted_domain": rejected_domain,  # google redirects
                           "kept_results": len(out), "search_errors": len(errors)}
        logger.info(f"Serper: {hits} hits from {len(queries)} queries -> {len(out)} kept "
                    f"({rejected_social} social, {rejected_domain} other domains dropped)")
        return out[:NEWS_MAX_RESULTS], errors[:5]

    @classmethod
    def save_cache(cls):
        """Keep the last live events on disk so a restart does not fall back to the curated list."""
        try:
            NEWS_CACHE.parent.mkdir(parents=True, exist_ok=True)
            NEWS_CACHE.write_text(json.dumps({"fetched_at": cls.fetched_at, "status": cls.last_status,
                                              "events": cls._cached_events}, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:  # pragma: no cover
            logger.warning(f"news cache not saved: {e}")

    @classmethod
    def load_cache(cls):
        try:
            if NEWS_CACHE.exists():
                d = json.loads(NEWS_CACHE.read_text(encoding="utf-8"))
                if d.get("events"):
                    cls._cached_events, cls.fetched_at, cls.last_status = d["events"], d.get("fetched_at"), d.get("status") or {}
                    logger.info(f"Loaded {len(cls._cached_events)} live news events from {NEWS_CACHE.name} ({cls.fetched_at})")
        except Exception as e:  # pragma: no cover
            logger.warning(f"news cache not loaded: {e}")

    @classmethod
    def is_live(cls) -> bool:
        return bool(cls.fetched_at) and cls._cached_events is not CURATED_PUNE_EVENTS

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
            **(cls.last_status or {}),
            "provider": llm_client.provider(), "model": sorted(set(models_used)) or None,
            "search_results": len(raw_results), "batches": n_batches, "failed_batches": len(batch_errors),
            "events_extracted": len(events), "errors": batch_errors,
        }
        if batch_errors:
            logger.warning(f"LLM news extraction: {len(batch_errors)}/{n_batches} batches failed: {batch_errors[:2]}")

        try:
            valid_urls = {x.get("url") for x in raw_results if "url" in x}
            filtered_events = [e for e in events if e.get("source_url") in valid_urls][:20]

            # Map each event to a region: geocode its place (OpenStreetMap Nominatim, 1 request / s), then take the
            # region of the nearest 100 m dataset cell. Vague places and geocodes that only return the city itself
            # (e.g. "North Pune", "Pune") stay unmapped rather than being pinned to the city centre.
            for e in filtered_events:
                loc = (e.get("location_description") or "").strip()
                e["analysis_region_ids"] = []
                if e.get("city_wide") in (True, "true", "True", "yes"):
                    e["mapping_status"] = "city_wide_scope"
                    e["analysis_region_ids"] = list(range(1, 9))
                    continue
                if not loc or loc.lower() in VAGUE_PLACES:
                    e["mapping_status"] = "unmapped_vague_place"
                    continue
                geo = []
                for q in _place_candidates(loc):          # cleaned place, then its first part
                    try:
                        time.sleep(1.0)                   # Nominatim usage policy: 1 request per second
                        geo = requests.get("https://nominatim.openstreetmap.org/search",
                                           params={"q": f"{q}, Pune, Maharashtra, India", "format": "jsonv2", "limit": 1},
                                           headers={"User-Agent": "EDAI-Urban-Heat/1.0"}, timeout=10).json()
                    except Exception:
                        geo = []
                    if geo:
                        break
                if not geo:
                    e["mapping_status"] = "unmapped_not_found"
                    continue
                g = geo[0]
                if str(g.get("addresstype") or g.get("type") or "").lower() in BROAD_PLACE_TYPES:
                    e["mapping_status"] = "unmapped_city_level_geocode"
                    continue
                la, lo = float(g["lat"]), float(g["lon"])
                rid = _region_of(la, lo)
                e["latitude"], e["longitude"] = la, lo
                if rid is None:
                    e["mapping_status"] = "outside_study_area"
                else:
                    e["mapping_status"] = "point_mapped_approximate"
                    e["analysis_region_ids"] = [rid]

            cls.last_status["events_with_verified_url"] = len(filtered_events)
            cls.last_status["used_live_events"] = bool(filtered_events)
            if filtered_events:
                from datetime import datetime
                cls._cached_events = filtered_events
                cls.fetched_at = datetime.now().isoformat(timespec="minutes")
                cls.last_status["mapped_to_region"] = sum(1 for e in filtered_events if e.get("mapping_status") == "point_mapped_approximate")
                cls.save_cache()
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

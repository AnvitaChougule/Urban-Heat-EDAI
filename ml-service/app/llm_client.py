"""Shared LLM call for news extraction and the reasoning phases.

Groq when GROQ_API_KEY is set; otherwise OpenRouter with a fallback chain of models (OPENROUTER_MODEL, comma-separated):
if a model is rate-limited (429), needs credit (402), is unavailable (404 / 5xx) or returns an empty answer, the next is tried.
"""
import logging
from typing import Any, Dict, List, Tuple

import requests

from app.config import settings

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
RETRYABLE = {402, 404, 408, 429, 500, 502, 503, 504}


def available() -> bool:
    return bool(settings.GROQ_API_KEY or settings.OPENROUTER_API_KEY)


def provider() -> str:
    return "groq" if settings.GROQ_API_KEY else ("openrouter" if settings.OPENROUTER_API_KEY else "none")


def openrouter_models() -> List[str]:
    return [m.strip() for m in settings.OPENROUTER_MODEL.split(",") if m.strip()]


def chat(messages: List[Dict[str, str]], max_tokens: int = 4000, temperature: float = 0.2,
         timeout: int = 120) -> Tuple[str, str]:
    """Returns (content, model_used). Raises RuntimeError listing every attempt if all models fail."""
    if settings.GROQ_API_KEY:
        targets = [(GROQ_URL, settings.GROQ_API_KEY, settings.GROQ_MODEL)]
    elif settings.OPENROUTER_API_KEY:
        targets = [(OPENROUTER_URL, settings.OPENROUTER_API_KEY, m) for m in openrouter_models()]
    else:
        raise RuntimeError("no LLM API key configured")
    attempts = []
    for url, key, model in targets:
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                              json={"model": model, "messages": messages, "max_tokens": max_tokens,
                                    "temperature": temperature}, timeout=timeout)
            if r.status_code in RETRYABLE:
                attempts.append(f"{model}: HTTP {r.status_code}")
                continue
            r.raise_for_status()
            content = (r.json()["choices"][0]["message"].get("content") or "").strip()
            if not content:
                attempts.append(f"{model}: empty answer")
                continue
            return content, model
        except requests.RequestException as e:
            attempts.append(f"{model}: {type(e).__name__}")
        except (KeyError, IndexError, ValueError) as e:
            attempts.append(f"{model}: bad response ({type(e).__name__})")
    logger.warning(f"[llm] all models failed: {attempts}")
    raise RuntimeError("all LLM models failed: " + "; ".join(attempts))

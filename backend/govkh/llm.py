"""The language-model client shared by enrichment, labelling and RAG (settings in config.LLM_*)."""
from __future__ import annotations

from functools import lru_cache

from . import config


@lru_cache(maxsize=1)
def client():
    from openai import OpenAI
    if not config.LLM_API_KEY:
        raise RuntimeError("no language-model key: set GEMINI_API_KEY (or GOVKH_LLM_API_KEY) in Project/.env")
    return OpenAI(base_url=config.LLM_BASE_URL or None, api_key=config.LLM_API_KEY)

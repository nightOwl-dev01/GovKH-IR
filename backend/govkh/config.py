"""Paths and settings. Every value can be overridden with an environment variable."""
from __future__ import annotations

import os
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent


def _load_env(path: Path) -> None:
    """KEY=VALUE lines from a git-ignored .env file; variables already set in the environment win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip().removeprefix("export ").strip(), value.strip().strip("'\""))


_load_env(PROJECT / ".env")
CRAWL_DATA = Path(os.environ.get("GOVKH_CRAWL_DATA", PROJECT / "crawler" / "data"))
DATA = Path(os.environ.get("GOVKH_DATA", BACKEND / "data"))
OCR_DIR = DATA / "ocr"
INDEX_DIR = DATA / "index"
TESSDATA = Path(os.environ.get("GOVKH_TESSDATA", DATA / "tessdata"))
EVAL_DIR = PROJECT / "evaluation"

DSN = os.environ.get("GOVKH_DSN", "postgresql://govkh@127.0.0.1:5433/govkh")

# Embedding model used for the whole index (proposal 9.1). Chosen by `python -m govkh.model_choice`.
EMBED_MODEL = os.environ.get("GOVKH_EMBED_MODEL", "google/embeddinggemma-2")  # task 2.9, evaluation/results/model_choice.md
EMBED_BATCH = int(os.environ.get("GOVKH_EMBED_BATCH", "16"))  # lower it when another job shares the 4 GB GPU
RERANK_MODEL = os.environ.get("GOVKH_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
# Devices ("cuda" | "cpu"; empty = GPU when present). On the 4 GB GTX 1650 shared with other jobs, encode queries on
# the CPU and keep the GPU for the reranker: GOVKH_EMBED_DEVICE=cpu
EMBED_DEVICE = os.environ.get("GOVKH_EMBED_DEVICE", "")
RERANK_DEVICE = os.environ.get("GOVKH_RERANK_DEVICE", "")
# Language model for enrichment, labelling and RAG, through an OpenAI-compatible API. With GEMINI_API_KEY set (in
# Project/.env) it is Gemini's OpenAI-compatible endpoint; GOVKH_LLM_BASE_URL / GOVKH_LLM_API_KEY point it elsewhere.
_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
LLM_BASE_URL = os.environ.get("GOVKH_LLM_BASE_URL", _GEMINI_URL if os.environ.get("GEMINI_API_KEY") else "")
LLM_API_KEY = os.environ.get("GOVKH_LLM_API_KEY") or (
    os.environ.get("GEMINI_API_KEY", "") if LLM_BASE_URL == _GEMINI_URL else os.environ.get("OPENAI_API_KEY", ""))
# gemini-3.1-flash-lite: answers Khmer and English with citations and refuses correctly in 1-3 s; 3.5/3.8-flash were as good
# but took 30-650 s on this key, and gemini-2.5-flash returns 404 on the OpenAI-compatible endpoint (2026-11-29 smoke test).
LLM_MODEL = os.environ.get("GOVKH_LLM_MODEL", "gemini-3.1-flash-lite" if LLM_BASE_URL == _GEMINI_URL else "gpt-4.1-mini")

# Chunking (proposal 8.5)
CHILD_TARGET_TOKENS = 400
CHILD_MAX_TOKENS = 500
PARENT_MAX_TOKENS = 1600
FIXED_TOKENS = 512
FIXED_OVERLAP = 64  # 12.5%

# OCR (proposal 8.2)
OCR_DPI = 200
OCR_MAX_PAGES = 40  # pages OCRed per scanned document; the rest is recorded as not processed

# Ranking (proposal 10.3)
RRF_K = 60
# BM25 weight in hybrid RRF per query language (dense weight 1). Tuned on the 40 dev queries (task 3.9,
# evaluation/results/fusion.md): BM25 helps Khmer queries a little and hurts English ones.
HYBRID_LEX_WEIGHT = {"km": 0.5, "en": 0.0, "mixed": 0.5}
CANDIDATES = 100
RERANK_TOP = 10  # rerank only the first-stage top 10, 256-token passages: best and cheapest on dev (evaluation/results/rerank.md)
# Status and recency boost (task 3.11), applied to the document ranking; tuned on dev, frozen before test.
BOOST_STATUS = {"in_force": 1.0, "unknown": 1.0, "amended": 0.9, "repealed": 0.7}
BOOST_RECENCY = 0.2              # up to +20% for the newest documents
BOOST_K = 3                      # rank score 1/(BOOST_K + rank): steep, so the boost only swaps near neighbours (evaluation/results/boost.md)
BOOST_YEAR_FROM, BOOST_YEAR_TO = 2000, 2026
# Time in the query (error_analysis.md cause 2): a year ("2025", "ឆ្នាំ២០២៥") or "current" ("ដែលកំពុងអនុវត្ត") reorders
# the first-stage top TIME_TOP before reranking. Tuned on the 8 dev queries with a year or "current"
# (evaluation/results/ocr_time.md). First, within a family of look-alike titles (yearly prakas, yearly notices: character
# trigram Jaccard >= TIME_FAMILY_SIM), the version from that year, or the newest, takes the family's best place.
# Then a mild rank-score factor: 1/(TIME_K + rank) x TIME_YEAR_MATCH for a matching year, x (1 + TIME_RECENCY x recency).
TIME_TOP = 30
TIME_FAMILY_SIM = 0.4
TIME_K = 10
TIME_YEAR_MATCH = 1.5            # issued that year or the year before, or the year is in the title
TIME_YEAR_MISS = 1.0             # a known year that does not match (a penalty hurt: off-topic documents of that year rose)
TIME_RECENCY = 0.5               # "current": up to x1.5 for the newest documents
TIME_STATUS = {"in_force": 1.0, "unknown": 1.0, "amended": 0.8, "repealed": 0.5}
MAX_CHUNKS_PER_DOC = 3
CONFIG_VERSION = "v1"

for d in (DATA, OCR_DIR, INDEX_DIR):
    d.mkdir(parents=True, exist_ok=True)

"""HTTP API (task 5.2). Run from Project/backend:

    ../.venv/bin/uvicorn govkh.api:app --port 8000          # docs at http://127.0.0.1:8000/docs

Endpoints: /api/health, /api/methods, /api/search, /api/documents/{source_id}, /api/feedback, /api/admin/stats,
/api/answer (cited answers, rag.py).
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import config, db, retrieval
from .retrieval import Filters, MethodUnavailable, SearchResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    # load chunk metadata, the default index and the Khmer word segmenter once, so the first user query is fast
    if os.environ.get("GOVKH_WARMUP", "1") == "1":
        retrieval.search("ពន្ធ tax", "bm25_word", k=1)
    yield


app = FastAPI(title="GovKH Search API", version=config.CONFIG_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("GOVKH_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_methods=["GET", "POST"], allow_headers=["*"])


@app.get("/api/health")
def health() -> dict:
    with db.connect() as con:
        con.execute("SELECT 1")
    return {"status": "ok", "config_version": config.CONFIG_VERSION}


@app.get("/api/methods")
def methods() -> list[dict]:
    """Every method and strategy in the contract, and whether it can run now (the UI disables the rest)."""
    out = []
    for strategy in retrieval.STRATEGIES:
        for m in retrieval.METHODS:
            try:
                retrieval.search("test", m, k=1, strategy=strategy)
                out.append({"method": m, "strategy": strategy, "available": True, "reason": ""})
            except MethodUnavailable as e:
                out.append({"method": m, "strategy": strategy, "available": False, "reason": str(e)})
    return out


@app.get("/api/search", response_model=SearchResponse)
def search(q: str = Query(..., min_length=1, max_length=500),
           method: str = "bm25_word", strategy: str = "structure", k: int = Query(10, ge=1, le=100),
           institution: list[str] | None = Query(None), doc_type: list[str] | None = Query(None),
           doc_subtype: list[str] | None = Query(None), language: list[str] | None = Query(None),
           status: list[str] | None = Query(None), year_from: int | None = None, year_to: int | None = None,
           include_press: bool = True, boost: bool = False, rerank: bool = False) -> SearchResponse:
    f = Filters(institution=institution, doc_type=doc_type, doc_subtype=doc_subtype, language=language,
                status=status, year_from=year_from, year_to=year_to, include_press=include_press)
    try:
        return retrieval.search(q, method, k, strategy, f, boost, rerank)
    except MethodUnavailable as e:
        raise HTTPException(409, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


class Related(BaseModel):
    source_id: str
    relation: str
    direction: Literal["outgoing", "incoming"]  # outgoing: this document amends X; incoming: X amends this document
    title: str
    doc_number: str
    issue_date: date | None
    status: str


class Highlight(BaseModel):
    """Where a chunk sits in the document text: [start, end) offsets into the pages joined with form feeds."""
    chunk_id: int
    start: int
    end: int
    page: int  # 1-based page where the chunk starts
    section_title: str
    article_number: str


class DocumentView(BaseModel):
    source_id: str
    title: str
    institution: str
    institution_km: str
    doc_type: str
    doc_subtype: str
    doc_number: str
    issue_date: date | None
    status: str
    language: str
    url: str
    landing_url: str
    is_press: bool
    file_type: str
    parse_status: str | None
    ocr_used: bool
    ocr_confidence: float | None
    page_count: int | None
    pages: list[str]
    related: list[Related]
    highlight: Highlight | None = None


@app.get("/api/documents/{source_id}", response_model=DocumentView)
def document(source_id: str, chunk_id: int | None = None) -> DocumentView:
    """One document with its pages and relations. With `chunk_id` (a chunk of this document, e.g. a RAG citation),
    `highlight` gives the chunk's span so the UI can scroll to it."""
    with db.connect() as con:
        s = con.execute(
            """SELECT s.*, d.extracted_text, d.parse_status, d.ocr_used, d.ocr_confidence, d.page_count
               FROM sources s LEFT JOIN documents d USING (source_id) WHERE s.source_id = %s""", (source_id,)).fetchone()
        if s is None:
            raise HTTPException(404, "unknown source_id")
        rel = con.execute(
            """SELECT r.to_source_id AS other, r.relation, 'outgoing' AS direction FROM doc_relations r
               WHERE r.from_source_id = %s AND r.relation <> 'references'
               UNION ALL
               SELECT r.from_source_id, r.relation, 'incoming' FROM doc_relations r
               WHERE r.to_source_id = %s AND r.relation <> 'references'""", (source_id, source_id)).fetchall()
        others = {r["source_id"]: r for r in con.execute(
            "SELECT source_id, title, doc_number, issue_date, status FROM sources WHERE source_id = ANY(%s)",
            ([r["other"] for r in rel],)).fetchall()} if rel else {}
    related = [Related(source_id=r["other"], relation=r["relation"], direction=r["direction"],
                       title=others[r["other"]]["title"], doc_number=others[r["other"]]["doc_number"],
                       issue_date=others[r["other"]]["issue_date"], status=others[r["other"]]["status"])
               for r in rel if r["other"] in others]
    text = s["extracted_text"] or ""
    highlight = None
    if chunk_id is not None:
        with db.connect() as con:
            c = con.execute(
                """SELECT c.text, c.section_title, c.article_number FROM chunks c JOIN documents d USING (document_id)
                   WHERE c.chunk_id = %s AND d.source_id = %s""", (chunk_id, source_id)).fetchone()
        highlight = _locate(text, c, chunk_id) if c else None
    return DocumentView(
        source_id=s["source_id"], title=s["title"], institution=s["institution"], institution_km=s["institution_km"],
        doc_type=s["doc_type"], doc_subtype=s["doc_subtype"], doc_number=s["doc_number"], issue_date=s["issue_date"],
        status=s["status"], language=s["language"], url=s["canonical_url"], landing_url=s["landing_url"],
        is_press=s["is_press"], file_type=s["file_type"], parse_status=s["parse_status"],
        ocr_used=bool(s["ocr_used"]), ocr_confidence=s["ocr_confidence"], page_count=s["page_count"],
        pages=text.split("\f"), related=related, highlight=highlight)


def _locate(text: str, c: dict, chunk_id: int) -> Highlight | None:
    """chunk.py stores text[a:b] with form feeds turned into newlines and stripped, so the chunk is found verbatim
    in the text with the same replacement (same length, so offsets carry over)."""
    i = text.replace("\f", "\n").find(c["text"])
    if i < 0:
        return None
    return Highlight(chunk_id=chunk_id, start=i, end=i + len(c["text"]), page=text.count("\f", 0, i) + 1,
                     section_title=c["section_title"], article_number=c["article_number"])


class Feedback(BaseModel):
    query: str
    method: str
    source_id: str
    relevant: bool


@app.post("/api/feedback", status_code=201)
def feedback(fb: Feedback) -> dict:
    with db.connect() as con:
        if con.execute("SELECT 1 FROM sources WHERE source_id = %s", (fb.source_id,)).fetchone() is None:
            raise HTTPException(404, "unknown source_id")
        row = con.execute(
            "INSERT INTO feedback (query_text, method, source_id, relevant) VALUES (%s, %s, %s, %s) RETURNING feedback_id",
            (fb.query[:500], fb.method, fb.source_id, fb.relevant)).fetchone()
    return {"feedback_id": row["feedback_id"]}


@app.get("/api/admin/stats")
def admin_stats() -> dict:
    from . import stats
    return stats.corpus()


class AnswerRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=500)
    method: str = "ladr_adaptive"
    rerank: bool = True
    k: int = Field(6, ge=1, le=8)


@app.post("/api/answer")
def answer(req: AnswerRequest):
    """A cited answer from the top documents (rag.py). 503 when the method or the language model is unavailable,
    502 when the language model fails."""
    from . import rag
    try:
        return rag.answer(req.q, req.method, req.k, req.rerank)
    except MethodUnavailable as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:  # no language-model key configured
        raise HTTPException(503, str(e))
    except Exception as e:  # noqa: BLE001 - the language model's API failed
        raise HTTPException(502, f"the language model did not answer: {type(e).__name__}: {str(e)[:200]}")

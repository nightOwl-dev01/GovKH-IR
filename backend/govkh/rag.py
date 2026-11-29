"""Answers with citations from official documents (proposal 10.4, tasks 3.13-3.16).

    answer(query)            -> retrieve, build a cited context, ask the language model, check the answer
    answer_no_retrieval(q)   -> the same model and question without any context (baseline for section 12.5)

The model may only use the numbered passages. Citations are parsed from the answer ("[2]"); warnings about repealed or
amended documents come from the metadata of the cited documents, so they do not depend on the model remembering them.
"""
from __future__ import annotations

import re
import time
from datetime import date

from pydantic import BaseModel, Field

from . import config, db
from .llm import client
from .retrieval import search
from .text import query_language

RAG_METHOD = "ladr_adaptive"   # best dev run with the reranker (evaluation/results/rerank.md)
RAG_DOCS = 6                   # documents in the context (proposal: 5-8)
PASSAGE_CHARS = 1800           # per passage, a window of the parent section around the matching chunk
CONTEXT_CHARS = 10000          # whole context budget

REFUSAL = {"en": "Not found in the official sources.", "km": "រកមិនឃើញក្នុងប្រភពផ្លូវការទេ។"}
NOTICE = {"en": "Information with sources, not legal advice.",
          "km": "ព័ត៌មានព្រមទាំងប្រភព មិនមែនជាការប្រឹក្សាផ្លូវច្បាប់ទេ។"}

SYSTEM = (
    "You answer questions about Cambodian government documents for citizens and officials, using ONLY the numbered "
    "passages you are given. Rules:\n"
    "1. Use only facts stated in the passages. Do not add knowledge of your own.\n"
    "2. Put the passage number in square brackets after every sentence that uses it, e.g. [2] or [1][3].\n"
    "3. Answer in the language of the question (Khmer or English), even when the passages are in the other language.\n"
    "4. If the passages do not answer the question, reply with exactly this sentence and nothing else: "
    f"'{REFUSAL['en']}' for an English question, or '{REFUSAL['km']}' for a Khmer question.\n"
    "5. If passages from different years disagree, give the most recent one first and say which year each is from.\n"
    "6. Be short and concrete: steps, documents, amounts, dates and the office responsible. At most 150 words."
)

SYSTEM_NO_RETRIEVAL = (
    "You answer questions about Cambodian government rules for citizens and officials. Answer in the language of the "
    "question (Khmer or English), short and concrete, at most 150 words. If you do not know, reply exactly "
    f"'{REFUSAL['en']}' for an English question, or '{REFUSAL['km']}' for a Khmer question."
)


class Citation(BaseModel):
    n: int
    source_id: str
    chunk_id: int | None
    title: str
    doc_number: str
    issue_date: date | None
    status: str
    institution: str
    url: str


class Answer(BaseModel):
    query: str
    language: str
    answer: str
    refused: bool
    citations: list[Citation]           # passages the answer cites, in order of first use
    context: list[Citation]             # every passage the model was given
    warnings: list[str] = Field(default_factory=list)
    notice: str
    mode: str                           # "rag" | "no_retrieval"
    method: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    retrieval_ms: float = 0.0
    generation_ms: float = 0.0


def is_garbled(text: str) -> bool:
    """Legacy-font Khmer PDFs extract as Latin noise (evaluation/results/error_analysis.md, cause 1)."""
    s = text[:3000]
    km = len(re.findall(r"[ក-៿]", s))
    latin = re.findall(r"[A-Za-z]{3,}", s)
    if km >= len(latin) or not latin:
        return False
    common = {"the", "and", "of", "to", "in", "for", "on", "with", "shall", "by", "is", "be", "or", "this", "that",
              "article", "law", "royal", "ministry", "government", "cambodia"}
    return sum(w.lower() in common for w in latin) / len(latin) < 0.08


def _window(parent: str, child: str, width: int) -> str:
    """Up to `width` characters of the parent section, centred on the matching child chunk."""
    if len(parent) <= width:
        return parent
    i = parent.find(child[:80]) if child else -1
    if i < 0:
        return parent[:width]
    start = max(0, min(i - (width - len(child)) // 2, len(parent) - width))
    return parent[start:start + width]


def build_context(query: str, method: str = RAG_METHOD, k: int = RAG_DOCS, rerank: bool = True,
                  strategy: str = "structure") -> tuple[list[Citation], list[str], float]:
    """Top-k documents -> numbered passages (parent section around the best chunk) within CONTEXT_CHARS."""
    t = time.time()
    res = search(query, method, k=k, strategy=strategy, rerank=rerank)
    cites, passages, used = [], [], 0
    with db.connect() as con:
        for r in res.results:
            row = con.execute(
                """SELECT c.text, p.text AS parent FROM chunks c LEFT JOIN chunks p ON p.chunk_id = c.parent_chunk_id
                   WHERE c.chunk_id = %s""", (r.chunk_id,)).fetchone() if r.chunk_id else None
            child = re.sub(r"\s+", " ", row["text"]).strip() if row else ""
            parent = re.sub(r"\s+", " ", row["parent"] or "").strip() if row else ""
            body = _window(parent, child, PASSAGE_CHARS) if parent else child[:PASSAGE_CHARS]
            if not body or is_garbled(body):
                body = "(The text of this document is not machine-readable; only its title is known.)"
            n = len(cites) + 1
            head = " | ".join(x for x in [r.title, r.doc_number and f"No. {r.doc_number}", r.institution,
                                         r.issue_date and r.issue_date.isoformat(),
                                         r.status != "unknown" and f"status: {r.status}"] if x)
            block = f"[{n}] {head}\n{body}"
            if used + len(block) > CONTEXT_CHARS and cites:
                break
            used += len(block)
            passages.append(block)
            cites.append(Citation(n=n, source_id=r.source_id, chunk_id=r.chunk_id, title=r.title,
                                  doc_number=r.doc_number, issue_date=r.issue_date, status=r.status,
                                  institution=r.institution, url=r.url))
    return cites, passages, (time.time() - t) * 1000


def _is_refusal(text: str) -> bool:
    flat = re.sub(r"[\s'\"`*.]+", "", text)
    return any(re.sub(r"[\s'\".]+", "", r) in flat for r in REFUSAL.values()) and len(flat) < 80


def _generate(system: str, user: str, model: str) -> tuple[str, object, float]:
    t = time.time()
    for attempt in range(4):  # the free Gemini tier answers 429 under bursts
        try:
            out = client().chat.completions.create(model=model, temperature=0, timeout=120,
                                                   messages=[{"role": "system", "content": system},
                                                             {"role": "user", "content": user}])
            return (out.choices[0].message.content or "").strip(), out.usage, (time.time() - t) * 1000
        except Exception as e:  # noqa: BLE001 - retried, then re-raised
            if attempt == 3 or "429" not in str(e):
                raise
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("unreachable")


def answer(query: str, method: str = RAG_METHOD, k: int = RAG_DOCS, rerank: bool = True,
           model: str | None = None) -> Answer:
    model = model or config.LLM_MODEL
    lang = "km" if query_language(query) == "km" else "en"
    context, passages, ret_ms = build_context(query, method, k, rerank)
    if not context:
        return Answer(query=query, language=lang, answer=REFUSAL[lang], refused=True, citations=[], context=[],
                      notice=NOTICE[lang], mode="rag", method=method, model=model, retrieval_ms=ret_ms)
    text, usage, gen_ms = _generate(SYSTEM, f"Question: {query}\n\nPassages:\n\n" + "\n\n".join(passages), model)
    refused = _is_refusal(text)
    by_n = {c.n: c for c in context}
    cited = [] if refused else [by_n[n] for n in dict.fromkeys(int(x) for x in re.findall(r"\[(\d+)\]", text))
                                if n in by_n]
    warnings = []
    for c in cited:
        if c.status in ("repealed", "amended"):
            warnings.append(
                f"[{c.n}] {c.title} is marked {c.status}; check the newer instrument." if lang == "en" else
                f"[{c.n}] {c.title} ត្រូវបាន{'លុបចោល' if c.status == 'repealed' else 'ធ្វើវិសោធនកម្ម'}។ សូមពិនិត្យលិខិតថ្មី។")
    if not refused and not cited:
        warnings.append("The answer cites no passage; treat it as unsupported." if lang == "en"
                        else "ចម្លើយមិនបានយោងប្រភពទេ សូមកុំពឹងផ្អែកលើវា។")
    return Answer(query=query, language=lang, answer=text, refused=refused, citations=cited, context=context,
                  warnings=warnings, notice=NOTICE[lang], mode="rag", method=method, model=model,
                  prompt_tokens=getattr(usage, "prompt_tokens", None),
                  completion_tokens=getattr(usage, "completion_tokens", None),
                  retrieval_ms=round(ret_ms, 1), generation_ms=round(gen_ms, 1))


def answer_no_retrieval(query: str, model: str | None = None) -> Answer:
    """Baseline (task 3.16): the same model and question, no context."""
    model = model or config.LLM_MODEL
    lang = "km" if query_language(query) == "km" else "en"
    text, usage, gen_ms = _generate(SYSTEM_NO_RETRIEVAL, f"Question: {query}", model)
    return Answer(query=query, language=lang, answer=text, refused=_is_refusal(text), citations=[], context=[],
                  notice=NOTICE[lang], mode="no_retrieval", method="none", model=model,
                  prompt_tokens=getattr(usage, "prompt_tokens", None),
                  completion_tokens=getattr(usage, "completion_tokens", None), generation_ms=round(gen_ms, 1))


# --------------------------------------------------------------------------------------------- evaluation (12.5)
# Questions the corpus cannot answer: a correct system refuses them (task 3.14 / 4.13).
UNANSWERABLE = [
    ("U01", "km", "តម្លៃសំបុត្រយន្តហោះពីភ្នំពេញទៅប៉ារីសប៉ុន្មាន?"),
    ("U02", "en", "Who won the 2022 FIFA World Cup?"),
    ("U03", "km", "តើត្រូវបង់ពន្ធប៉ុន្មានលើការលក់គ្រីបតូនៅកម្ពុជា ឆ្នាំ២០៣០?"),
    ("U04", "en", "What is the visa fee for Cambodians travelling to Japan in 2031?"),
    ("U05", "km", "ម៉ោងបើកហាងកាហ្វេ Starbucks នៅផ្សារទំនើបអ៊ីអន?"),
]
SCORING_COLUMNS = ["query_id", "mode", "language", "query", "answer", "refused", "cited",
                   "correct (0-2)", "citations_support (yes/partial/no/na)", "refusal_correct (yes/no/na)", "notes"]


def evaluate(split: str = "test", limit: int = 30, pause: float = 4.0) -> dict:
    """Answer `limit` queries of `split` plus UNANSWERABLE in both modes; save answers and a scoring sheet.
    Resumable: answers already in the output file are kept."""
    import csv
    import json
    from .runs import read_queries
    out_dir = config.EVAL_DIR / "rag"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{split}.answers.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done[(r["query_id"], r["mode"])] = r
    qs = [(q["query_id"], q["language"], q["text"]) for q in read_queries(split=split)][:limit] + UNANSWERABLE
    with path.open("a", encoding="utf-8") as f:
        for qid, _, text in qs:
            for mode in ("rag", "no_retrieval"):
                if (qid, mode) in done:
                    continue
                try:
                    a = answer(text) if mode == "rag" else answer_no_retrieval(text)
                    row = {"query_id": qid, **a.model_dump(mode="json")}
                except Exception as e:  # noqa: BLE001 - recorded and retried on the next run
                    print(f"{qid} {mode}: {type(e).__name__}: {str(e)[:120]}", flush=True)
                    continue
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                done[(qid, mode)] = row
                print(f"{qid} {mode} refused={row['refused']} cited={[c['n'] for c in row['citations']]}", flush=True)
                time.sleep(pause)  # free-tier rate limit
    sheet = out_dir / f"{split}.scoring.csv"
    with sheet.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(SCORING_COLUMNS)
        for (qid, mode), r in sorted(done.items()):
            cited = "; ".join(f"[{c['n']}] {c['title'][:80]}" for c in r["citations"])
            w.writerow([qid, mode, r["language"], r["query"], r["answer"], r["refused"], cited, "", "", "", ""])
    rag_rows = [r for (q, m), r in done.items() if m == "rag"]
    return {"answers": str(path.relative_to(config.PROJECT)), "sheet": str(sheet.relative_to(config.PROJECT)),
            "queries": len(qs), "rows": len(done),
            "rag_refused": sum(r["refused"] for r in rag_rows),
            "no_retrieval_refused": sum(r["refused"] for (q, m), r in done.items() if m == "no_retrieval"),
            "rag_uncited": sum(not r["refused"] and not r["citations"] for r in rag_rows)}

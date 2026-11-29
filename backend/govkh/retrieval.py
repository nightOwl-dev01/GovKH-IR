"""Search entry point shared by the API and the evaluation scripts (proposal 10; TEAM_TODO section 0).

    search(query, method, k, strategy, filters, boost, rerank) -> SearchResponse

Methods: boolean | tfidf | bm25_nosplit | bm25_word | bm25_trigram | dense | hybrid | ladr | ladr_adaptive.
`ladr*` = Lexically-Accelerated Dense Retrieval (ladr.py): dense scores for BM25 seeds and their graph neighbours only.
Pipeline (proposal 10.2-10.3): normalise and detect the query language, detect exact document references,
retrieve chunk candidates, apply metadata filters, group by document (at most MAX_CHUNKS_PER_DOC chunks each),
and return the top k documents. Exact reference matches are placed first.

`dense` and `hybrid` need embeddings (`python -m govkh embed`); until then they raise MethodUnavailable.
A year or "current" in the query reorders the first-stage top TIME_TOP (_time_order). `rerank` then reorders the top
RERANK_TOP documents with a cross-encoder (rerank.py); `boost` moves repealed and amended documents down and recent
ones up (_boost, weights in config).
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field

from . import config, db, lexical
from .text import normalize, query_language, tokenize

LEXICAL_METHODS = ("boolean", "tfidf", "bm25_nosplit", "bm25_word", "bm25_trigram")
METHODS = LEXICAL_METHODS + ("dense", "hybrid", "ladr", "ladr_adaptive")
STRATEGIES = ("structure", "fixed")
HYBRID_LEXICAL = "bm25_word"  # which BM25 variant feeds RRF; to be chosen from the E1 dev results (task 3.9)


class MethodUnavailable(RuntimeError):
    """The method exists in the contract but its index or tuning is not built yet."""


# --------------------------------------------------------------------------------------------- contract
class Filters(BaseModel):
    institution: list[str] | None = None
    doc_type: list[str] | None = None
    doc_subtype: list[str] | None = None
    language: list[str] | None = None
    status: list[str] | None = None
    year_from: int | None = None
    year_to: int | None = None
    include_press: bool = True


class ChunkHit(BaseModel):
    chunk_id: int
    score: float
    excerpt: str
    page_number: int | None = None
    section_title: str = ""
    article_number: str = ""


class Result(BaseModel):
    rank: int
    source_id: str
    chunk_id: int | None  # best chunk; None for a document found only by exact reference
    score: float
    title: str
    excerpt: str
    institution: str
    doc_type: str
    doc_subtype: str
    doc_number: str
    issue_date: date | None
    status: str
    url: str
    language: str
    page_number: int | None
    is_press: bool
    exact_match: bool = False
    chunks: list[ChunkHit] = Field(default_factory=list)


class QueryInfo(BaseModel):
    text: str
    language: str
    references: list[str]


class SearchResponse(BaseModel):
    query: QueryInfo
    method: str
    strategy: str
    k: int
    results: list[Result]
    total_candidates: int
    latency_ms: float
    config_version: str


# ---------------------------------------------------------------------------------- chunk metadata cache
@dataclass
class _Meta:
    """Per-chunk and per-source metadata aligned with a lexical index's row order, for masks and grouping."""
    chunk_ids: np.ndarray        # row -> chunk_id
    src_of_row: np.ndarray       # row -> position in source_ids
    source_ids: list[str]
    institution: np.ndarray
    doc_type: np.ndarray
    doc_subtype: np.ndarray
    language: np.ndarray
    status: np.ndarray
    year: np.ndarray             # 0 when unknown
    title: np.ndarray
    title_year: np.ndarray       # first year written in the title, 0 when none
    is_press: np.ndarray
    is_dup: np.ndarray           # a second copy of an instrument hosted elsewhere (sources.dup_of); never returned


@lru_cache(maxsize=2)
def _meta(strategy: str) -> _Meta:
    idx = lexical.get(strategy)
    chunk_ids = idx.chunk_ids
    with db.connect() as con:
        rows = con.execute(
            """SELECT c.chunk_id, s.source_id FROM chunks c JOIN documents d USING (document_id)
               JOIN sources s USING (source_id) WHERE c.chunking_strategy = %s AND NOT c.is_parent""",
            (strategy,)).fetchall()
        srcs = con.execute(
            """SELECT source_id, institution, doc_type, doc_subtype, language, status, title,
                      COALESCE(EXTRACT(YEAR FROM issue_date)::int, 0) AS year, is_press,
                      dup_of IS NOT NULL AS is_dup FROM sources""").fetchall()
    pos = {r["source_id"]: i for i, r in enumerate(srcs)}
    chunk_to_src = {r["chunk_id"]: pos[r["source_id"]] for r in rows}
    # chunks deleted since the index was built map to -1 and are never returned
    src_of_row = np.fromiter((chunk_to_src.get(int(c), -1) for c in chunk_ids), dtype=np.int32, count=len(chunk_ids))

    def col(name, dtype=object):
        return np.asarray([r[name] for r in srcs], dtype=dtype)

    return _Meta(chunk_ids, src_of_row, [r["source_id"] for r in srcs], col("institution"), col("doc_type"),
                 col("doc_subtype"), col("language"), col("status"), col("year", np.int32), col("title"),
                 np.asarray([(query_time(r["title"] or "")[0] or [0])[0] for r in srcs], dtype=np.int32), col("is_press", bool),
                 col("is_dup", bool))


def _mask(meta: _Meta, f: Filters | None) -> np.ndarray | None:
    """A 0/1 float mask over index rows, or None when nothing is filtered (rows of deleted chunks are always 0)."""
    valid = meta.src_of_row >= 0
    valid[valid] = ~meta.is_dup[meta.src_of_row[valid]]
    if f is None or f == Filters():
        return None if valid.all() else valid.astype(np.float32)
    keep = np.ones(len(meta.source_ids), dtype=bool)
    for field in ("institution", "doc_type", "doc_subtype", "language", "status"):
        values = getattr(f, field)
        if values:
            keep &= np.isin(getattr(meta, field), values)
    if f.year_from is not None:
        keep &= meta.year >= f.year_from
    if f.year_to is not None:
        keep &= (meta.year <= f.year_to) & (meta.year > 0)
    if not f.include_press:
        keep &= ~meta.is_press
    row_keep = np.zeros(len(meta.src_of_row), dtype=bool)
    row_keep[valid] = keep[meta.src_of_row[valid]]
    return row_keep.astype(np.float32)


# -------------------------------------------------------------------------------------- query processing
_KM_DIGITS = str.maketrans("០១២៣៤៥៦៧៨៩", "0123456789")
# Instrument words, mapped to sources.doc_subtype; they disambiguate a bare number ("Sub-decree 205").
_TYPE_WORDS = {
    "sub-decree": "sub_decree", "subdecree": "sub_decree", "sub decree": "sub_decree", "អនុក្រឹត្យ": "sub_decree",
    "royal decree": "royal_decree", "ព្រះរាជក្រឹត្យ": "royal_decree", "prakas": "prakas", "ប្រកាស": "prakas",
    "law": "law", "ច្បាប់": "law", "decision": "decision", "សេចក្តីសម្រេច": "decision",
    "circular": "circular", "សារាចរ": "circular", "instruction": "instruction", "សេចក្តីណែនាំ": "instruction",
    "notification": "notification", "សេចក្តីជូនដំណឹង": "notification",
}
# សេចក្ដី is written with ដ or ត under the coeng; accept both
_TYPE_WORDS |= {w.replace("ក្តី", "ក្ដី"): s for w, s in _TYPE_WORDS.items() if "ក្តី" in w}
_TYPE_ALT = "|".join(sorted((re.escape(w) for w in _TYPE_WORDS), key=len, reverse=True))
_SUFFIX = r"([ក-៓A-Za-z]+(?:\.[ក-៓A-Za-z]+)+)"  # dotted issuer code: អនក្រ.បក, ប្រ.ក, សហវ.ប្រក
# "នស/រកម/1215/015", "389/19"
_REF_SLASHED = re.compile(r"[0-9A-Za-zក-៓]+(?:/[0-9A-Za-zក-៓.]+)+")
# "Sub-decree No. 205", "អនុក្រឹត្យលេខ ១៨៧ អនក្រ.បក", "Prakas 6375"
_REF_TYPED = re.compile(rf"({_TYPE_ALT})\s*(?:no\.?|number|លេខ)?\s*[:៖]?\s*(\d+)(?:\s+{_SUFFIX})?", re.I)
# "No. 187", "លេខ ១៨៧", optionally followed by an issuer code
_REF_NUMBERED = re.compile(rf"(?:\bno\.?|លេខ)\s*[:៖]?\s*(\d+)(?:\s+{_SUFFIX})?", re.I)
# "187 អនក្រ.បក"
_REF_SUFFIXED = re.compile(rf"\b(\d+)\s+{_SUFFIX}")


@dataclass(frozen=True)
class _Ref:
    number: str          # "187", or a whole slashed number "នស/រកម/1215/015"
    suffix: str = ""     # issuer code without dots
    subtype: str = ""    # doc_subtype implied by an instrument word

    def __str__(self) -> str:
        return " ".join(p for p in (self.number, self.suffix) if p)


def _parse_refs(query: str) -> list[_Ref]:
    q = normalize(query).translate(_KM_DIGITS)
    refs: list[_Ref] = []
    for m in _REF_SLASHED.finditer(q):
        if re.search(r"\d", m.group(0)):
            refs.append(_Ref(m.group(0)))
    slashed = {r.number for r in refs}
    for m in _REF_TYPED.finditer(q):
        refs.append(_Ref(m.group(2), (m.group(3) or "").replace(".", ""), _TYPE_WORDS[m.group(1).lower()]))
    for rx in (_REF_SUFFIXED, _REF_NUMBERED):
        for m in rx.finditer(q):
            refs.append(_Ref(m.group(1), (m.group(2) or "").replace(".", "")))
    # drop a number already covered by a slashed reference ("389" inside "389/19") or by a typed one
    out: dict[tuple, _Ref] = {}
    for r in refs:
        if "/" not in r.number and any(s.split("/")[0] == r.number for s in slashed):
            continue
        key = (r.number, r.suffix)
        if key not in out or (r.subtype and not out[key].subtype):
            out[key] = r
    if any(r.suffix for r in out.values()):  # "187" alone is redundant next to "187 អនក្របក"
        out = {k: r for k, r in out.items() if r.suffix or not any(o.number == r.number and o.suffix for o in out.values())}
    return list(out.values())


def references(query: str) -> list[str]:
    """Document references in a query, in display form ('187 អនក្របក', '6375', 'នស/រកម/1215/015')."""
    return [str(r) for r in _parse_refs(query)]


def _exact_sources(refs: list[_Ref], f: Filters | None) -> list[str]:
    """Sources whose doc_number matches a reference. Issuer codes are compared without dots ("ប្រក" = "ប្រ.ក");
    a bare number counts only when it is unambiguous, or when an instrument word narrows it to one subtype."""
    if not refs:
        return []
    found: list[str] = []
    with db.connect() as con:
        for ref in refs:
            if "/" in ref.number:  # stored as the slashed number, possibly followed by an issuer code
                rows = con.execute(
                    """SELECT source_id FROM sources WHERE (doc_number = %s OR doc_number LIKE %s || ' %%') AND dup_of IS NULL
                       ORDER BY (doc_number = %s) DESC, issue_date DESC NULLS LAST LIMIT 5""",
                    (ref.number, ref.number, ref.number)).fetchall()
            else:
                rows = con.execute(
                    """SELECT source_id FROM sources WHERE dup_of IS NULL AND split_part(doc_number, ' ', 1) = %s
                       AND (%s = '' OR replace(doc_number, '.', '') LIKE '%%' || %s || '%%')
                       AND (%s = '' OR doc_subtype = %s)
                       ORDER BY (replace(doc_number, '.', '') = %s) DESC, issue_date DESC NULLS LAST LIMIT 5""",
                    (ref.number, ref.suffix, ref.suffix, ref.subtype, ref.subtype, str(ref))).fetchall()
                if not ref.suffix and len(rows) > 3:  # a bare number shared by many documents is not a reference
                    rows = []
            found.extend(r["source_id"] for r in rows)
    found = list(dict.fromkeys(found))
    if f is not None and found:
        meta_ok = _sources_passing(found, f)
        found = [s for s in found if s in meta_ok]
    return found


def _sources_passing(source_ids: list[str], f: Filters) -> set[str]:
    sql, args = ["SELECT source_id FROM sources WHERE source_id = ANY(%s)"], [source_ids]
    for field in ("institution", "doc_type", "doc_subtype", "language", "status"):
        if getattr(f, field):
            sql.append(f"AND {field} = ANY(%s)")
            args.append(getattr(f, field))
    if f.year_from is not None:
        sql.append("AND EXTRACT(YEAR FROM issue_date) >= %s")
        args.append(f.year_from)
    if f.year_to is not None:
        sql.append("AND EXTRACT(YEAR FROM issue_date) <= %s")
        args.append(f.year_to)
    if not f.include_press:
        sql.append("AND NOT is_press")
    with db.connect() as con:
        return {r["source_id"] for r in con.execute(" ".join(sql), args).fetchall()}


# ------------------------------------------------------------------------------------------- retrieval
def _lexical(method: str, query: str, strategy: str, n: int, mask):
    idx = lexical.get(strategy)
    if method == "boolean":
        return idx.boolean(query, n, mask=mask)
    if method == "tfidf":
        return idx.tfidf(query, n, mask=mask)
    mode = method.removeprefix("bm25_")
    if mode not in idx.meta.get("modes", {}):
        raise MethodUnavailable(f"{method} is not indexed for the '{strategy}' strategy")
    return idx.bm25(query, mode, n, mask=mask)


@lru_cache(maxsize=2)
def _dense_alignment(strategy: str) -> np.ndarray:
    """dense row -> lexical row (-1 when the chunk is not in the lexical index), so both share one row space."""
    from . import dense
    row_of = {int(c): i for i, c in enumerate(lexical.get(strategy).chunk_ids)}
    return np.fromiter((row_of.get(int(c), -1) for c in dense.get(strategy).chunk_ids), dtype=np.int64)


def _dense(query: str, strategy: str, n: int, mask):
    from . import dense
    try:
        d = dense.get(strategy)
    except FileNotFoundError as e:
        raise MethodUnavailable(f"no embeddings for the '{strategy}' strategy yet (run `python -m govkh embed`)") from e
    lex_row = _dense_alignment(strategy)
    dmask = None
    if mask is not None:  # the mask is in lexical row order; translate it to dense row order
        dmask = np.where(lex_row >= 0, mask[np.clip(lex_row, 0, None)], 0).astype(np.float32)
    ids, scores = d.search(query, n, mask=dmask)
    rows = lex_row[ids]
    ok = rows >= 0
    return rows[ok], np.asarray(scores, dtype=np.float32)[ok]


@lru_cache(maxsize=2)
def _dense_of_lexical(strategy: str) -> np.ndarray:
    """lexical row -> dense row (-1 when the chunk has no vector)."""
    lex_row = _dense_alignment(strategy)
    out = np.full(len(lexical.get(strategy).chunk_ids), -1, dtype=np.int64)
    out[lex_row[lex_row >= 0]] = np.nonzero(lex_row >= 0)[0]
    return out


def _ladr(query: str, strategy: str, n: int, mask, adaptive: bool):
    from . import dense, ladr
    try:
        d, _ = dense.get(strategy), ladr.graph(strategy)
    except FileNotFoundError as e:
        raise MethodUnavailable(str(e)) from e
    lex_row = _dense_alignment(strategy)
    dmask = None
    if mask is not None:
        dmask = np.where(lex_row >= 0, mask[np.clip(lex_row, 0, None)], 0).astype(np.float32)
    seeds, _ = _lexical(ladr.SEED_METHOD, query, strategy, ladr.SEEDS, mask)
    seeds = _dense_of_lexical(strategy)[seeds]
    qvec = dense.encode([query], d.name, query=True)[0]
    ids, scores = ladr.search(qvec, seeds[seeds >= 0], strategy, n, adaptive=adaptive, dmask=dmask)
    rows = lex_row[ids]
    ok = rows >= 0
    return rows[ok], np.asarray(scores, dtype=np.float32)[ok]


def rrf(*ranked: np.ndarray, k: int = config.RRF_K, weights: tuple[float, ...] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(Weighted) Reciprocal Rank Fusion: each row scores sum(w / (k + rank)) over the lists it appears in (rank from 1)."""
    acc: dict[int, float] = {}
    for rows, w in zip(ranked, weights or (1.0,) * len(ranked)):
        for rank, r in enumerate(rows, 1):
            acc[int(r)] = acc.get(int(r), 0.0) + w / (k + rank)
    order = sorted(acc, key=acc.get, reverse=True)
    return np.asarray(order, dtype=np.int64), np.asarray([acc[r] for r in order], dtype=np.float32)


def _candidates(method: str, query: str, strategy: str, n: int, mask):
    if method in LEXICAL_METHODS:
        return _lexical(method, query, strategy, n, mask)
    if method == "dense":
        return _dense(query, strategy, n, mask)
    if method == "hybrid":
        den, _ = _dense(query, strategy, config.CANDIDATES, mask)
        w = config.HYBRID_LEX_WEIGHT.get(query_language(query), 1.0)
        if w <= 0:  # English queries: BM25 over a mostly Khmer corpus only adds noise (E1 dev)
            return rrf(den)
        lex, _ = _lexical(HYBRID_LEXICAL, query, strategy, config.CANDIDATES, mask)
        return rrf(lex, den, weights=(w, 1.0))
    if method in ("ladr", "ladr_adaptive"):
        return _ladr(query, strategy, n, mask, adaptive=method == "ladr_adaptive")
    raise ValueError(f"unknown method {method!r}; choose from {', '.join(METHODS)}")


@lru_cache(maxsize=2)
def _src_pos(strategy: str) -> dict[str, int]:
    return {sid: i for i, sid in enumerate(_meta(strategy).source_ids)}


def _boost(order: list[str], meta: _Meta, keep_first: int = 0, strategy: str = "structure") -> list[str]:
    """Status and recency boost (task 3.11): rank score 1/(k + rank) times a status factor and a recency factor.
    Repealed and amended documents move down, recent ones up. Exact reference matches stay first."""
    pos = _src_pos(strategy)
    head, rest = order[:keep_first], order[keep_first:]
    span = max(config.BOOST_YEAR_TO - config.BOOST_YEAR_FROM, 1)

    def score(item):
        rank, sid = item
        i = pos.get(sid)
        status = meta.status[i] if i is not None else "unknown"
        year = int(meta.year[i]) if i is not None else 0
        recency = min(max((year - config.BOOST_YEAR_FROM) / span, 0.0), 1.0) if year else 0.0
        return (1.0 / (config.BOOST_K + rank)) * config.BOOST_STATUS.get(status, 1.0) * (1 + config.BOOST_RECENCY * recency)

    return head + [sid for _, sid in sorted(enumerate(rest, 1), key=score, reverse=True)]


# -- time in the query ---------------------------------------------------------------------------------
_YEAR = re.compile(r"(?<!\d)(19[5-9]\d|20[0-4]\d|25[0-9]\d)(?!\d)")
# "current", "latest", "in force"; not "new" alone ("New Year", "new model passport")
_CURRENT = re.compile(r"\b(current(ly)?|latest|most recent|in force|in effect|now|today|up[- ]to[- ]date)\b|"
                      r"ថ្មីបំផុត|ចុងក្រោយ|បច្ចុប្បន្ន|កំពុងអនុវត្ត|កំពុងប្រើ|ជាធរមាន|នាពេលនេះ", re.I)


def query_time(text: str) -> tuple[list[int], bool]:
    """Years named in a text (Buddhist-era years converted) and whether it asks for the current version."""
    q = normalize(text).translate(_KM_DIGITS)
    years = []
    for m in _YEAR.finditer(q):
        if re.search(r"(No\.?|N°|លេខ|/)\s*$", q[max(0, m.start() - 6):m.start()], re.I) or q[m.end():m.end() + 1] == "/":
            continue  # a document number ("No. 2019", "លេខ ២០១៩/...")
        y = int(m.group(1))
        y = y - 543 if y >= 2500 else y  # ព.ស. 2568 -> 2025
        if 1950 <= y <= 2049 and y not in years:
            years.append(y)
    return years, bool(_CURRENT.search(q))


def _title_shape(title: str) -> set[str]:
    """Character trigrams of a title without numbers, years and punctuation: yearly versions share a shape."""
    t = re.sub(r"[0-9០-៩]+|no\.?|លេខ|ឆ្នាំ|[^\w]+", " ", (title or "").lower())
    t = re.sub(r"\s+", "", t)
    return {t[i:i + 3] for i in range(len(t) - 2)}


def _time_order(order: list[str], meta: _Meta, years: list[int], current: bool, keep_first: int = 0,
                strategy: str = "structure") -> list[str]:
    """Reorder the first TIME_TOP documents for a query with a year or "current"; the rest keep their places."""
    if not years and not current:
        return order
    pos = _src_pos(strategy)
    head, mid, tail = order[:keep_first], order[keep_first:config.TIME_TOP], order[config.TIME_TOP:]
    span = max(config.BOOST_YEAR_TO - config.BOOST_YEAR_FROM, 1)
    wanted = set(years) | {y - 1 for y in years}  # the wage "for 2027" is set by a prakas of 2026

    def info(sid):
        i = pos.get(sid)
        return (0, 0, "unknown", "") if i is None else \
            (int(meta.year[i]), int(meta.title_year[i]), meta.status[i], meta.title[i] or "")

    def matches(y, ty):
        return y in wanted or ty in years

    # 1. within a family of look-alike titles, the asked-for version takes the family's best place
    shapes = [_title_shape(info(s)[3]) for s in mid]
    family = list(range(len(mid)))
    for i in range(len(mid)):
        for j in range(i):
            if family[j] == j and shapes[i] and shapes[j] and \
                    len(shapes[i] & shapes[j]) / len(shapes[i] | shapes[j]) >= config.TIME_FAMILY_SIM:
                family[i] = j
                break

    def preference(sid):
        y, ty, st, _ = info(sid)
        if years:
            return 0 if matches(y, ty) else 1
        return (st == "repealed", -(max(y, ty - 1) if (y or ty) else 0))  # newest first, repealed last

    out = list(mid)
    for f in set(family):
        slots = [i for i in range(len(mid)) if family[i] == f]
        if len(slots) > 1:
            for i, sid in zip(slots, sorted((mid[i] for i in slots), key=lambda s: (preference(s), mid.index(s)))):
                out[i] = sid

    # 2. a mild rank-score factor for the year or recency
    def score(item):
        rank, sid = item
        y, ty, st, _ = info(sid)
        f = 1.0
        if years:
            f *= config.TIME_YEAR_MATCH if matches(y, ty) else (config.TIME_YEAR_MISS if (y or ty) else 1.0)
        if current:
            f *= config.TIME_STATUS.get(st, 1.0)
            f *= 1 + config.TIME_RECENCY * (min(max((y - config.BOOST_YEAR_FROM) / span, 0.0), 1.0) if y else 0.0)
        return f / (config.TIME_K + rank)

    return head + [sid for _, sid in sorted(enumerate(out, 1), key=score, reverse=True)] + tail


def _excerpt(text: str, query: str, width: int = 280) -> str:
    """A window of the chunk text around the first query term found, else its start."""
    flat = re.sub(r"\s+", " ", text).strip()
    low = flat.lower()
    for tok in sorted(set(tokenize(query, "word")), key=len, reverse=True):
        if len(tok) < 2:
            continue
        i = low.find(tok)
        if i >= 0:
            start = max(0, i - width // 3)
            return ("…" if start else "") + flat[start:start + width] + ("…" if start + width < len(flat) else "")
    return flat[:width] + ("…" if len(flat) > width else "")


def search(query: str, method: str = "bm25_word", k: int = 10, strategy: str = "structure",
           filters: Filters | dict | None = None, boost: bool = False, rerank: bool = False,
           time_aware: bool = True) -> SearchResponse:
    t0 = time.perf_counter()
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose from {', '.join(METHODS)}")
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; choose from {', '.join(STRATEGIES)}")
    f = Filters(**filters) if isinstance(filters, dict) else filters
    k = max(1, min(k, 100))
    meta = _meta(strategy)
    mask = _mask(meta, f)
    parsed = _parse_refs(query)
    refs = [str(r) for r in parsed]
    exact = _exact_sources(parsed, f)

    # enough chunk candidates to fill k documents after grouping (several chunks often come from one document)
    n = max(config.CANDIDATES, k * 10)
    rows, scores = _candidates(method, query, strategy, n, mask)

    # group by document in rank order; at most MAX_CHUNKS_PER_DOC chunks each
    groups: dict[int, list[tuple[int, float]]] = {}
    for r, s in zip(rows.tolist(), scores.tolist()):
        src = int(meta.src_of_row[r])
        if src < 0:
            continue
        g = groups.setdefault(src, [])
        if len(g) < config.MAX_CHUNKS_PER_DOC:
            g.append((r, s))
    ranked_src = [meta.source_ids[s] for s in groups]
    by_src = {meta.source_ids[s]: g for s, g in groups.items()}
    order = list(dict.fromkeys(exact + ranked_src))
    if time_aware:
        order = _time_order(order, meta, *query_time(query), keep_first=len(exact), strategy=strategy)
    if rerank:  # cross-encoder over (query, best chunk) of the top RERANK_TOP documents; exact matches stay first
        from . import rerank as rr
        best = {sid: int(meta.chunk_ids[g[0][0]]) for sid, g in by_src.items()}
        order = rr.rerank(query, order, best, keep_first=len(exact))
    if boost:
        order = _boost(order, meta, keep_first=len(exact), strategy=strategy)
    order = order[:k]

    results = _materialise(order, by_src, set(exact), meta, query)
    return SearchResponse(
        query=QueryInfo(text=query, language=query_language(query), references=refs),
        method=method, strategy=strategy, k=k, results=results, total_candidates=len(groups),
        latency_ms=round((time.perf_counter() - t0) * 1000, 1), config_version=config.CONFIG_VERSION)


def _materialise(order: list[str], by_src: dict, exact: set[str], meta: _Meta, query: str) -> list[Result]:
    if not order:
        return []
    chunk_rows = [r for s in order for r, _ in by_src.get(s, [])]
    chunk_ids = [int(meta.chunk_ids[r]) for r in chunk_rows]
    with db.connect() as con:
        srcs = {r["source_id"]: r for r in con.execute(
            """SELECT source_id, title, institution, doc_type, doc_subtype, doc_number, issue_date, status,
                      canonical_url, language, is_press FROM sources WHERE source_id = ANY(%s)""", (order,)).fetchall()}
        chunks = {r["chunk_id"]: r for r in con.execute(
            """SELECT chunk_id, text, page_number, section_title, article_number FROM chunks
               WHERE chunk_id = ANY(%s)""", (chunk_ids,)).fetchall()} if chunk_ids else {}
        first_chunk = {}
        missing = [s for s in order if s not in by_src]
        if missing:  # exact matches found by number only: show their first chunk
            first_chunk = {r["source_id"]: r for r in con.execute(
                """SELECT DISTINCT ON (d.source_id) d.source_id, c.chunk_id, c.text, c.page_number, c.section_title,
                          c.article_number FROM documents d JOIN chunks c USING (document_id)
                   WHERE d.source_id = ANY(%s) AND NOT c.is_parent ORDER BY d.source_id, c.chunk_index""",
                (missing,)).fetchall()}
    out: list[Result] = []
    for rank, sid in enumerate(order, 1):
        s = srcs.get(sid)
        if s is None:
            continue
        hits = []
        for r, score in by_src.get(sid, []):
            c = chunks.get(int(meta.chunk_ids[r]))
            if c:
                hits.append(ChunkHit(chunk_id=c["chunk_id"], score=round(score, 4), excerpt=_excerpt(c["text"], query),
                                     page_number=c["page_number"], section_title=c["section_title"],
                                     article_number=c["article_number"]))
        if not hits and sid in first_chunk:
            c = first_chunk[sid]
            hits.append(ChunkHit(chunk_id=c["chunk_id"], score=0.0, excerpt=_excerpt(c["text"], query),
                                 page_number=c["page_number"], section_title=c["section_title"],
                                 article_number=c["article_number"]))
        best = hits[0] if hits else None
        out.append(Result(
            rank=rank, source_id=sid, chunk_id=best.chunk_id if best else None,
            score=best.score if best else 0.0,
            title=s["title"], excerpt=best.excerpt if best else "", institution=s["institution"],
            doc_type=s["doc_type"], doc_subtype=s["doc_subtype"], doc_number=s["doc_number"],
            issue_date=s["issue_date"], status=s["status"], url=s["canonical_url"], language=s["language"],
            page_number=best.page_number if best else None, is_press=s["is_press"],
            exact_match=sid in exact, chunks=hits))
    for i, r in enumerate(out, 1):  # renumber in case a source vanished between queries
        r.rank = i
    return out

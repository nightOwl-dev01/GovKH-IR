"""Evaluation pipeline (TEAM_TODO 4.5, 4.6, 4.9, 4.10): pools -> model labels -> qrels -> metric tables.

    python -m govkh pool    --snapshot working            # runs/<snapshot>/*.trec -> pools/<snapshot>.jsonl
    python -m govkh label   --snapshot working [--limit N] # model pre-labels -> relevance_judgments + labels/<snapshot>.model.jsonl
    python -m govkh qrels   --snapshot working            # -> qrels/<snapshot>.qrels (human label wins over model)
    python -m govkh metrics --snapshot working            # -> results/<snapshot>.md (overall, per type, per language, t-test)

Everything is document level (source_id). Labelling is incremental: pairs that already have a model label are skipped,
so pooling new runs (dense, hybrid) and relabelling only costs the new pairs.
"""
from __future__ import annotations

import csv
import json
import re
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, db
from .runs import QUERIES_FILE, read_queries
from .text import tokenize

POOL_DEPTH = 20
# USD per 1M tokens (input, cached input, output); used for the cost log only.
PRICES = {"gpt-4.1-mini": (0.40, 0.10, 1.60), "gpt-4.1": (2.00, 0.50, 8.00), "gpt-4.1-nano": (0.10, 0.025, 0.40)}


def _dir(name: str) -> Path:
    d = config.EVAL_DIR / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_run(path: Path) -> dict[str, list[str]]:
    """TREC run -> {query_id: [source_id in rank order]}."""
    out: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        p = line.split()
        if len(p) >= 6:
            out[p[0]].append((int(p[3]), p[2]))
    return {q: [s for _, s in sorted(v)] for q, v in out.items()}


def run_files(snapshot: str) -> list[Path]:
    return sorted((config.EVAL_DIR / "runs" / snapshot).glob("*.trec"))


# --------------------------------------------------------------------------------------------- 4.5 pooling
def pool(snapshot: str = "working", depth: int = POOL_DEPTH, split: str | None = None) -> dict:
    qs = {q["query_id"]: q for q in read_queries(QUERIES_FILE, split)}
    found: dict[str, dict[str, list[str]]] = {q: defaultdict(list) for q in qs}
    files = run_files(snapshot)
    for f in files:
        name = f.stem
        for qid, docs in read_run(f).items():
            if qid in found:
                for s in docs[:depth]:
                    found[qid][s].append(name)
    for qid, q in qs.items():  # the seed document is always judged
        if q.get("seed_source_id"):
            found[qid][q["seed_source_id"]].append("seed")
    out = _dir("pools") / f"{snapshot}.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for qid in qs:
            fh.write(json.dumps({"query_id": qid, "size": len(found[qid]), "docs": dict(found[qid])},
                                ensure_ascii=False) + "\n")
    sizes = [len(v) for v in found.values()]
    return {"file": str(out.relative_to(config.PROJECT)), "runs": [f.stem for f in files], "depth": depth,
            "queries": len(qs), "pairs": sum(sizes), "min": min(sizes, default=0), "max": max(sizes, default=0),
            "mean": round(sum(sizes) / max(len(sizes), 1), 1)}


def read_pool(snapshot: str) -> dict[str, list[str]]:
    p = config.EVAL_DIR / "pools" / f"{snapshot}.jsonl"
    return {(r := json.loads(l))["query_id"]: list(r["docs"]) for l in p.read_text(encoding="utf-8").splitlines() if l}


# --------------------------------------------------------------------------------------------- 4.6 model labels
SYSTEM = """You are a relevance assessor for GovKH Search, a search engine over official Cambodian government documents
(Khmer and English). Grade how well ONE document answers ONE query, using this rubric.

Question to ask: would this document help a citizen or official answer this query from an official source?
Judge the whole document from the metadata and excerpts given. Language does not matter: a Khmer document can be
fully relevant to an English query and the reverse.

Grades:
3 Highly relevant: answers the query directly and authoritatively (the instrument, form, notice or procedure itself).
2 Relevant: a substantial part of the answer, or the right instrument but an amendment, annex or implementing text
  that has to be read with another.
1 Partially relevant: on the topic and mentions the answer only in passing, or points the reader to the right
  document without answering. News about the topic usually lands here.
0 Not relevant: a different topic, or the query words appear without bearing on the question. Unreadable OCR text is 0.

Status matters only for query type current_version: a repealed or superseded document is at most 1 when a newer one
exists. For every other type ignore whether the document is in force. Press releases are judged like any document.
When torn between two grades, choose the lower one.

Examples:
- "នីតិវិធីស្នើសុំអត្តសញ្ញាណប័ណ្ណសញ្ជាតិខ្មែរ" / Prakas 6375 on procedures for applying for the Khmer ID card -> 3
- same query / Prakas 65 amending one clause of Prakas 6375 -> 2
- same query / news: police post runs an ID card drive in Prek Pnov -> 1
- same query / Prakas on vehicle registration procedures -> 0
- "What is the current minimum wage for garment workers?" / 2019 minimum wage Prakas, superseded -> 1

Reply with JSON only: {"grade": 0-3, "reason": "<one short English sentence>"}"""


def _best_chunks(con, source_id: str, query: str, n: int = 3, width: int = 900) -> tuple[dict, str, list[str]]:
    src = con.execute(
        """SELECT s.title, s.doc_number, s.institution, s.doc_type, s.doc_subtype, s.issue_date, s.status, s.is_press,
                  s.language, coalesce(left(d.extracted_text, 800), '') AS head, d.document_id
           FROM sources s LEFT JOIN documents d USING (source_id) WHERE s.source_id = %s""", (source_id,)).fetchone()
    if src is None:
        return {}, "", []
    chunks = con.execute(
        """SELECT text FROM chunks WHERE document_id = %s AND chunking_strategy = 'structure' AND NOT is_parent
           ORDER BY chunk_index""", (src["document_id"],)).fetchall() if src["document_id"] else []
    qt = set(tokenize(query, "word"))
    scored = sorted(((len(qt & set(tokenize(c["text"], "word"))), i) for i, c in enumerate(chunks)), reverse=True)
    picked = sorted(i for s, i in scored[:n] if s > 0) or list(range(min(1, len(chunks))))
    texts = [re.sub(r"\s+", " ", chunks[i]["text"]).strip()[:width] for i in picked]
    return src, re.sub(r"\s+", " ", src["head"]).strip(), texts


def _prompt(q: dict, src: dict, head: str, texts: list[str]) -> str:
    meta = (f"Title: {src['title'] or '(none)'}\nNumber: {src['doc_number'] or '(none)'}\nInstitution: {src['institution']}\n"
            f"Type: {src['doc_type']} / {src['doc_subtype']}\nIssue date: {src['issue_date'] or 'unknown'}\n"
            f"Status: {src['status']}\nPress release: {'yes' if src['is_press'] else 'no'}\nLanguage: {src['language']}")
    parts = [f"Query ({q['language']}, type {q['query_type']}): {q['text']}", "", "Document metadata:", meta, "",
             "Start of document:", head or "(no text)"]
    for i, t in enumerate(texts, 1):
        parts += ["", f"Best-matching excerpt {i}:", t]
    return "\n".join(parts)


def label(snapshot: str = "working", limit: int | None = None, model: str = config.LLM_MODEL, workers: int = 8) -> dict:
    from .llm import client as llm_client
    client = llm_client()
    qs = {q["query_id"]: q for q in read_queries()}
    pools = read_pool(snapshot)
    with db.connect() as con:
        done = {(r["query_id"], r["chunk_or_doc_id"]) for r in con.execute(
            "SELECT query_id, chunk_or_doc_id FROM relevance_judgments WHERE assessor = %s", (model,)).fetchall()}
        missing_q = [q for q in pools if q in qs and not con.execute(
            "SELECT 1 FROM queries WHERE query_id = %s", (q,)).fetchone()]
    if missing_q:
        raise SystemExit(f"queries not in the database, run `python -m govkh queries` first: {missing_q[:5]}")
    todo = [(qid, s) for qid, docs in pools.items() if qid in qs for s in docs if (qid, s) not in done]
    if limit:
        todo = todo[:limit]
    out_p = _dir("labels") / f"{snapshot}.model.jsonl"
    lock = threading.Lock()
    usage = {"input": 0, "cached": 0, "output": 0, "labelled": 0, "failed": 0}

    stop = threading.Event()

    def one(pair):
        qid, sid = pair
        if stop.is_set():
            return
        with db.connect() as con:
            src, head, texts = _best_chunks(con, sid, qs[qid]["text"])
            if not src:
                return
            for attempt in range(3):
                try:
                    r = client.chat.completions.create(
                        model=model, temperature=0, response_format={"type": "json_object"}, max_tokens=120,
                        messages=[{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": _prompt(qs[qid], src, head, texts)}])
                    js = json.loads(r.choices[0].message.content)
                    grade = int(js["grade"])
                    if not 0 <= grade <= 3:
                        raise ValueError(grade)
                    break
                except Exception as e:  # noqa: BLE001 - retried, then counted as failed
                    err = e
                    if "insufficient_quota" in str(e) or "no credits" in str(e):
                        stop.set()
                        break
            else:
                with lock:
                    usage["failed"] += 1
                print(f"label failed {qid} {sid}: {err}", flush=True)
                return
            reason = str(js.get("reason", ""))[:300]
            con.execute(
                """INSERT INTO relevance_judgments (query_id, chunk_or_doc_id, grade, assessor, labeled_by, notes)
                   VALUES (%s, %s, %s, %s, 'model', %s)
                   ON CONFLICT (query_id, chunk_or_doc_id, assessor) DO UPDATE SET grade = EXCLUDED.grade, notes = EXCLUDED.notes""",
                (qid, sid, grade, model, reason))
        u = r.usage
        cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        with lock:
            usage["input"] += u.prompt_tokens
            usage["cached"] += cached
            usage["output"] += u.completion_tokens
            usage["labelled"] += 1
            with out_p.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"query_id": qid, "source_id": sid, "grade": grade, "reason": reason,
                                     "assessor": model}, ensure_ascii=False) + "\n")
            if usage["labelled"] % 100 == 0:
                print(f"label {usage['labelled']}/{len(todo)}", flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))
    if stop.is_set():
        usage["stopped"] = "OpenAI account has no credits (HTTP 429 insufficient_quota); add billing and rerun"
    pin, pcached, pout = PRICES.get(model, (0, 0, 0))
    usage["cost_usd"] = round(((usage["input"] - usage["cached"]) * pin + usage["cached"] * pcached
                               + usage["output"] * pout) / 1e6, 3)
    usage.update({"model": model, "todo": len(todo), "already_labelled": len(done)})
    with (_dir("labels") / "cost_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"snapshot": snapshot, **usage}) + "\n")
    return usage


# --------------------------------------------------------------------------------------------- 4.9 qrels
def qrels(snapshot: str = "working") -> dict:
    """One grade per pair: the team's agreed grade (`review/disagreements.csv`) if set, else the lowest human grade
    if any human labelled it (rubric: when torn, choose lower), else the model's."""
    with db.connect() as con:
        # a hidden duplicate is the same instrument as its kept copy: its judgment counts for the kept copy
        rows = con.execute(
            """SELECT j.query_id, coalesce(s.dup_of, j.chunk_or_doc_id) AS sid, j.grade, j.labeled_by,
                      s.dup_of IS NOT NULL AS inherited
               FROM relevance_judgments j JOIN sources s ON s.source_id = j.chunk_or_doc_id
               ORDER BY inherited""").fetchall()
    human: dict = defaultdict(list)
    model: dict = {}
    for r in rows:  # own judgments first, so an inherited one only fills a gap
        key = (r["query_id"], r["sid"])
        if r["labeled_by"] == "human":
            if not (r["inherited"] and key in human):
                human[key].append(r["grade"])
        elif not (r["inherited"] and key in model):
            model[key] = r["grade"]
    final = {k: min(v) for k, v in human.items()}
    agreed = _agreed_grades()  # team decision on overlap pairs where the two reviewers differed by 2 or more
    for k, g in agreed.items():
        if k in final:
            final[k] = g
    for k, g in model.items():
        final.setdefault(k, g)
    out = _dir("qrels") / f"{snapshot}.qrels"
    out.write_text("".join(f"{q} 0 {s} {g}\n" for (q, s), g in sorted(final.items())), encoding="utf-8")
    dist = defaultdict(int)
    for g in final.values():
        dist[g] += 1
    return {"file": str(out.relative_to(config.PROJECT)), "pairs": len(final), "human": len(human),
            "grades": dict(sorted(dist.items())), "queries": len({q for q, _ in final}), "agreed": len(agreed)}


def _agreed_grades() -> dict:
    """(query_id, source_id) -> grade from the `agreed_grade` column of the disagreement sheet, where filled in."""
    p = config.EVAL_DIR / "review" / "disagreements.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig", newline="") as f:
        return {(r["query_id"], r["source_id"]): int(r["agreed_grade"])
                for r in csv.DictReader(f) if r.get("agreed_grade", "").strip()}


# --------------------------------------------------------------------------------------------- 4.10 metrics
METRICS = ["ndcg@10", "recall@50", "mrr", "precision@5", "map"]


def metrics(snapshot: str = "working", split: str | None = "dev", runs: list[str] | None = None,
            baseline: str | None = None, rel_level: int = 2) -> dict:
    """Run files -> markdown tables. Binary metrics (recall, MRR, P@5, MAP) count grade >= rel_level as relevant."""
    from ranx import Qrels, Run, compare, evaluate

    qs = {q["query_id"]: q for q in read_queries(QUERIES_FILE, split)}
    qrels_p = config.EVAL_DIR / "qrels" / f"{snapshot}.qrels"
    graded: dict = defaultdict(dict)
    for line in qrels_p.read_text().splitlines():
        q, _, s, g = line.split()
        if q in qs:
            graded[q][s] = int(g)
    judged = {q for q, d in graded.items() if any(g >= rel_level for g in d.values())}
    files = [f for f in run_files(snapshot) if runs is None or f.stem in runs]
    run_docs = {f.stem: read_run(f) for f in files}

    def make_run(name, qids):
        d = run_docs[name]
        return Run({q: {s: float(len(d[q]) - i) for i, s in enumerate(d[q])} for q in qids if d.get(q)}, name=name)

    def tables(qids: set[str]) -> tuple[dict, Qrels, Qrels]:
        g = Qrels({q: graded[q] for q in qids}, name="graded")
        b = Qrels({q: {s: 1 for s, v in graded[q].items() if v >= rel_level} or {"__none__": 1} for q in qids})
        res = {}
        for name in run_docs:
            if not any(run_docs[name].get(q) for q in qids):  # run returned nothing for these queries
                res[name] = {m: 0.0 for m in METRICS}
                continue
            r = make_run(name, qids)
            nd = evaluate(g, r, "ndcg@10", make_comparable=True)
            rest = evaluate(b, r, METRICS[1:], make_comparable=True)
            res[name] = {"ndcg@10": nd, **rest}
        return res, g, b

    lines = [f"# Evaluation results: snapshot `{snapshot}`, split `{split or 'all'}`", "",
             f"Qrels: `{qrels_p.relative_to(config.PROJECT)}`. Queries with at least one document graded >= {rel_level}: "
             f"{len(judged)} of {len(qs)} (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade "
             f">= {rel_level} as relevant. Judgments: model pre-labels (claude-opus-5-5, from title/metadata cards), replaced by the human grade wherever a team member labelled the pair (task 4.7; the team's agreed grade where two reviewers differed by 2 or more, else the lowest human grade if two did).", ""]

    def md(res: dict, title: str, n: int):
        out = [f"## {title} (n = {n})", "", "| Run | " + " | ".join(METRICS) + " |", "|---" * (len(METRICS) + 1) + "|"]
        for name, m in sorted(res.items(), key=lambda kv: -kv[1]["ndcg@10"]):
            out.append(f"| {name} | " + " | ".join(f"{m[x]:.3f}" for x in METRICS) + " |")
        return out + [""]

    overall, gq, bq = tables(judged)
    lines += md(overall, "Overall", len(judged))
    summary = {"queries_used": len(judged), "overall": overall}

    # significance: paired t-test on nDCG@10 against the best run (or the given baseline)
    if len(run_docs) > 1 and len(judged) > 1:
        base = baseline or max(overall, key=lambda n: overall[n]["ndcg@10"])
        rs = [make_run(base, judged)] + [make_run(n, judged) for n in run_docs if n != base]
        rep = compare(gq, rs, metrics=["ndcg@10"], stat_test="student", max_p=0.05, make_comparable=True)
        lines += [f"## Paired t-test on nDCG@10 against `{base}` (p < 0.05)", ""]
        for n in run_docs:
            if n == base:
                continue
            pv = float(rep.comparisons[base, n]["ndcg@10"]["p_value"])
            lines.append(f"- `{n}`: p = {pv:.4f}{' (significant)' if pv < 0.05 else ''}")
        lines.append("")

    for field in ("query_type", "language"):
        groups = defaultdict(set)
        for q in judged:
            groups[qs[q][field]].add(q)
        lines += [f"## nDCG@10 by {field.replace('_', ' ')}", "",
                  "| Run | " + " | ".join(f"{g} (n={len(v)})" for g, v in sorted(groups.items())) + " |",
                  "|---" * (len(groups) + 1) + "|"]
        per = {g: tables(v)[0] for g, v in sorted(groups.items())}
        for name in sorted(run_docs, key=lambda n: -overall[n]["ndcg@10"]):
            lines.append(f"| {name} | " + " | ".join(f"{per[g][name]['ndcg@10']:.3f}" for g in sorted(groups)) + " |")
        lines.append("")
        summary[field] = {g: {n: per[g][n]["ndcg@10"] for n in per[g]} for g in per}

    # latency from search_runs
    with db.connect() as con:
        lat = con.execute(
            """SELECT split_part(run_id, ':', 2) AS name,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50,
                      percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95
               FROM (SELECT DISTINCT run_id, query_id, latency_ms FROM search_runs WHERE run_id LIKE %s) t
               GROUP BY 1""", (f"{snapshot}:%",)).fetchall()
    if lat:
        lines += ["## Latency per query (ms, from search_runs; first-load time included)", "", "| Run | p50 | p95 |",
                  "|---|---|---|"] + [f"| {r['name']} | {r['p50']:.1f} | {r['p95']:.1f} |" for r in lat if r["name"] in run_docs] + [""]

    out = _dir("results") / f"{snapshot}.{split or 'all'}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    summary["file"] = str(out.relative_to(config.PROJECT))
    return summary


# --------------------------------------------------------------------------------------------- label import
def import_labels(path: str, assessor: str, labeled_by: str = "model") -> dict:
    """JSONL {query_id, source_id, grade, reason?} -> relevance_judgments. Used for labels made outside `label`
    (Claude in a session, or a human labelling sheet with labeled_by = human and the assessor's name)."""
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    with db.connect() as con:
        with con.cursor() as cur:
            cur.executemany(
                """INSERT INTO relevance_judgments (query_id, chunk_or_doc_id, grade, assessor, labeled_by, notes)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (query_id, chunk_or_doc_id, assessor) DO UPDATE SET grade = EXCLUDED.grade, notes = EXCLUDED.notes""",
                [(r["query_id"], r["source_id"], int(r["grade"]), assessor, labeled_by, r.get("reason", "")[:300]) for r in rows])
    return {"imported": len(rows), "assessor": assessor, "labeled_by": labeled_by}


# --------------------------------------------------------------------------------------------- 4.7 / 4.8 human review
REVIEWERS = ["reviewer_1", "reviewer_2", "reviewer_3", "reviewer_4"]  # the four members; the lead does not review
REVIEW_COLUMNS = ["query_id", "query_type", "query", "source_id", "title", "institution", "doc_number", "issue_date",
                  "url", "human_grade", "notes"]


def review_sheets(snapshot: str = "working", zeros_per_query: int = 7, overlap_per_reviewer: int = 25,
                  seed: int = 13) -> dict:
    """Blind review sheets (task 4.7) plus a double-labelled overlap for Cohen's kappa (task 4.8).

    Sample per query: every pair the model graded >= 1 plus `zeros_per_query` random model-0 pairs (~30% of the pool).
    Queries are split across the four reviewers so one person judges a whole query. Each reviewer also gets
    `overlap_per_reviewer` pairs from the next reviewer's sample, which both label independently. The model grade is
    not shown, so human labels are independent of it."""
    import csv
    import random
    rng = random.Random(seed)
    qs = {q["query_id"]: q for q in read_queries()}
    with db.connect() as con:
        model = {(r["query_id"], r["chunk_or_doc_id"]): r["grade"] for r in con.execute(
            "SELECT query_id, chunk_or_doc_id, grade FROM relevance_judgments WHERE labeled_by = 'model'").fetchall()}
        meta = {r["source_id"]: r for r in con.execute(
            "SELECT source_id, title, institution, doc_number, issue_date, canonical_url FROM sources").fetchall()}
    pools = read_pool(snapshot)
    qids = sorted(pools)
    own: dict[str, list[tuple[str, str]]] = {r: [] for r in REVIEWERS}
    picks = {}
    for qid in qids:
        pos = [s for s in pools[qid] if model.get((qid, s), 0) >= 1]
        neg = [s for s in pools[qid] if model.get((qid, s), 0) == 0]
        picks[qid] = pos + rng.sample(neg, min(zeros_per_query, len(neg)))
        rng.shuffle(picks[qid])
    for qid in sorted(qids, key=lambda q: -len(picks[q])):  # largest query to the lightest sheet: balanced load
        r = min(REVIEWERS, key=lambda x: len(own[x]))
        own[r] += [(qid, s) for s in picks[qid]]
    sheets = {r: list(v) for r, v in own.items()}
    overlap = []
    for i, r in enumerate(REVIEWERS):
        nxt = REVIEWERS[(i + 1) % len(REVIEWERS)]
        extra = rng.sample(own[nxt], min(overlap_per_reviewer, len(own[nxt])))
        sheets[r] += extra
        overlap += [(q, s, r, nxt) for q, s in extra]
    out_dir = _dir("review")
    for r, pairs in sheets.items():
        pairs.sort(key=lambda p: p[0])
        with (out_dir / f"{r}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(REVIEW_COLUMNS)
            for qid, sid in pairs:
                m = meta.get(sid, {})
                w.writerow([qid, qs[qid]["query_type"], qs[qid]["text"], sid, (m.get("title") or "")[:200],
                            m.get("institution", ""), m.get("doc_number", ""), m.get("issue_date") or "",
                            m.get("canonical_url", ""), "", ""])
    with (out_dir / "overlap.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["query_id", "source_id", "reviewer_a", "reviewer_b"])
        w.writerows(overlap)
    total = len({p for v in own.values() for p in v})
    return {"dir": str(out_dir.relative_to(config.PROJECT)), "pairs_sampled": total,
            "share_of_pool": round(total / sum(len(v) for v in pools.values()), 3), "overlap_pairs": len(overlap),
            "per_reviewer": {r: len(v) for r, v in sheets.items()}}


def import_review(path: str, assessor: str) -> dict:
    """A filled review CSV -> relevance_judgments rows with labeled_by = human."""
    import csv
    rows, missing = [], []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            g = (r.get("human_grade") or "").strip()
            if g not in {"0", "1", "2", "3"}:
                missing.append(f"{r['query_id']} {r['source_id']}")
                continue
            rows.append((r["query_id"], r["source_id"], int(g), assessor, "human", (r.get("notes") or "")[:300]))
    if missing:
        raise SystemExit(f"{len(missing)} rows have no valid human_grade (0-3), e.g. {missing[:3]}")
    with db.connect() as con, con.cursor() as cur:
        cur.executemany(
            """INSERT INTO relevance_judgments (query_id, chunk_or_doc_id, grade, assessor, labeled_by, notes)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (query_id, chunk_or_doc_id, assessor) DO UPDATE SET grade = EXCLUDED.grade, notes = EXCLUDED.notes""",
            rows)
    return {"imported": len(rows), "assessor": assessor}


def _kappa(a: list[int], b: list[int], weighted: bool = False) -> float | None:
    if not a:
        return None
    k = 4
    obs = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[x][y] += 1
    n = len(a)
    ra = [sum(obs[i]) for i in range(k)]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = (lambda i, j: abs(i - j) / (k - 1)) if weighted else (lambda i, j: 0.0 if i == j else 1.0)
    po = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * ra[i] * cb[j] for i in range(k) for j in range(k)) / n / n
    return None if pe == 0 else round(1 - po / pe, 3)


def agreement() -> dict:
    """Cohen's kappa (task 4.8): human vs human on double-labelled pairs, and model vs human on every checked pair."""
    with db.connect() as con:
        rows = con.execute("SELECT query_id, chunk_or_doc_id AS sid, grade, assessor, labeled_by FROM relevance_judgments").fetchall()
    human: dict = defaultdict(dict)
    model: dict = {}
    for r in rows:
        key = (r["query_id"], r["sid"])
        if r["labeled_by"] == "human":
            human[key][r["assessor"]] = r["grade"]
        else:
            model[key] = r["grade"]
    hh = [list(v.values())[:2] for v in human.values() if len(v) >= 2]
    mh = [(model[k], min(v.values())) for k, v in human.items() if k in model]
    out = {"human_pairs": len(human), "double_labelled": len(hh),
           "kappa_human_human": _kappa([a for a, _ in hh], [b for _, b in hh]),
           "kappa_human_human_linear": _kappa([a for a, _ in hh], [b for _, b in hh], weighted=True),
           "kappa_model_human": _kappa([a for a, _ in mh], [b for _, b in mh]),
           "kappa_model_human_linear": _kappa([a for a, _ in mh], [b for _, b in mh], weighted=True),
           "model_human_exact_agreement": round(sum(a == b for a, b in mh) / len(mh), 3) if mh else None}
    (_dir("results") / "agreement.json").write_text(json.dumps(out, indent=1))
    return out

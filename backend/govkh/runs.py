"""Evaluation runs (task 3.7): queries -> TREC run files + search_runs rows, one per method and strategy.

    python -m govkh queries                                   # evaluation/queries.jsonl -> queries table
    python -m govkh run --method bm25_word,tfidf --split dev  # -> evaluation/runs/<snapshot>/<method>.<strategy>.trec

Run files are document-level (`source_id`), matching the qrels. The TREC score column is rank-based
(k + 1 - rank) so tools that sort by score keep search()'s order, including exact-reference matches placed
first; the raw retrieval score is stored in search_runs.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import config, db
from .retrieval import METHODS, MethodUnavailable, search

QUERY_TYPES = ("procedure", "required_documents", "fees_time", "deadlines", "exact_lookup", "current_version",
               "responsible_office", "announcements", "cross_lingual")
QUERIES_FILE = config.EVAL_DIR / "queries.jsonl"


def read_queries(path: Path = QUERIES_FILE, split: str | None = None) -> list[dict]:
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        q = json.loads(line)
        missing = {"query_id", "text", "language", "query_type", "split"} - q.keys()
        if missing:
            raise ValueError(f"{path.name} line {n}: missing {sorted(missing)}")
        if q["query_type"] not in QUERY_TYPES:
            raise ValueError(f"{path.name} line {n}: query_type {q['query_type']!r} not in {QUERY_TYPES}")
        if q["split"] not in ("dev", "test"):
            raise ValueError(f"{path.name} line {n}: split must be dev or test")
        if split is None or q["split"] == split:
            out.append(q)
    ids = [q["query_id"] for q in out]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: duplicate query_id")
    return out


def load_queries(path: Path = QUERIES_FILE) -> dict:
    """Upsert queries.jsonl into the queries table (task 4.4). Queries no longer in the file are left alone."""
    qs = read_queries(path)
    with db.connect() as con:
        for q in qs:
            con.execute(
                """INSERT INTO queries (query_id, query_text, language, query_type, split, seed_source_id, notes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (query_id) DO UPDATE SET query_text = EXCLUDED.query_text, language = EXCLUDED.language,
                       query_type = EXCLUDED.query_type, split = EXCLUDED.split,
                       seed_source_id = EXCLUDED.seed_source_id, notes = EXCLUDED.notes""",
                (q["query_id"], q["text"], q["language"], q["query_type"], q["split"],
                 q.get("seed_source_id"), q.get("notes", "")))
    by = {}
    for q in qs:
        by[q["split"]] = by.get(q["split"], 0) + 1
    return {"queries": len(qs), **by}


def run(methods: list[str], strategies: list[str], split: str | None = "dev", k: int = 100,
        snapshot: str = "working", path: Path = QUERIES_FILE) -> dict:
    qs = read_queries(path, split)
    out_dir = config.EVAL_DIR / "runs" / snapshot
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"queries": len(qs), "snapshot": snapshot, "runs": {}}
    for strategy in strategies:
        for method in methods:
            # suffixes: +rerank (E4), +boost (E5), +notime (no year/"current" reorder), e.g. hybrid+rerank+boost
            base = method.split("+")[0]
            rerank, boost, time_aware = "+rerank" in method, "+boost" in method, "+notime" not in method
            if base not in METHODS:
                raise ValueError(f"unknown method {method!r}")
            name = f"{method}.{strategy}"
            run_id = f"{snapshot}:{name}"
            lines, rows, lat = [], [], []
            try:
                for q in qs:
                    r = search(q["text"], base, k=k, strategy=strategy, boost=boost, rerank=rerank, time_aware=time_aware)
                    lat.append(r.latency_ms)
                    for res in r.results:
                        lines.append(f"{q['query_id']} Q0 {res.source_id} {res.rank} {k + 1 - res.rank} {name}")
                        rows.append((run_id, q["query_id"], method, res.rank, res.source_id, res.score,
                                     r.latency_ms, f"{r.config_version}/{strategy}"))
            except MethodUnavailable as e:
                report["runs"][name] = f"skipped: {e}"
                continue
            (out_dir / f"{name}.trec").write_text("\n".join(lines) + "\n", encoding="utf-8")
            with db.connect() as con:
                con.execute("DELETE FROM search_runs WHERE run_id = %s", (run_id,))
                with con.cursor() as cur:
                    cur.executemany(
                        """INSERT INTO search_runs (run_id, query_id, method, rank, result_id, score, latency_ms, config_version)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""", rows)
            lat.sort()
            report["runs"][name] = {
                "file": str((out_dir / f"{name}.trec").relative_to(config.PROJECT)), "results": len(rows),
                "empty_queries": sum(1 for q in qs if not any(l.startswith(q["query_id"] + " ") for l in lines)),
                "latency_p50_ms": lat[len(lat) // 2] if lat else None,
                "latency_p95_ms": lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else None}
    return report

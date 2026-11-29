"""Pipeline CLI: python -m govkh <step> [...]. Run from Project/backend. `all` runs the offline build in order."""
from __future__ import annotations

import argparse
import json
import time


def main() -> None:
    p = argparse.ArgumentParser(prog="govkh")
    p.add_argument("step", choices=["initdb", "load", "parse", "ocr", "tables", "enrich", "chunk", "index", "embed", "all",
                                    "stats", "queries", "run", "pool", "label", "qrels", "metrics", "review-sheets", "review-import",
                                    "agreement", "rag-eval"])
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--limit", type=int)
    p.add_argument("--llm", action="store_true", help="enrich: let the language model fill what the rules missed")
    p.add_argument("--strategy", default="structure,fixed")
    p.add_argument("--method", default="boolean,tfidf,bm25_nosplit,bm25_word,bm25_trigram",
                   help="run: comma-separated retrieval methods")
    p.add_argument("--split", default="dev", help="run: dev | test | all")
    p.add_argument("--k", type=int, default=100, help="run: documents per query")
    p.add_argument("--file", help="review-import: filled review CSV")
    p.add_argument("--assessor", help="review-import: your name (stored with every label)")
    p.add_argument("--snapshot", default="working", help="run: corpus snapshot id, used in the run folder and run_id")
    a = p.parse_args()

    from . import db, ingest

    def run(step: str):
        t = time.time()
        if step == "initdb":
            out = {"pgvector": db.init()}
        elif step == "load":
            out = ingest.load()
        elif step == "parse":
            out = ingest.parse(a.workers)
        elif step == "ocr":
            out = ingest.ocr(a.workers, a.limit)
        elif step == "tables":
            out = ingest.tables(a.limit)
        elif step == "enrich":
            from . import enrich
            out = enrich.run(llm=a.llm, limit=a.limit)
        elif step == "chunk":
            from . import chunk
            out = chunk.run(a.workers)
        elif step == "index":
            from . import lexical
            out = lexical.build(a.strategy.split(","), a.workers)
        elif step == "embed":
            from . import dense
            out = dense.build(a.strategy.split(","))
        elif step == "stats":
            from . import stats
            out = stats.corpus()
        elif step == "queries":
            from . import runs
            out = runs.load_queries()
        elif step == "run":
            from . import runs
            out = runs.run(a.method.split(","), a.strategy.split(","), None if a.split == "all" else a.split,
                           a.k, a.snapshot)
        elif step in ("pool", "label", "qrels", "metrics"):
            from . import evaluate
            split = None if a.split == "all" else a.split
            out = {"pool": lambda: evaluate.pool(a.snapshot),
                   "label": lambda: evaluate.label(a.snapshot, a.limit),
                   "qrels": lambda: evaluate.qrels(a.snapshot),
                   "metrics": lambda: evaluate.metrics(a.snapshot, split)}[step]()
        elif step == "review-sheets":
            from . import evaluate
            out = evaluate.review_sheets(a.snapshot)
        elif step == "review-import":
            from . import evaluate
            if not (a.file and a.assessor):
                raise SystemExit("review-import needs --file and --assessor")
            out = evaluate.import_review(a.file, a.assessor)
        elif step == "rag-eval":
            from . import rag
            out = rag.evaluate(a.split, a.limit or 30)
        elif step == "agreement":
            from . import evaluate
            out = evaluate.agreement()
        print(f"[{step}] {time.time() - t:.1f}s {json.dumps(out, ensure_ascii=False, default=str)}", flush=True)

    if a.step == "all":
        for s in ["initdb", "load", "parse", "ocr", "parse", "tables", "enrich", "chunk", "index", "embed"]:
            run(s)
    else:
        run(a.step)


if __name__ == "__main__":
    main()

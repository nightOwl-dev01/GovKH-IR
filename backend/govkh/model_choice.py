"""Embedding model choice (proposal 9.1, TEAM_TODO 2.9) on the dev queries, without embedding the whole corpus.

    python -m govkh.model_choice [--models a,b] [--per-doc 8]

Subset corpus: the first PER_DOC structure child chunks of every document in evaluation/pools/<snapshot>.jsonl
(the union of the top-20 lexical results of all dev queries plus the seed documents), shared by all queries, so
the other queries' documents act as hard distractors. Relevant documents: the seed of each query, plus documents
graded >= 2 in evaluation/qrels/<snapshot>.qrels when that file exists. Documents are ranked by their best chunk.
BM25 (word) on the same subset is reported as a reference. Vectors are cached per model in data/model_choice/,
so a stopped run resumes. Output: evaluation/results/model_choice.md.
"""
from __future__ import annotations

import argparse
import gc
import json
import time
from collections import defaultdict

import numpy as np

from . import config, db
from .runs import read_queries

MODELS = ["BAAI/bge-m3", "intfloat/multilingual-e5-large", "Qwen/Qwen3-Embedding-0.6B", "google/embeddinggemma-300m"]
OUT = config.DATA / "model_choice"


def subset(snapshot: str, per_doc: int):
    docs = set()
    for line in (config.EVAL_DIR / "pools" / f"{snapshot}.jsonl").read_text(encoding="utf-8").splitlines():
        docs |= set(json.loads(line)["docs"])
    with db.connect() as con:
        rows = con.execute(
            """SELECT chunk_id, source_id, context_header || E'\n' || text AS body FROM (
                   SELECT c.*, d.source_id, row_number() OVER (PARTITION BY c.document_id ORDER BY c.chunk_index) AS rn
                   FROM chunks c JOIN documents d USING (document_id)
                   WHERE d.source_id = ANY(%s) AND c.chunking_strategy = 'structure' AND NOT c.is_parent) x
               WHERE rn <= %s ORDER BY chunk_id""", (sorted(docs), per_doc)).fetchall()
    return rows


def relevant(snapshot: str, qs: list[dict]) -> dict[str, set[str]]:
    rel = {q["query_id"]: {q["seed_source_id"]} if q.get("seed_source_id") else set() for q in qs}
    p = config.EVAL_DIR / "qrels" / f"{snapshot}.qrels"
    if p.exists():
        for line in p.read_text().splitlines():
            q, _, s, g = line.split()
            if q in rel and int(g) >= 2:
                rel[q].add(s)
    return rel


def doc_ranking(scores: np.ndarray, src: np.ndarray, k: int = 100) -> list[str]:
    order = np.argsort(-scores, kind="stable")
    seen, out = set(), []
    for i in order:
        s = src[i]
        if s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) == k:
                break
    return out


def score(rankings: dict[str, list[str]], rel: dict[str, set[str]], qs: list[dict]) -> dict:
    def per(qids):
        r20 = [len(set(rankings[q][:20]) & rel[q]) / len(rel[q]) for q in qids]
        r100 = [len(set(rankings[q][:100]) & rel[q]) / len(rel[q]) for q in qids]
        mrr = [next((1 / i for i, s in enumerate(rankings[q], 1) if s in rel[q]), 0.0) for q in qids]
        return {"recall@20": float(np.mean(r20)), "recall@100": float(np.mean(r100)), "mrr": float(np.mean(mrr)), "n": len(qids)}
    qids = [q["query_id"] for q in qs if rel[q["query_id"]]]
    out = {"all": per(qids)}
    for lang in ("km", "en"):
        sub = [q["query_id"] for q in qs if q["language"] == lang and rel[q["query_id"]]]
        if sub:
            out[lang] = per(sub)
    return out


def embed_model(name: str, rows, qs, batch_size: int) -> tuple[np.ndarray, np.ndarray, dict]:
    import torch
    from . import dense
    OUT.mkdir(parents=True, exist_ok=True)
    ids = np.asarray([r["chunk_id"] for r in rows], dtype=np.int64)
    vp, ip = OUT / f"{dense.slug(name)}.npy", OUT / f"{dense.slug(name)}_ids.npy"
    info = {}
    if vp.exists() and ip.exists() and np.array_equal(np.load(ip), ids):
        docs = np.load(vp).astype(np.float32)
        info = json.loads((OUT / f"{dense.slug(name)}.json").read_text())
    else:
        dense.load_model(name)  # download and load outside the timer
        torch.cuda.reset_peak_memory_stats() if torch.cuda.is_available() else None
        part_p = OUT / f"{dense.slug(name)}.partial.npy"
        parts = [np.load(part_p)] if part_p.exists() else []
        start = len(parts[0]) if parts else 0
        t, secs = time.time(), 0.0
        for i in range(start, len(rows), 500):  # checkpoint every 500 chunks so a stopped run resumes
            parts.append(dense.encode([r["body"] for r in rows[i:i + 500]], name, batch_size=batch_size).astype(np.float16))
            done = np.concatenate(parts)
            parts = [done]
            np.save(part_p, done)
            print(f"{name}: {len(done)}/{len(rows)} chunks ({(len(done) - start) / (time.time() - t):.2f}/s)", flush=True)
        secs = time.time() - t
        docs = np.concatenate(parts).astype(np.float32)
        np.save(vp, docs.astype(np.float16))
        part_p.unlink(missing_ok=True)
        np.save(ip, ids)
        info = {"model": name, "version": dense.model_version(name), "dim": int(docs.shape[1]), "chunks": len(rows),
                "seconds": round(secs, 1), "chunks_per_s": round((len(rows) - start) / secs, 2) if secs and len(rows) > start else None,
                "gpu_peak_mb": round(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else None}
        (OUT / f"{dense.slug(name)}.json").write_text(json.dumps(info, indent=1))
    t = time.time()
    qv = dense.encode([q["text"] for q in qs], name, query=True, batch_size=8)
    info["query_ms"] = round((time.time() - t) * 1000 / len(qs), 1)
    dense.load_model.cache_clear()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return docs, qv, info


def bm25_rankings(rows, qs) -> dict[str, list[str]]:
    from . import lexical
    idx = lexical.get("structure")
    pos = {int(c): i for i, c in enumerate(idx.chunk_ids)}
    mask = np.zeros(len(idx.chunk_ids), dtype=np.float32)
    src_of = {}
    for r in rows:
        if r["chunk_id"] in pos:
            mask[pos[r["chunk_id"]]] = 1
            src_of[pos[r["chunk_id"]]] = r["source_id"]
    out = {}
    for q in qs:
        hits, _ = idx.bm25(q["text"], "word", 2000, mask=mask)
        seen, rank = set(), []
        for h in hits:
            s = src_of.get(int(h))
            if s and s not in seen:
                seen.add(s)
                rank.append(s)
        out[q["query_id"]] = rank[:100]
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--models", default=",".join(MODELS))
    p.add_argument("--per-doc", type=int, default=8)
    p.add_argument("--snapshot", default="working")
    p.add_argument("--batch-size", type=int, default=8)
    a = p.parse_args()

    qs = read_queries(split="dev")
    rows = subset(a.snapshot, a.per_doc)
    src = np.asarray([r["source_id"] for r in rows])
    rel = relevant(a.snapshot, qs)
    print(f"subset: {len(rows)} chunks from {len(set(src))} documents; {len(qs)} dev queries", flush=True)

    results, infos = {}, {}
    results["bm25_word (reference)"] = score(bm25_rankings(rows, qs), rel, qs)
    print(json.dumps(results), flush=True)
    for name in a.models.split(","):
        try:
            docs, qv, info = embed_model(name, rows, qs, a.batch_size)
        except Exception as e:  # noqa: BLE001 - gated or failing models are reported and skipped
            print(f"{name}: skipped ({type(e).__name__}: {str(e)[:200]})", flush=True)
            infos[name] = {"skipped": f"{type(e).__name__}: {str(e)[:200]}"}
            continue
        rankings = {q["query_id"]: doc_ranking(docs @ qv[i], src) for i, q in enumerate(qs)}
        results[name], infos[name] = score(rankings, rel, qs), info
        print(name, json.dumps(results[name]), json.dumps(info), flush=True)

    n_rel = sum(len(v) for v in rel.values())
    lines = ["# Embedding model choice (task 2.9)", "",
             f"Dev queries: {len(qs)}. Subset corpus: first {a.per_doc} structure chunks of each of {len(set(src))} pooled "
             f"documents ({len(rows)} chunks), shared by all queries. Relevant documents: {n_rel} (query seeds"
             f"{' plus qrels grade >= 2' if (config.EVAL_DIR / 'qrels' / f'{a.snapshot}.qrels').exists() else ''}). "
             "Documents ranked by best chunk. Distractors come from the lexical pools, so absolute numbers are not "
             "comparable with full-corpus runs; the ranking of models is what counts.", "",
             "| Model | Recall@20 | Recall@100 | MRR | Recall@20 km | Recall@20 en | MRR km | MRR en | chunks/s | query ms | dim |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in results.items():
        i = infos.get(name, {})
        lines.append(f"| {name} | {r['all']['recall@20']:.3f} | {r['all']['recall@100']:.3f} | {r['all']['mrr']:.3f} | "
                     f"{r.get('km', {}).get('recall@20', 0):.3f} | {r.get('en', {}).get('recall@20', 0):.3f} | "
                     f"{r.get('km', {}).get('mrr', 0):.3f} | {r.get('en', {}).get('mrr', 0):.3f} | "
                     f"{i.get('chunks_per_s', '')} | {i.get('query_ms', '')} | {i.get('dim', '')} |")
    for name, i in infos.items():
        if "skipped" in i:
            lines.append(f"\n- {name}: skipped, {i['skipped']}")
    out = config.EVAL_DIR / "results" / "model_choice.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps({"results": results, "models": infos}, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

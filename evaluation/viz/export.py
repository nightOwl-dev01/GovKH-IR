"""Export experiment results as JSON for the results dashboard: python ../evaluation/viz/export.py (run from backend/).

Reads the dev run files, qrels and results/*.md tables; writes evaluation/viz/*.json (one array of row objects each).
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, ".")
from ranx import Qrels, Run, compare, evaluate  # noqa: E402

from govkh import config, db  # noqa: E402
from govkh.evaluate import read_run, run_files  # noqa: E402
from govkh.runs import QUERIES_FILE, read_queries  # noqa: E402

OUT = config.EVAL_DIR / "viz"
RES = config.EVAL_DIR / "results"
REL = 2


def write(name, rows):
    (OUT / f"{name}.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")
    print(name, len(rows))


def family(base):
    return {"boolean": "Boolean", "tfidf": "TF-IDF", "bm25_word": "BM25", "bm25_trigram": "BM25", "bm25_nosplit": "BM25",
            "dense": "Dense", "hybrid": "Hybrid", "ladr": "LADR", "ladr_adaptive": "LADR"}[base]


def md_table(path, after=None):
    """First markdown table in the file (after the heading containing `after`) -> list of dicts, ** stripped."""
    text = path.read_text()
    if after:
        text = text[text.index(after):]
    lines = [l for l in text.splitlines()]
    start = next(i for i, l in enumerate(lines) if l.startswith("|"))
    rows = []
    for l in lines[start:]:
        if not l.startswith("|"):
            break
        rows.append([c.strip().replace("**", "") for c in l.strip("|").split("|")])
    head, body = rows[0], [r for r in rows[2:]]
    return [dict(zip(head, r)) for r in body]


def num(s):
    s = s.replace(",", "").replace("+", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


qs = {q["query_id"]: q for q in read_queries(QUERIES_FILE, "dev")}
graded = defaultdict(dict)
for line in (config.EVAL_DIR / "qrels" / "working.qrels").read_text().splitlines():
    q, _, s, g = line.split()
    if q in qs:
        graded[q][s] = int(g)
judged = sorted(q for q, d in graded.items() if any(g >= REL for g in d.values()))
gq = Qrels({q: graded[q] for q in judged})
bq = Qrels({q: {s: 1 for s, v in graded[q].items() if v >= REL} for q in judged})
runs = {f.stem: read_run(f) for f in run_files("working")}


def mk(name, docs):
    return Run({q: {s: float(len(docs[q]) - i) for i, s in enumerate(docs[q])} for q in judged if docs.get(q)}, name=name)


# latency p50/p95 per run from search_runs
with db.connect() as con:
    lat = {r["name"]: (r["p50"], r["p95"]) for r in con.execute(
        """SELECT split_part(run_id, ':', 2) AS name,
                  percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50,
                  percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95
           FROM (SELECT DISTINCT run_id, query_id, latency_ms FROM search_runs WHERE run_id LIKE 'working:%') t
           GROUP BY 1""").fetchall()}

sweep_log = config.DATA / "logs" / "rerank_variants.log"

overall, per_query, by_type = [], [], []
run_objs = {n: mk(n, d) for n, d in runs.items()}
def ndcg10(q, docs):
    """Linear-gain nDCG@10 (ranx's ndcg); a query with no results scores 0."""
    import math
    dcg = sum(graded[q].get(s, 0) / math.log2(i + 2) for i, s in enumerate(docs[:10]))
    ideal = sorted(graded[q].values(), reverse=True)[:10]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


scores = {name: {q: ndcg10(q, runs[name].get(q, [])) for q in judged} for name in runs}
best = max(scores, key=lambda n: sum(scores[n].values()))
rep = compare(gq, [run_objs[best]] + [run_objs[n] for n in run_objs if n != best], metrics=["ndcg@10"],
              stat_test="student", make_comparable=True)

for name, r in run_objs.items():
    method, chunking = name.rsplit(".", 1)
    base = method.split("+")[0]
    m = evaluate(bq, r, ["recall@50", "mrr", "precision@5", "map"], make_comparable=True)
    langs = {lg: sum(scores[name][q] for q in judged if qs[q]["language"] == lg) /
             max(1, sum(1 for q in judged if qs[q]["language"] == lg)) for lg in ("en", "km")}
    p50, p95 = lat.get(name, (None, None))
    reranked = "+rerank" in method
    overall.append({
        "run": name, "method": method, "base": base, "family": family(base), "chunking": chunking,
        "reranked": reranked, "ndcg10": round(sum(scores[name].values()) / len(judged), 4),
        "recall50": round(m["recall@50"], 4), "mrr": round(m["mrr"], 4), "p5": round(m["precision@5"], 4),
        "map": round(m["map"], 4), "ndcg10_en": round(langs["en"], 4), "ndcg10_km": round(langs["km"], 4),
        "latency_p50_ms": round(p50, 1) if p50 is not None else None,
        "latency_p95_ms": round(p95, 1) if p95 is not None else None,
        "p_vs_best": None if name == best else round(float(rep.comparisons[best, name]["ndcg@10"]["p_value"]), 4),
    })
    for q in judged:
        per_query.append({"run": name, "query_id": q, "query": qs[q]["text"], "query_type": qs[q]["query_type"], "language": qs[q]["language"],
                          "ndcg10": round(scores[name][q], 4)})
    types = defaultdict(list)
    for q in judged:
        types[qs[q]["query_type"]].append(scores[name][q])
    for t, v in sorted(types.items()):
        by_type.append({"run": name, "query_type": t, "n": len(v), "ndcg10": round(sum(v) / len(v), 4)})

overall.sort(key=lambda r: -r["ndcg10"])
write("runs", overall)
write("by_query_type", by_type)
write("per_query", per_query)

# embedding model choice (subset corpus)
rows = []
for r in md_table(RES / "model_choice.md"):
    rows.append({"model": r["Model"].replace(" (reference)", ""), "reference": "reference" in r["Model"],
                 "recall20": num(r["Recall@20"]), "recall100": num(r["Recall@100"]), "mrr": num(r["MRR"]),
                 "recall20_km": num(r["Recall@20 km"]), "recall20_en": num(r["Recall@20 en"]),
                 "mrr_km": num(r["MRR km"]), "mrr_en": num(r["MRR en"]), "chunks_per_s": num(r["chunks/s"]),
                 "query_ms": num(r["query ms"]), "dim": num(r["dim"])})
write("model_choice", rows)

# LADR efficiency
rows = []
for r in md_table(RES / "ladr.md", "## Efficiency"):
    cfg = r["Configuration"]
    rows.append({"config": cfg, "strategy": "Exhaustive" if cfg.startswith("Exhaustive") else cfg.split()[0],
                 "default": "default" in cfg, "vectors": num(r["Vectors scored"]), "time_p50_ms": num(r["Time p50 (ms)"]),
                 "top10_overlap": num(r["Top-10 overlap"]), "rbo": num(r["RBO (p = 0.99)"])})
write("ladr_bench", rows)

# fusion sweep
rows = []
for r in md_table(RES / "fusion.md"):
    rows.append({"variant": r["Variant"], "chosen": "chosen" in r["Variant"], "all": num(r["All"]),
                 "en": num(r["en (19)"]), "km": num(r["km (21)"])})
write("fusion", rows)

# boost sweep
rows = []
for r in md_table(RES / "boost.md", "## Sweep"):
    rows.append({"curve": r["Rank curve"], "status": r["Status factors (repealed / amended)"], "recency": r["Recency"],
                 "chosen": "chosen" in r["Rank curve"], "dense_all": num(r["dense all"]),
                 "dense_cv": num(r["dense current_version"]), "hybrid_all": num(r["hybrid all"]),
                 "hybrid_cv": num(r["hybrid current_version"])})
write("boost", rows)

# rerank depth x passage length sweep (runs/working/rerank_variants)
vdir = config.EVAL_DIR / "runs" / "working" / "rerank_variants"
rows = []
timing = {}
if sweep_log.exists():
    for l in sweep_log.read_text(errors="ignore").splitlines():
        if l.startswith("TIMING"):
            _, ml, js = l.split(" ", 2)
            timing[int(ml)] = json.loads(js)["s_per_pair"]
for f in sorted(vdir.glob("*.trec")) if vdir.exists() else []:
    m = re.match(r"(.+)\+rerank(\d+)_(\d+)\.structure", f.stem)
    base, top, ml = m.group(1), int(m.group(2)), int(m.group(3))
    vd = read_run(f)
    per = {q: ndcg10(q, vd.get(q, [])) for q in judged}
    unjudged = sum(1 for q in judged for s in read_run(f).get(q, [])[:10] if s not in graded[q])
    rows.append({"base": base, "top": top, "max_len": ml,
                 "ndcg10": round(sum(per.values()) / len(per), 4),
                 "ndcg10_en": round(sum(v for q, v in per.items() if qs[q]["language"] == "en") / sum(qs[q]["language"] == "en" for q in judged), 4),
                 "ndcg10_km": round(sum(v for q, v in per.items() if qs[q]["language"] == "km") / sum(qs[q]["language"] == "km" for q in judged), 4),
                 "rerank_s": round(top * timing[ml], 2) if ml in timing else None,
                 "unjudged_top10": unjudged})
write("rerank_sweep", rows)

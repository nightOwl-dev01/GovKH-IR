"""E4 depth/length sweep: cache cross-encoder scores, derive rerank top-N x max_len variants (dev queries).
Run from Project/backend: GOVKH_EMBED_DEVICE=cpu ../.venv/bin/python rerank_sweep.py  (~25 min on the GTX 1650)"""
import sys, time, json
sys.path.insert(0, ".")
from govkh import config, rerank as rr
from govkh.retrieval import search
from govkh.runs import read_queries

qs = read_queries(split="dev")
out = config.EVAL_DIR / "runs" / "working" / "rerank_variants"
out.mkdir(parents=True, exist_ok=True)
cache, timing = {}, {}
orig_scores, orig_rerank = rr.scores, rr.rerank
state = {"ml": 512, "top": 50}

def scores(query, texts, batch_size=4):
    miss = [t for t in texts if (state["ml"], query, t) not in cache]
    if miss:
        t0 = time.time()
        for t, s in zip(miss, orig_scores(query, miss, batch_size=4)):
            cache[(state["ml"], query, t)] = float(s)
        tm = timing.setdefault(state["ml"], [0.0, 0]); tm[0] += time.time() - t0; tm[1] += len(miss)
    import numpy as np
    return np.array([cache[(state["ml"], query, t)] for t in texts], dtype=np.float32)

rr.scores = scores
rr.rerank = lambda q, o, b, keep_first=0: orig_rerank(q, o, b, keep_first, top=state["top"])
k = 100
for ml in (512, 256):
    state["ml"] = ml
    rr.model().max_length = ml
    for base in ("dense", "hybrid", "ladr_adaptive", "bm25_word"):
        for top in (50, 30, 20, 10):
            state["top"] = top
            name = f"{base}+rerank{top}_{ml}.structure"
            lines = []
            for q in qs:
                r = search(q["text"], base, k=k, strategy="structure", rerank=True)
                lines += [f"{q['query_id']} Q0 {x.source_id} {x.rank} {k + 1 - x.rank} {name}" for x in r.results]
            (out / f"{name}.trec").write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(name, flush=True)
    print("TIMING", ml, json.dumps({"seconds": timing[ml][0], "pairs": timing[ml][1],
                                    "s_per_pair": timing[ml][0] / timing[ml][1]}), flush=True)
print("JOB DONE")

"""LADR: Lexically-Accelerated Dense Retrieval (Kulkarni, MacAvaney, Goharian, Frieder, SIGIR 2023).

Instead of scoring every chunk vector (exhaustive dense search), LADR scores only
  R0  the top-n BM25 chunks (lexical seeds), and
  their neighbours in a precomputed chunk proximity graph (the k nearest chunks by the same dense model).
- proactive: score R0 + neighbours(R0) once (Algorithm 1)
- adaptive:  score R0, then repeatedly score the neighbours of the current top-c until no new chunk appears (Algorithm 2)

Build the graph once after `embed`:  python -m govkh.ladr build    (exact kNN on the GPU, k = 128)
Compare with exhaustive dense search: python -m govkh.ladr bench
Search uses retrieval.search(method="ladr" | "ladr_adaptive").
"""
from __future__ import annotations

import argparse
import json
import time
from functools import lru_cache

import numpy as np

from . import config, dense

GRAPH_K = 128          # neighbours stored per chunk (paper default)
SEEDS = 200            # n: BM25 seed chunks (bench: best top-10 agreement with exhaustive dense)
NEIGHBOURS = 128       # k used at query time (<= GRAPH_K)
DEPTH = 20             # c: adaptive exploration depth
SEED_METHOD = "bm25_word"


def graph_path(strategy: str = "structure", name: str = config.EMBED_MODEL):
    vec_p, _, _ = dense.paths(strategy, name)
    return vec_p.with_name(vec_p.stem + f".knn{GRAPH_K}.npy")


def build(strategy: str = "structure", name: str = config.EMBED_MODEL, block: int = 1024) -> dict:
    """Exact k-nearest-neighbour graph over all chunk vectors (cosine = dot product on normalised vectors)."""
    import torch
    d = dense.get(strategy, name)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m = torch.from_numpy(d.matrix.astype(np.float16)).to(dev)
    if dev == "cpu":
        m = m.float()
    n = len(m)
    out = np.empty((n, GRAPH_K), dtype=np.int32)
    t0 = time.time()
    for i in range(0, n, block):
        sims = m[i:i + block] @ m.T                       # block x n
        sims[torch.arange(len(sims)), torch.arange(i, i + len(sims))] = -2  # not your own neighbour
        out[i:i + block] = torch.topk(sims, GRAPH_K, dim=1).indices.cpu().numpy()
        if (i // block) % 50 == 0:
            print(f"knn {i + len(sims)}/{n} ({time.time() - t0:.0f}s)", flush=True)
    p = graph_path(strategy, name)
    np.save(p, out)
    return {"file": str(p), "chunks": n, "k": GRAPH_K, "seconds": round(time.time() - t0, 1), "bytes": p.stat().st_size}


@lru_cache(maxsize=2)
def graph(strategy: str = "structure", name: str = config.EMBED_MODEL) -> np.ndarray:
    p = graph_path(strategy, name)
    if not p.exists():
        raise FileNotFoundError(f"no LADR graph at {p} (run `python -m govkh.ladr build`)")
    return np.load(p, mmap_mode="r")


def _score(matrix, qvec, rows: np.ndarray, dmask) -> np.ndarray:
    s = matrix[rows] @ qvec
    return np.where(dmask[rows] > 0, s, -2.0) if dmask is not None else s


def search(qvec: np.ndarray, seed_rows: np.ndarray, strategy: str = "structure", n_out: int = 100,
           adaptive: bool = False, k: int = NEIGHBOURS, depth: int = DEPTH, dmask: np.ndarray | None = None,
           stats: dict | None = None):
    """seed_rows and the result are dense-matrix row numbers. Returns (rows, scores) best first."""
    d, g = dense.get(strategy), graph(strategy)
    seeds = np.unique(seed_rows)
    if not adaptive:
        cand = np.unique(np.concatenate([seeds, g[seeds, :k].ravel()]))
        sc = _score(d.matrix, qvec, cand, dmask)
        rounds = 1
    else:
        scored: dict[int, float] = dict(zip(seeds.tolist(), _score(d.matrix, qvec, seeds, dmask).tolist()))
        rounds = 0
        while True:
            rounds += 1
            top = np.fromiter(sorted(scored, key=scored.get, reverse=True)[:depth], dtype=np.int64)
            nb = np.unique(g[top, :k].ravel())
            new = nb[~np.isin(nb, np.fromiter(scored, dtype=np.int64))]
            if not len(new):
                break
            scored.update(zip(new.tolist(), _score(d.matrix, qvec, new, dmask).tolist()))
        cand = np.fromiter(scored, dtype=np.int64)
        sc = np.fromiter(scored.values(), dtype=np.float32)
    if stats is not None:
        stats.update(scored=len(cand), rounds=rounds)
    keep = sc > -2.0
    cand, sc = cand[keep], sc[keep]
    order = np.argsort(-sc, kind="stable")[:n_out]
    return cand[order], sc[order]


def bench(strategy: str = "structure", split: str = "dev", n_out: int = 100) -> dict:
    """LADR vs exhaustive dense on the dev queries: overlap of the top 100 chunks, vectors scored, retrieval time
    (query encoding excluded, as in the paper; it is the same for every method)."""
    from . import retrieval
    from .runs import read_queries
    qs = read_queries(split=split)
    d = dense.get(strategy)
    dense_of_lex = retrieval._dense_of_lexical(strategy)
    graph(strategy)  # load outside the timer
    qv = dense.encode([q["text"] for q in qs], query=True, batch_size=8)
    out = {}
    configs = [("exhaustive", None)] + [(f"proactive n={n} k={k}", dict(adaptive=False, k=k, seeds=n))
                                        for n, k in ((50, 32), (100, 64), (200, 128))] + \
              [(f"adaptive n={n} k={k} c={c}", dict(adaptive=True, k=k, seeds=n, depth=c))
               for n, k, c in ((100, 64, 10), (100, 64, 20), (200, 128, 20))]
    exact = {}
    for label, cfg in configs:
        times, scored, overlap, rbo_ = [], [], [], []
        for i, q in enumerate(qs):
            if cfg is None:
                t = time.perf_counter()
                rows, _ = d.exact(qv[i], n_out)
                times.append(time.perf_counter() - t)
                exact[q["query_id"]] = rows
                scored.append(len(d.matrix))
                continue
            t = time.perf_counter()
            lrows, _ = retrieval._lexical(SEED_METHOD, q["text"], strategy, cfg["seeds"], None)
            seeds = dense_of_lex[lrows]
            st: dict = {}
            rows, _ = search(qv[i], seeds[seeds >= 0], strategy, n_out, cfg["adaptive"], cfg["k"],
                             cfg.get("depth", DEPTH), stats=st)
            times.append(time.perf_counter() - t)
            scored.append(st["scored"])
            ex = exact[q["query_id"]]
            overlap.append(len(set(rows[:10].tolist()) & set(ex[:10].tolist())) / 10)
            rbo_.append(rbo(rows.tolist(), ex.tolist()))
        out[label] = {"ms_p50": round(1000 * float(np.median(times)), 1), "ms_mean": round(1000 * float(np.mean(times)), 1),
                      "vectors_scored": int(np.mean(scored)),
                      "top10_overlap_with_exhaustive": round(float(np.mean(overlap)), 3) if overlap else 1.0,
                      "rbo_0.99": round(float(np.mean(rbo_)), 3) if rbo_ else 1.0}
        print(label, json.dumps(out[label]), flush=True)
    return out


def rbo(a: list, b: list, p: float = 0.99) -> float:
    """Rank-biased overlap (extrapolated) between two rankings, as used in the LADR paper."""
    k = min(len(a), len(b))
    if not k:
        return 0.0
    sa, sb, x, s = set(), set(), 0, 0.0
    for d in range(1, k + 1):
        sa.add(a[d - 1]); sb.add(b[d - 1])
        x = len(sa & sb)
        s += x / d * p ** d
    return float(x / k * p ** k + (1 - p) / p * s)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "bench"])
    ap.add_argument("--strategy", default="structure")
    a = ap.parse_args()
    print(json.dumps(build(a.strategy) if a.cmd == "build" else bench(a.strategy), indent=1))

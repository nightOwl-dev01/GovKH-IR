# LADR: Lexically-Accelerated Dense Retrieval (2026-11-29)

Kulkarni, MacAvaney, Goharian, Frieder, *Lexically-Accelerated Dense Retrieval*, SIGIR 2023
(`docs/Lexically-Accelerated Dense Retrieval.pdf`). Code: `backend/govkh/ladr.py`; search methods `ladr`
(proactive) and `ladr_adaptive`; tests `backend/tests/test_ladr.py`.

## How it works here

Exhaustive dense search scores all 294,606 chunk vectors (EmbeddingGemma 2, 768-dim) for every query. LADR scores
only:

- **R0:** the top *n* BM25 (`bm25_word`) chunks, and
- their neighbours in a **chunk proximity graph**: each chunk's *k* nearest chunks by the same dense model.
- **Proactive** scores R0 plus the neighbours of R0 once. **Adaptive** scores R0, then keeps scoring the neighbours of
  the current top *c* until no new chunk appears (multi-hop).

The graph is built once after `embed`: `python -m govkh.ladr build` (exact 128-NN on the GPU: **95 s**, 151 MB int32).
The query vector is encoded as usual; only the scoring step changes.

## Efficiency vs exhaustive dense (`python -m govkh.ladr bench`, 40 dev queries)

Retrieval time excludes query encoding (same for every method, as in the paper) and includes the BM25 seed search.
CPU numpy scoring, a GPU training job running on the same machine. Overlap and RBO are against exhaustive dense.

| Configuration | Vectors scored | Time p50 (ms) | Top-10 overlap | RBO (p = 0.99) |
|---|---|---|---|---|
| Exhaustive dense | 294,606 | 54.5 | 1.000 | 1.000 |
| Proactive n=50 k=32 | 819 | 17.4 | 0.700 | 0.557 |
| Proactive n=100 k=64 | 2,752 | 45.0 | 0.762 | 0.686 |
| Proactive n=200 k=128 | 8,788 | 94.9 | 0.830 | 0.796 |
| Adaptive n=100 k=64 c=10 | 518 | 23.5 | 0.873 | 0.748 |
| Adaptive n=100 k=64 c=20 | 870 | 24.6 | 0.905 | 0.801 |
| **Adaptive n=200 k=128 c=20 (default)** | **1,642** | **25.4** | **0.958** | **0.890** |

As in the paper, adaptive beats proactive at every budget: it spends its scoring on the neighbourhood of the best
chunks found so far instead of on every seed. The default scores 0.56% of the vectors, in half the time.

Proactive n=100 and the exhaustive run had one slow outlier each (memory pressure from the other job); the p50 is the
fair figure.

## Effectiveness (E1 dev, `results/working.dev.md`)

The pool now includes the dense, hybrid and LADR runs (depth 20, 2,526 judged pairs; 712 new model pre-labels in
`labels/working.claude.r2.jsonl`). No run has an unjudged document in its top 10.

| Run | nDCG@10 | Recall@50 | MRR | en nDCG@10 | km nDCG@10 |
|---|---|---|---|---|---|
| **ladr_adaptive** | **0.678** | **0.914** | **0.761** | **0.564** | **0.781** |
| dense (exhaustive) | 0.667 | 0.910 | 0.748 | 0.557 | 0.767 |
| ladr (proactive, n=200 k=128) | 0.616 | 0.815 | 0.692 | 0.442 | 0.773 |
| hybrid (RRF bm25_word + dense) | 0.596 | 0.876 | 0.707 | 0.396 | 0.777 |
| bm25_word | 0.501 | 0.627 | 0.623 | 0.259 | 0.720 |

Paired t-test against `ladr_adaptive`: dense p = 0.10 (tie), hybrid p = 0.006, proactive LADR p = 0.02, BM25 p < 0.001.

- **Adaptive LADR matches exhaustive dense** (slightly higher, not significant) while scoring 0.56% of the vectors.
  The paper reports the same effect: the BM25 seeds pull in lexically exact matches that pure dense ranks lower.
- **Proactive LADR loses English queries** (0.44 vs 0.56): English BM25 seeds are poor (BM25 en nDCG 0.26), and one
  hop from poor seeds does not reach the right chunks. Adaptive recovers by walking several hops.
- **Hybrid RRF is now below dense.** With the full pool, fusing in BM25 hurts English queries (0.40 vs 0.56) and
  barely helps Khmer. RRF weights or a language-dependent fusion are worth trying (task 3.9).

All grades are unchecked model pre-labels until the team's review (task 4.7) is imported.

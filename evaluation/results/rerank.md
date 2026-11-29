# Cross-encoder reranking (task 3.12, experiment E4, 2026-11-29)

`search(..., rerank=True)` scores (query, context header + best chunk) with `BAAI/bge-reranker-v2-m3` for the first
RERANK_TOP documents of the first-stage ranking and reorders them; exact reference matches stay first. Code:
`backend/govkh/rerank.py`. 40 dev queries, nDCG@10 on the full pool (`qrels/working.qrels`, model pre-labels; every
document in every reranked top 10 is judged).

## Speed on the GTX 1650

| Setting | Time to score 50 passages (512 tokens) |
|---|---|
| float16 (first attempt) | 46.6 s |
| float32 layers, float16 word-embedding table | 9.3 s |

On this card float16 matrix multiplication runs at 0.34 TFLOPS against 1.8 TFLOPS for float32, so half precision
is 5x slower. The full float32 model (2.2 GB) does not fit next to the other GPU jobs, but 1 GB of it is the
250k-word embedding table, which is only looked up: that table stays float16, the layers run float32 (1.8 GB peak).
Measured cost: 0.16 s per passage at 512 tokens, 0.095 s at 256.

## Sweep: rerank depth x passage length

Cross-encoder scores were computed once and reused for every depth (`backend/rerank_sweep.py`, run files in
`evaluation/runs/working/rerank_variants/`, kept out of the pool). p = paired t-test against the first stage.

| First stage | Rerank top / tokens | All | en (19) | km (21) | current_version (4) | p | Rerank cost / query |
|---|---|---|---|---|---|---|---|
| dense | none | 0.654 | 0.534 | 0.762 | 0.514 | – | – |
| dense | 50 / 512 | 0.683 | 0.606 | 0.753 | 0.347 | 0.27 | 8.0 s |
| dense | 30 / 512 | 0.689 | 0.608 | 0.763 | 0.339 | 0.17 | 4.8 s |
| dense | 20 / 512 | 0.685 | 0.586 | 0.775 | 0.369 | 0.20 | 3.2 s |
| dense | 20 / 256 | 0.688 | 0.595 | 0.771 | 0.424 | 0.15 | 1.9 s |
| dense | **10 / 256** | **0.693** | 0.587 | **0.789** | **0.506** | **0.003** | **1.0 s** |
| hybrid | none | 0.665 | 0.534 | 0.783 | 0.502 | – | – |
| hybrid | 50 / 512 | 0.665 | 0.595 | 0.728 | 0.352 | 1.00 | 8.0 s |
| hybrid | **10 / 256** | **0.683** | 0.578 | 0.779 | 0.505 | 0.14 | 1.0 s |
| ladr_adaptive | none | 0.664 | 0.541 | 0.776 | 0.514 | – | – |
| ladr_adaptive | 50 / 512 | 0.678 | 0.625 | 0.726 | 0.328 | 0.64 | 8.0 s |
| ladr_adaptive | **10 / 256** | **0.694** | 0.597 | 0.781 | 0.506 | 0.05 | 1.0 s |
| bm25_word | none | 0.492 | 0.246 | 0.716 | 0.441 | – | – |
| bm25_word | 10 / 256 | 0.487 | 0.243 | 0.708 | 0.431 | 0.58 | 1.0 s |

A variant that reranked English queries only (deep reranking helps English most) reached 0.688–0.704 overall but
needs a language rule and costs 8 s on English queries; it was not kept.

## Findings

- **Deep reranking helps English and hurts the rest.** Reranking the top 50 raised English nDCG@10 by 0.06–0.08
  but lowered Khmer by 0.01–0.05 and `current_version` queries by 0.15–0.19: the cross-encoder cannot see dates, so
  it promotes older versions that read just as relevant, and pulls them up from ranks 11–50.
- **Shallow reranking keeps the gains and drops the losses.** Reranking only the first-stage top 10 cannot bring in
  new documents, it fixes their order: MRR 0.748 → 0.821 for dense, Khmer and `current_version` no longer drop.
- **256 tokens is enough.** Passages are the best chunk with its header; at 256 tokens quality is equal or better
  and scoring is 40% faster.
- **The reranker cannot fix a weak first stage.** bm25_word + rerank does not improve: when BM25's top 10 misses the
  relevant documents, reordering it does not help.
- Caveats: 40 queries, 32 variants compared on the same dev split (the p = 0.003 for dense is optimistic after that
  many comparisons), and the judgments are unchecked model pre-labels until the team review (task 4.7).

## Decision

`RERANK_TOP = 10`, `rerank.MAX_LENGTH = 256` (frozen before the test split). Official dev runs with these defaults
(`*+rerank.structure.trec`, `working.dev.md`):

| Run | nDCG@10 | MRR | p50 / p95 latency (query encoding on CPU) |
|---|---|---|---|
| ladr_adaptive + rerank | 0.694 | 0.812 | 2.9 / 4.2 s |
| dense + rerank | 0.693 | 0.821 | 2.5 / 3.7 s |
| hybrid + rerank | 0.683 | 0.840 | 2.7 / 3.8 s |

The reranker is an option in the UI ("rerank results", about +1 s); the default search stays hybrid without
reranking until the test split confirms the gain. RQ4 answer on dev: a cross-encoder over the top 10 improves
dense nDCG@10 by about 0.04 and MRR by 0.07 at about 1 s per query on this hardware.

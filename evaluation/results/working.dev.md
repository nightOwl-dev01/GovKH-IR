# Evaluation results: snapshot `working`, split `dev`

Qrels: `evaluation/qrels/working.qrels`. Queries with at least one document graded >= 2: 40 of 40 (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade >= 2 as relevant. Judgments are unchecked model pre-labels (assessor claude-opus-5-5, from title/metadata cards) until the team verifies them (task 4.7).

## Overall (n = 40)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| ladr_adaptive.structure | 0.678 | 0.914 | 0.761 | 0.380 | 0.597 |
| dense.structure | 0.667 | 0.910 | 0.748 | 0.375 | 0.584 |
| ladr.structure | 0.616 | 0.815 | 0.692 | 0.340 | 0.531 |
| hybrid.structure | 0.596 | 0.876 | 0.707 | 0.305 | 0.516 |
| bm25_word.structure | 0.501 | 0.627 | 0.623 | 0.265 | 0.442 |
| bm25_trigram.structure | 0.499 | 0.582 | 0.570 | 0.290 | 0.423 |
| bm25_word.fixed | 0.479 | 0.589 | 0.608 | 0.250 | 0.423 |
| tfidf.structure | 0.478 | 0.628 | 0.552 | 0.250 | 0.392 |
| tfidf.fixed | 0.429 | 0.573 | 0.479 | 0.220 | 0.342 |
| boolean.structure | 0.301 | 0.326 | 0.446 | 0.190 | 0.289 |
| boolean.fixed | 0.268 | 0.303 | 0.411 | 0.175 | 0.251 |
| bm25_nosplit.structure | 0.261 | 0.311 | 0.333 | 0.135 | 0.247 |

## Paired t-test on nDCG@10 against `ladr_adaptive.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0000 (significant)
- `bm25_trigram.structure`: p = 0.0003 (significant)
- `bm25_word.fixed`: p = 0.0002 (significant)
- `bm25_word.structure`: p = 0.0006 (significant)
- `boolean.fixed`: p = 0.0000 (significant)
- `boolean.structure`: p = 0.0000 (significant)
- `dense.structure`: p = 0.0990
- `hybrid.structure`: p = 0.0064 (significant)
- `ladr.structure`: p = 0.0210 (significant)
- `tfidf.fixed`: p = 0.0000 (significant)
- `tfidf.structure`: p = 0.0000 (significant)

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=4) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=5) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| ladr_adaptive.structure | 0.654 | 0.639 | 0.524 | 0.660 | 0.880 | 0.751 | 0.643 | 0.654 | 0.637 |
| dense.structure | 0.654 | 0.660 | 0.524 | 0.652 | 0.863 | 0.722 | 0.632 | 0.639 | 0.615 |
| ladr.structure | 0.681 | 0.347 | 0.470 | 0.540 | 0.881 | 0.722 | 0.576 | 0.627 | 0.615 |
| hybrid.structure | 0.638 | 0.452 | 0.453 | 0.489 | 0.812 | 0.717 | 0.532 | 0.646 | 0.547 |
| bm25_word.structure | 0.669 | 0.214 | 0.447 | 0.355 | 0.660 | 0.668 | 0.326 | 0.595 | 0.513 |
| bm25_trigram.structure | 0.619 | 0.159 | 0.456 | 0.338 | 0.575 | 0.668 | 0.407 | 0.630 | 0.571 |
| bm25_word.fixed | 0.631 | 0.229 | 0.414 | 0.351 | 0.489 | 0.680 | 0.338 | 0.605 | 0.526 |
| tfidf.structure | 0.590 | 0.150 | 0.530 | 0.231 | 0.656 | 0.664 | 0.354 | 0.524 | 0.534 |
| tfidf.fixed | 0.599 | 0.086 | 0.483 | 0.312 | 0.443 | 0.496 | 0.340 | 0.609 | 0.451 |
| boolean.structure | 0.167 | 0.110 | 0.166 | 0.225 | 0.664 | 0.396 | 0.197 | 0.248 | 0.457 |
| boolean.fixed | 0.167 | 0.138 | 0.153 | 0.227 | 0.500 | 0.305 | 0.192 | 0.238 | 0.451 |
| bm25_nosplit.structure | 0.472 | 0.070 | 0.257 | 0.000 | 0.662 | 0.238 | 0.030 | 0.272 | 0.305 |

## nDCG@10 by language

| Run | en (n=19) | km (n=21) |
|---|---|---|
| ladr_adaptive.structure | 0.564 | 0.781 |
| dense.structure | 0.557 | 0.767 |
| ladr.structure | 0.442 | 0.773 |
| hybrid.structure | 0.396 | 0.777 |
| bm25_word.structure | 0.259 | 0.720 |
| bm25_trigram.structure | 0.223 | 0.749 |
| bm25_word.fixed | 0.256 | 0.681 |
| tfidf.structure | 0.247 | 0.687 |
| tfidf.fixed | 0.246 | 0.595 |
| boolean.structure | 0.058 | 0.521 |
| boolean.fixed | 0.056 | 0.459 |
| bm25_nosplit.structure | 0.288 | 0.236 |

## Latency per query (ms, from search_runs; first-load time included)

| Run | p50 | p95 |
|---|---|---|
| bm25_nosplit.structure | 52.5 | 188.7 |
| bm25_trigram.structure | 90.7 | 263.9 |
| bm25_word.fixed | 81.3 | 277.0 |
| bm25_word.structure | 70.1 | 349.3 |
| boolean.fixed | 34.9 | 567.0 |
| boolean.structure | 35.3 | 523.1 |
| dense.structure | 500.4 | 950.1 |
| hybrid.structure | 408.6 | 717.2 |
| ladr.structure | 870.4 | 2191.1 |
| ladr_adaptive.structure | 626.2 | 1070.0 |
| tfidf.fixed | 93.4 | 224.6 |
| tfidf.structure | 79.2 | 244.2 |

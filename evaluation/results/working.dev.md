# Evaluation results: snapshot `working`, split `dev`

Qrels: `evaluation/qrels/working.qrels`. Queries with at least one document graded >= 2: 40 of 40 (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade >= 2 as relevant. Judgments are unchecked model pre-labels (assessor claude-opus-5-5, from title/metadata cards) until the team verifies them (task 4.7).

## Overall (n = 40)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| ladr_adaptive+rerank.structure | 0.694 | 0.914 | 0.812 | 0.400 | 0.627 |
| dense+rerank.structure | 0.693 | 0.898 | 0.821 | 0.400 | 0.629 |
| hybrid+rerank.structure | 0.683 | 0.862 | 0.840 | 0.405 | 0.610 |
| hybrid.structure | 0.665 | 0.862 | 0.775 | 0.375 | 0.580 |
| ladr_adaptive.structure | 0.664 | 0.914 | 0.761 | 0.380 | 0.581 |
| dense.structure | 0.654 | 0.895 | 0.748 | 0.375 | 0.567 |
| ladr.structure | 0.604 | 0.802 | 0.692 | 0.340 | 0.516 |
| bm25_word.structure | 0.492 | 0.613 | 0.623 | 0.265 | 0.430 |
| bm25_trigram.structure | 0.490 | 0.570 | 0.570 | 0.290 | 0.409 |
| bm25_word+rerank.structure | 0.487 | 0.613 | 0.633 | 0.265 | 0.425 |
| bm25_word.fixed | 0.470 | 0.577 | 0.608 | 0.250 | 0.411 |
| tfidf.structure | 0.469 | 0.613 | 0.552 | 0.250 | 0.378 |
| tfidf.fixed | 0.420 | 0.557 | 0.479 | 0.220 | 0.328 |
| boolean.structure | 0.299 | 0.329 | 0.446 | 0.190 | 0.289 |
| boolean.fixed | 0.266 | 0.306 | 0.411 | 0.175 | 0.250 |
| bm25_nosplit.structure | 0.253 | 0.297 | 0.333 | 0.135 | 0.234 |

## Paired t-test on nDCG@10 against `ladr_adaptive+rerank.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0000 (significant)
- `bm25_trigram.structure`: p = 0.0001 (significant)
- `bm25_word+rerank.structure`: p = 0.0001 (significant)
- `bm25_word.fixed`: p = 0.0000 (significant)
- `bm25_word.structure`: p = 0.0002 (significant)
- `boolean.fixed`: p = 0.0000 (significant)
- `boolean.structure`: p = 0.0000 (significant)
- `dense+rerank.structure`: p = 0.9422
- `dense.structure`: p = 0.0208 (significant)
- `hybrid+rerank.structure`: p = 0.3645
- `hybrid.structure`: p = 0.0659
- `ladr.structure`: p = 0.0067 (significant)
- `ladr_adaptive.structure`: p = 0.0504
- `tfidf.fixed`: p = 0.0000 (significant)
- `tfidf.structure`: p = 0.0000 (significant)

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=4) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=5) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| ladr_adaptive+rerank.structure | 0.655 | 0.683 | 0.506 | 0.685 | 0.846 | 0.764 | 0.706 | 0.696 | 0.643 |
| dense+rerank.structure | 0.641 | 0.709 | 0.506 | 0.679 | 0.895 | 0.753 | 0.677 | 0.679 | 0.638 |
| hybrid+rerank.structure | 0.638 | 0.711 | 0.505 | 0.734 | 0.834 | 0.714 | 0.685 | 0.671 | 0.615 |
| hybrid.structure | 0.620 | 0.661 | 0.502 | 0.641 | 0.879 | 0.723 | 0.665 | 0.639 | 0.593 |
| ladr_adaptive.structure | 0.636 | 0.621 | 0.514 | 0.655 | 0.870 | 0.712 | 0.629 | 0.654 | 0.633 |
| dense.structure | 0.636 | 0.641 | 0.514 | 0.646 | 0.853 | 0.682 | 0.618 | 0.639 | 0.611 |
| ladr.structure | 0.663 | 0.340 | 0.464 | 0.534 | 0.871 | 0.682 | 0.563 | 0.627 | 0.611 |
| bm25_word.structure | 0.654 | 0.214 | 0.441 | 0.352 | 0.660 | 0.629 | 0.317 | 0.595 | 0.511 |
| bm25_trigram.structure | 0.603 | 0.159 | 0.453 | 0.333 | 0.575 | 0.628 | 0.396 | 0.630 | 0.569 |
| bm25_word+rerank.structure | 0.656 | 0.203 | 0.431 | 0.366 | 0.598 | 0.644 | 0.324 | 0.597 | 0.512 |
| bm25_word.fixed | 0.616 | 0.229 | 0.408 | 0.348 | 0.489 | 0.641 | 0.329 | 0.605 | 0.525 |
| tfidf.structure | 0.575 | 0.150 | 0.523 | 0.229 | 0.655 | 0.624 | 0.345 | 0.524 | 0.531 |
| tfidf.fixed | 0.584 | 0.086 | 0.477 | 0.308 | 0.443 | 0.457 | 0.330 | 0.609 | 0.448 |
| boolean.structure | 0.167 | 0.110 | 0.166 | 0.222 | 0.664 | 0.396 | 0.189 | 0.248 | 0.457 |
| boolean.fixed | 0.167 | 0.138 | 0.153 | 0.224 | 0.500 | 0.305 | 0.183 | 0.238 | 0.451 |
| bm25_nosplit.structure | 0.457 | 0.070 | 0.251 | 0.000 | 0.662 | 0.199 | 0.029 | 0.272 | 0.302 |

## nDCG@10 by language

| Run | en (n=19) | km (n=21) |
|---|---|---|
| ladr_adaptive+rerank.structure | 0.597 | 0.781 |
| dense+rerank.structure | 0.587 | 0.789 |
| hybrid+rerank.structure | 0.578 | 0.779 |
| hybrid.structure | 0.534 | 0.783 |
| ladr_adaptive.structure | 0.541 | 0.776 |
| dense.structure | 0.534 | 0.762 |
| ladr.structure | 0.423 | 0.768 |
| bm25_word.structure | 0.246 | 0.716 |
| bm25_trigram.structure | 0.210 | 0.744 |
| bm25_word+rerank.structure | 0.243 | 0.708 |
| bm25_word.fixed | 0.243 | 0.676 |
| tfidf.structure | 0.233 | 0.683 |
| tfidf.fixed | 0.232 | 0.590 |
| boolean.structure | 0.058 | 0.518 |
| boolean.fixed | 0.056 | 0.457 |
| bm25_nosplit.structure | 0.274 | 0.234 |

## Latency per query (ms, from search_runs; first-load time included)

| Run | p50 | p95 |
|---|---|---|
| bm25_nosplit.structure | 52.5 | 188.7 |
| bm25_trigram.structure | 90.7 | 263.9 |
| bm25_word+rerank.structure | 1211.5 | 1937.4 |
| bm25_word.fixed | 81.3 | 277.0 |
| bm25_word.structure | 70.1 | 349.3 |
| boolean.fixed | 34.9 | 567.0 |
| boolean.structure | 35.3 | 523.1 |
| dense+rerank.structure | 2522.9 | 3528.3 |
| dense.structure | 500.4 | 950.1 |
| hybrid+rerank.structure | 2721.9 | 3474.6 |
| hybrid.structure | 651.7 | 976.1 |
| ladr.structure | 870.4 | 2191.1 |
| ladr_adaptive+rerank.structure | 2866.2 | 4009.8 |
| ladr_adaptive.structure | 626.2 | 1070.0 |
| tfidf.fixed | 93.4 | 224.6 |
| tfidf.structure | 79.2 | 244.2 |

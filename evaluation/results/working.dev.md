# Evaluation results: snapshot `working`, split `dev`

Qrels: `evaluation/qrels/working.qrels`. Queries with at least one document graded >= 2: 40 of 40 (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade >= 2 as relevant. Judgments are unchecked model pre-labels (assessor claude-opus-5-5, from title/metadata cards) until the team verifies them (task 4.7).

## Overall (n = 40)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| bm25_word.structure | 0.571 | 0.734 | 0.623 | 0.265 | 0.506 |
| bm25_trigram.structure | 0.568 | 0.638 | 0.570 | 0.290 | 0.474 |
| tfidf.structure | 0.553 | 0.746 | 0.552 | 0.250 | 0.446 |
| bm25_word.fixed | 0.546 | 0.680 | 0.608 | 0.250 | 0.487 |
| tfidf.fixed | 0.494 | 0.669 | 0.479 | 0.220 | 0.382 |
| boolean.structure | 0.339 | 0.365 | 0.446 | 0.190 | 0.328 |
| bm25_nosplit.structure | 0.308 | 0.406 | 0.333 | 0.135 | 0.294 |
| boolean.fixed | 0.302 | 0.342 | 0.411 | 0.175 | 0.290 |

## Paired t-test on nDCG@10 against `bm25_word.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0001 (significant)
- `bm25_trigram.structure`: p = 0.8663
- `bm25_word.fixed`: p = 0.3370
- `boolean.fixed`: p = 0.0000 (significant)
- `boolean.structure`: p = 0.0000 (significant)
- `tfidf.fixed`: p = 0.0443 (significant)
- `tfidf.structure`: p = 0.3620

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=4) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=5) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| bm25_word.structure | 0.836 | 0.223 | 0.468 | 0.381 | 0.772 | 0.792 | 0.370 | 0.640 | 0.587 |
| bm25_trigram.structure | 0.786 | 0.166 | 0.465 | 0.360 | 0.675 | 0.790 | 0.462 | 0.676 | 0.650 |
| tfidf.structure | 0.755 | 0.154 | 0.552 | 0.249 | 0.800 | 0.800 | 0.402 | 0.562 | 0.612 |
| bm25_word.fixed | 0.798 | 0.245 | 0.432 | 0.377 | 0.567 | 0.811 | 0.383 | 0.649 | 0.600 |
| tfidf.fixed | 0.762 | 0.089 | 0.500 | 0.334 | 0.521 | 0.627 | 0.388 | 0.653 | 0.515 |
| boolean.structure | 0.191 | 0.110 | 0.166 | 0.239 | 0.773 | 0.483 | 0.231 | 0.251 | 0.516 |
| bm25_nosplit.structure | 0.610 | 0.097 | 0.278 | 0.000 | 0.775 | 0.283 | 0.040 | 0.280 | 0.373 |
| boolean.fixed | 0.191 | 0.138 | 0.153 | 0.241 | 0.575 | 0.392 | 0.225 | 0.240 | 0.507 |

## nDCG@10 by language

| Run | en (n=19) | km (n=21) |
|---|---|---|
| bm25_word.structure | 0.330 | 0.790 |
| bm25_trigram.structure | 0.290 | 0.820 |
| tfidf.structure | 0.329 | 0.756 |
| bm25_word.fixed | 0.329 | 0.743 |
| tfidf.fixed | 0.315 | 0.655 |
| boolean.structure | 0.076 | 0.577 |
| bm25_nosplit.structure | 0.366 | 0.255 |
| boolean.fixed | 0.074 | 0.508 |

## Latency per query (ms, from search_runs; first-load time included)

| Run | p50 | p95 |
|---|---|---|
| bm25_nosplit.structure | 52.5 | 188.7 |
| bm25_trigram.structure | 90.7 | 263.9 |
| bm25_word.fixed | 81.3 | 277.0 |
| bm25_word.structure | 70.1 | 349.3 |
| boolean.fixed | 34.9 | 567.0 |
| boolean.structure | 35.3 | 523.1 |
| tfidf.fixed | 93.4 | 224.6 |
| tfidf.structure | 79.2 | 244.2 |

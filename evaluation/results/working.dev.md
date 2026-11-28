# Evaluation results: snapshot `working`, split `dev`

Qrels: `evaluation/qrels/working.qrels`. Queries with at least one document graded >= 2: 40 of 40 (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade >= 2 as relevant. Judgments are unchecked model pre-labels (assessor claude-opus-5-5, from title/metadata cards) until the team verifies them (task 4.7).

## Overall (n = 40)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| bm25_trigram.structure | 0.560 | 0.638 | 0.570 | 0.300 | 0.463 |
| bm25_word.structure | 0.551 | 0.719 | 0.606 | 0.265 | 0.479 |
| tfidf.structure | 0.544 | 0.721 | 0.535 | 0.255 | 0.432 |
| bm25_word.fixed | 0.526 | 0.669 | 0.591 | 0.250 | 0.460 |
| tfidf.fixed | 0.471 | 0.657 | 0.463 | 0.215 | 0.352 |
| boolean.structure | 0.307 | 0.326 | 0.421 | 0.180 | 0.290 |
| bm25_nosplit.structure | 0.288 | 0.406 | 0.316 | 0.135 | 0.268 |
| boolean.fixed | 0.269 | 0.303 | 0.386 | 0.165 | 0.252 |

## Paired t-test on nDCG@10 against `bm25_trigram.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0003 (significant)
- `bm25_word.fixed`: p = 0.1981
- `bm25_word.structure`: p = 0.6999
- `boolean.fixed`: p = 0.0000 (significant)
- `boolean.structure`: p = 0.0000 (significant)
- `tfidf.fixed`: p = 0.0060 (significant)
- `tfidf.structure`: p = 0.4507

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=4) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=5) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| bm25_trigram.structure | 0.786 | 0.166 | 0.490 | 0.355 | 0.595 | 0.790 | 0.462 | 0.676 | 0.650 |
| bm25_word.structure | 0.836 | 0.223 | 0.463 | 0.377 | 0.615 | 0.792 | 0.370 | 0.640 | 0.587 |
| tfidf.structure | 0.755 | 0.154 | 0.561 | 0.247 | 0.721 | 0.800 | 0.402 | 0.562 | 0.612 |
| bm25_word.fixed | 0.798 | 0.245 | 0.428 | 0.373 | 0.410 | 0.811 | 0.383 | 0.649 | 0.600 |
| tfidf.fixed | 0.762 | 0.089 | 0.493 | 0.330 | 0.351 | 0.627 | 0.388 | 0.653 | 0.515 |
| boolean.structure | 0.191 | 0.110 | 0.166 | 0.235 | 0.514 | 0.482 | 0.231 | 0.251 | 0.516 |
| bm25_nosplit.structure | 0.610 | 0.097 | 0.278 | 0.000 | 0.617 | 0.283 | 0.040 | 0.280 | 0.373 |
| boolean.fixed | 0.191 | 0.138 | 0.153 | 0.237 | 0.316 | 0.392 | 0.225 | 0.240 | 0.507 |

## nDCG@10 by language

| Run | en (n=19) | km (n=21) |
|---|---|---|
| bm25_trigram.structure | 0.269 | 0.824 |
| bm25_word.structure | 0.309 | 0.770 |
| tfidf.structure | 0.308 | 0.757 |
| bm25_word.fixed | 0.308 | 0.723 |
| tfidf.fixed | 0.291 | 0.634 |
| boolean.structure | 0.029 | 0.558 |
| bm25_nosplit.structure | 0.345 | 0.237 |
| boolean.fixed | 0.027 | 0.489 |

## Latency per query (ms, from search_runs; first-load time included)

| Run | p50 | p95 |
|---|---|---|
| bm25_nosplit.structure | 71.5 | 312.9 |
| bm25_trigram.structure | 168.1 | 445.9 |
| bm25_word.fixed | 136.3 | 505.9 |
| bm25_word.structure | 134.3 | 668.4 |
| boolean.fixed | 68.1 | 195.7 |
| boolean.structure | 71.2 | 818.6 |
| tfidf.fixed | 139.5 | 462.4 |
| tfidf.structure | 163.7 | 412.2 |

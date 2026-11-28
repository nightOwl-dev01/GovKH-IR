# Preliminary E1 results: snapshot `working`, dev split, seed documents only

Qrels: only the 40 query seeds (grade 3), because model labelling is blocked (OpenAI account out of credits, 2026-11-28). Any other relevant document counts as non-relevant, so all numbers are lower bounds and only the ordering of methods is meaningful. Replace with `working.dev.md` once `label` and `qrels` have run.

## Overall (n = 40)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| bm25_trigram.structure | 0.427 | 0.625 | 0.373 | 0.110 | 0.373 |
| bm25_word.structure | 0.427 | 0.650 | 0.403 | 0.100 | 0.403 |
| tfidf.structure | 0.418 | 0.650 | 0.373 | 0.090 | 0.373 |
| bm25_word.fixed | 0.398 | 0.625 | 0.374 | 0.095 | 0.374 |
| tfidf.fixed | 0.302 | 0.600 | 0.264 | 0.065 | 0.264 |
| boolean.structure | 0.294 | 0.375 | 0.288 | 0.065 | 0.288 |
| boolean.fixed | 0.231 | 0.350 | 0.212 | 0.055 | 0.212 |
| bm25_nosplit.structure | 0.197 | 0.350 | 0.185 | 0.050 | 0.185 |

## Paired t-test on nDCG@10 against `bm25_trigram.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0008 (significant)
- `bm25_word.fixed`: p = 0.4123
- `bm25_word.structure`: p = 0.9898
- `boolean.fixed`: p = 0.0009 (significant)
- `boolean.structure`: p = 0.0256 (significant)
- `tfidf.fixed`: p = 0.0073 (significant)
- `tfidf.structure`: p = 0.7510

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=4) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=5) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| bm25_trigram.structure | 0.497 | 0.000 | 0.375 | 0.222 | 0.552 | 0.871 | 0.277 | 0.564 | 0.347 |
| bm25_word.structure | 0.589 | 0.000 | 0.408 | 0.250 | 0.500 | 0.877 | 0.200 | 0.552 | 0.358 |
| tfidf.structure | 0.589 | 0.000 | 0.358 | 0.083 | 0.684 | 0.852 | 0.200 | 0.597 | 0.237 |
| bm25_word.fixed | 0.597 | 0.000 | 0.315 | 0.250 | 0.300 | 0.900 | 0.200 | 0.571 | 0.358 |
| tfidf.fixed | 0.500 | 0.000 | 0.172 | 0.089 | 0.300 | 0.700 | 0.100 | 0.563 | 0.180 |
| boolean.structure | 0.097 | 0.000 | 0.250 | 0.250 | 0.400 | 0.600 | 0.200 | 0.400 | 0.347 |
| boolean.fixed | 0.097 | 0.000 | 0.158 | 0.250 | 0.200 | 0.486 | 0.200 | 0.271 | 0.358 |
| bm25_nosplit.structure | 0.500 | 0.000 | 0.158 | 0.000 | 0.500 | 0.300 | 0.000 | 0.126 | 0.158 |

## nDCG@10 by language

| Run | en (n=19) | km (n=21) |
|---|---|---|
| bm25_trigram.structure | 0.171 | 0.659 |
| bm25_word.structure | 0.178 | 0.651 |
| tfidf.structure | 0.199 | 0.617 |
| bm25_word.fixed | 0.184 | 0.592 |
| tfidf.fixed | 0.184 | 0.409 |
| boolean.structure | 0.000 | 0.561 |
| boolean.fixed | 0.000 | 0.440 |
| bm25_nosplit.structure | 0.191 | 0.203 |

# Evaluation results: snapshot `working`, split `dev`

Qrels: `evaluation/qrels/working.qrels`. Queries with at least one document graded >= 2: 38 of 40 (others are excluded). nDCG@10 uses grades 0-3; the other metrics count grade >= 2 as relevant. Judgments: model pre-labels (claude-opus-5-5, from title/metadata cards), replaced by the human grade wherever a team member labelled the pair (task 4.7; the team's agreed grade where two reviewers differed by 2 or more, else the lowest human grade if two did).

## Overall (n = 38)

| Run | ndcg@10 | recall@50 | mrr | precision@5 | map |
|---|---|---|---|---|---|
| ladr_adaptive+rerank.structure | 0.670 | 0.915 | 0.883 | 0.484 | 0.646 |
| ladr_adaptive+rerank+notime.structure | 0.665 | 0.915 | 0.879 | 0.463 | 0.635 |
| hybrid.structure | 0.664 | 0.872 | 0.847 | 0.474 | 0.632 |
| ladr_adaptive.structure | 0.664 | 0.915 | 0.831 | 0.468 | 0.635 |
| dense+rerank.structure | 0.663 | 0.893 | 0.882 | 0.479 | 0.635 |
| dense+rerank+notime.structure | 0.660 | 0.893 | 0.879 | 0.458 | 0.624 |
| dense.structure | 0.657 | 0.893 | 0.830 | 0.463 | 0.624 |
| hybrid+notime.structure | 0.653 | 0.872 | 0.827 | 0.453 | 0.609 |
| hybrid+rerank.structure | 0.653 | 0.854 | 0.866 | 0.453 | 0.605 |
| ladr_adaptive+notime.structure | 0.652 | 0.915 | 0.817 | 0.458 | 0.615 |
| dense+notime.structure | 0.647 | 0.899 | 0.816 | 0.453 | 0.605 |
| ladr.structure | 0.588 | 0.789 | 0.732 | 0.405 | 0.535 |
| bm25_word.structure | 0.509 | 0.639 | 0.702 | 0.374 | 0.483 |
| bm25_word+notime.structure | 0.506 | 0.639 | 0.678 | 0.358 | 0.467 |
| bm25_word.fixed | 0.491 | 0.613 | 0.669 | 0.368 | 0.470 |
| bm25_word+rerank.structure | 0.484 | 0.620 | 0.651 | 0.337 | 0.425 |
| bm25_trigram.structure | 0.484 | 0.602 | 0.628 | 0.347 | 0.429 |
| tfidf.structure | 0.472 | 0.636 | 0.612 | 0.321 | 0.413 |
| tfidf.fixed | 0.451 | 0.570 | 0.578 | 0.316 | 0.381 |
| boolean.structure | 0.269 | 0.302 | 0.450 | 0.226 | 0.260 |
| bm25_nosplit.structure | 0.259 | 0.321 | 0.355 | 0.174 | 0.236 |
| boolean.fixed | 0.251 | 0.278 | 0.413 | 0.216 | 0.230 |

## Paired t-test on nDCG@10 against `ladr_adaptive+rerank.structure` (p < 0.05)

- `bm25_nosplit.structure`: p = 0.0000 (significant)
- `bm25_trigram.structure`: p = 0.0003 (significant)
- `bm25_word+notime.structure`: p = 0.0010 (significant)
- `bm25_word+rerank.structure`: p = 0.0002 (significant)
- `bm25_word.fixed`: p = 0.0003 (significant)
- `bm25_word.structure`: p = 0.0013 (significant)
- `boolean.fixed`: p = 0.0000 (significant)
- `boolean.structure`: p = 0.0000 (significant)
- `dense+notime.structure`: p = 0.1800
- `dense+rerank+notime.structure`: p = 0.4393
- `dense+rerank.structure`: p = 0.2199
- `dense.structure`: p = 0.3128
- `hybrid+notime.structure`: p = 0.2982
- `hybrid+rerank.structure`: p = 0.2829
- `hybrid.structure`: p = 0.6068
- `ladr.structure`: p = 0.0120 (significant)
- `ladr_adaptive+notime.structure`: p = 0.2623
- `ladr_adaptive+rerank+notime.structure`: p = 0.6612
- `ladr_adaptive.structure`: p = 0.6101
- `tfidf.fixed`: p = 0.0000 (significant)
- `tfidf.structure`: p = 0.0001 (significant)

## nDCG@10 by query type

| Run | announcements (n=4) | cross_lingual (n=3) | current_version (n=4) | deadlines (n=4) | exact_lookup (n=5) | fees_time (n=5) | procedure (n=5) | required_documents (n=4) | responsible_office (n=4) |
|---|---|---|---|---|---|---|---|---|---|
| ladr_adaptive+rerank.structure | 0.728 | 0.648 | 0.439 | 0.678 | 0.702 | 0.680 | 0.699 | 0.812 | 0.622 |
| ladr_adaptive+rerank+notime.structure | 0.645 | 0.648 | 0.493 | 0.661 | 0.702 | 0.680 | 0.699 | 0.812 | 0.622 |
| hybrid.structure | 0.684 | 0.641 | 0.523 | 0.618 | 0.673 | 0.668 | 0.736 | 0.782 | 0.624 |
| ladr_adaptive.structure | 0.707 | 0.615 | 0.515 | 0.611 | 0.668 | 0.723 | 0.662 | 0.793 | 0.654 |
| dense+rerank.structure | 0.729 | 0.672 | 0.411 | 0.662 | 0.691 | 0.671 | 0.699 | 0.792 | 0.622 |
| dense+rerank+notime.structure | 0.632 | 0.672 | 0.493 | 0.654 | 0.691 | 0.671 | 0.699 | 0.792 | 0.622 |
| dense.structure | 0.705 | 0.641 | 0.499 | 0.597 | 0.651 | 0.722 | 0.662 | 0.769 | 0.644 |
| hybrid+notime.structure | 0.604 | 0.641 | 0.500 | 0.633 | 0.673 | 0.666 | 0.744 | 0.781 | 0.602 |
| hybrid+rerank.structure | 0.620 | 0.695 | 0.493 | 0.688 | 0.676 | 0.616 | 0.723 | 0.789 | 0.572 |
| ladr_adaptive+notime.structure | 0.627 | 0.615 | 0.498 | 0.603 | 0.668 | 0.722 | 0.666 | 0.799 | 0.632 |
| dense+notime.structure | 0.627 | 0.641 | 0.498 | 0.596 | 0.651 | 0.719 | 0.666 | 0.776 | 0.622 |
| ladr.structure | 0.653 | 0.279 | 0.454 | 0.482 | 0.669 | 0.674 | 0.582 | 0.781 | 0.605 |
| bm25_word.structure | 0.578 | 0.113 | 0.561 | 0.391 | 0.511 | 0.540 | 0.459 | 0.784 | 0.552 |
| bm25_word+notime.structure | 0.589 | 0.113 | 0.513 | 0.394 | 0.511 | 0.540 | 0.459 | 0.784 | 0.552 |
| bm25_word.fixed | 0.558 | 0.113 | 0.430 | 0.397 | 0.489 | 0.529 | 0.466 | 0.773 | 0.569 |
| bm25_word+rerank.structure | 0.599 | 0.081 | 0.476 | 0.412 | 0.468 | 0.523 | 0.422 | 0.774 | 0.514 |
| bm25_trigram.structure | 0.585 | 0.068 | 0.492 | 0.387 | 0.450 | 0.489 | 0.419 | 0.822 | 0.560 |
| tfidf.structure | 0.564 | 0.031 | 0.523 | 0.253 | 0.514 | 0.524 | 0.460 | 0.712 | 0.538 |
| tfidf.fixed | 0.590 | 0.012 | 0.487 | 0.360 | 0.361 | 0.476 | 0.431 | 0.780 | 0.469 |
| boolean.structure | 0.169 | 0.000 | 0.161 | 0.307 | 0.496 | 0.217 | 0.238 | 0.312 | 0.421 |
| bm25_nosplit.structure | 0.380 | 0.145 | 0.275 | 0.016 | 0.525 | 0.228 | 0.060 | 0.360 | 0.303 |
| boolean.fixed | 0.175 | 0.000 | 0.136 | 0.309 | 0.383 | 0.224 | 0.232 | 0.298 | 0.414 |

## nDCG@10 by language

| Run | en (n=18) | km (n=20) |
|---|---|---|
| ladr_adaptive+rerank.structure | 0.621 | 0.714 |
| ladr_adaptive+rerank+notime.structure | 0.595 | 0.729 |
| hybrid.structure | 0.593 | 0.728 |
| ladr_adaptive.structure | 0.593 | 0.728 |
| dense+rerank.structure | 0.615 | 0.706 |
| dense+rerank+notime.structure | 0.591 | 0.722 |
| dense.structure | 0.593 | 0.714 |
| hybrid+notime.structure | 0.560 | 0.737 |
| hybrid+rerank.structure | 0.583 | 0.715 |
| ladr_adaptive+notime.structure | 0.556 | 0.738 |
| dense+notime.structure | 0.560 | 0.725 |
| ladr.structure | 0.441 | 0.721 |
| bm25_word.structure | 0.292 | 0.705 |
| bm25_word+notime.structure | 0.292 | 0.698 |
| bm25_word.fixed | 0.283 | 0.679 |
| bm25_word+rerank.structure | 0.293 | 0.656 |
| bm25_trigram.structure | 0.264 | 0.682 |
| tfidf.structure | 0.274 | 0.651 |
| tfidf.fixed | 0.280 | 0.604 |
| boolean.structure | 0.050 | 0.467 |
| bm25_nosplit.structure | 0.316 | 0.207 |
| boolean.fixed | 0.049 | 0.432 |

## Latency per query (ms, from search_runs; first-load time included)

| Run | p50 | p95 |
|---|---|---|
| bm25_nosplit.structure | 52.5 | 188.7 |
| bm25_trigram.structure | 90.7 | 263.9 |
| bm25_word+notime.structure | 162.1 | 536.1 |
| bm25_word+rerank.structure | 1211.5 | 1937.4 |
| bm25_word.fixed | 209.5 | 506.6 |
| bm25_word.structure | 106.8 | 657.5 |
| boolean.fixed | 34.9 | 567.0 |
| boolean.structure | 35.3 | 523.1 |
| dense+notime.structure | 470.2 | 877.8 |
| dense+rerank+notime.structure | 1829.3 | 2442.1 |
| dense+rerank.structure | 1838.2 | 2456.7 |
| dense.structure | 822.6 | 1384.5 |
| hybrid+notime.structure | 326.8 | 460.5 |
| hybrid+rerank.structure | 2721.9 | 3474.6 |
| hybrid.structure | 745.0 | 1195.9 |
| ladr.structure | 870.4 | 2191.1 |
| ladr_adaptive+notime.structure | 389.9 | 807.0 |
| ladr_adaptive+rerank+notime.structure | 1833.4 | 2278.7 |
| ladr_adaptive+rerank.structure | 1825.2 | 2343.4 |
| ladr_adaptive.structure | 768.3 | 1402.3 |
| tfidf.fixed | 93.4 | 224.6 |
| tfidf.structure | 79.2 | 244.2 |

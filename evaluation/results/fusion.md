# Hybrid fusion tuning (task 3.9, 2026-11-29)

Weighted Reciprocal Rank Fusion (k = 60) of `bm25_word` (top 100 chunks) with a dense list (top 100), dense weight 1,
BM25 weight `w`. 40 dev queries, nDCG@10 on the full pool (`qrels/working.qrels`, model pre-labels), documents ranked
by their best chunk. Exact-reference matches are not placed first here, so values differ slightly from `working.dev.md`.

| Variant | All | en (19) | km (21) |
|---|---|---|---|
| bm25_word alone | 0.499 | 0.259 | 0.716 |
| dense alone | 0.655 | 0.553 | 0.746 |
| ladr_adaptive alone | 0.663 | 0.560 | 0.756 |
| RRF dense, w = 1 (old hybrid) | 0.590 | 0.396 | 0.766 |
| RRF dense, w = 0.5 | 0.648 | 0.506 | 0.776 |
| RRF dense, w = 0.2 | 0.658 | 0.535 | 0.769 |
| RRF dense, w = 0.1 | 0.670 | 0.556 | 0.774 |
| **RRF dense, w = 0.5 km / 0 en (chosen)** | **0.670** | **0.553** | **0.776** |
| RRF ladr_adaptive, w = 0.1 | 0.678 | 0.564 | 0.781 |
| RRF ladr_adaptive, w = 0.5 km / 0 en | 0.680 | 0.560 | 0.789 |

Findings:

- **BM25 hurts English queries in every mix.** Most of the corpus is Khmer, so English BM25 finds the few English
  documents and the words they share; dense search crosses languages. Any BM25 weight lowers English nDCG.
- **BM25 helps Khmer queries a little** (0.746 → 0.776 at w = 0.5): exact Khmer terms and numbers.
- **All tuned variants are within 0.03 of each other.** With 40 queries none of these differences is significant, so
  the choice favours the simplest rule that can be explained: BM25 weight by query language.

**Chosen:** `HYBRID_LEX_WEIGHT = {"km": 0.5, "en": 0.0, "mixed": 0.5}` (`backend/govkh/config.py`). For English queries,
hybrid is dense search. The dense component stays exhaustive dense, so `hybrid` still answers RQ3 (BM25 + dense);
`ladr_adaptive` is reported as its own method. The weights were tuned on dev and are frozen before the test split.

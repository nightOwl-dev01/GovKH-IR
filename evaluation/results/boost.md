# Status and recency boost (task 3.11, RQ5, 2026-11-29)

`search(..., boost=True)` re-sorts the first-stage document ranking by

    score = 1 / (BOOST_K + rank) × status factor × (1 + BOOST_RECENCY × recency)

with recency = (issue year − 2000) / 26, clipped to 0..1 (0 when the year is unknown). Exact reference matches stay
first. Code: `retrieval._boost`; weights: `config.BOOST_*`. Tuned on dev run files (40 queries, 4 of them
`current_version`), nDCG@10 on the full pool.

## Sweep

| Rank curve | Status factors (repealed / amended) | Recency | dense all | dense current_version | hybrid all | hybrid current_version |
|---|---|---|---|---|---|---|
| no boost | – | – | 0.667 | 0.524 | 0.678 | 0.512 |
| k = 60 (flat, RRF-like) | 0.5 / 0.9 | +30% | 0.556 | 0.523 | 0.585 | 0.519 |
| k = 60 | 0.5 / 0.9 | +100% | 0.499 | 0.580 | 0.508 | 0.596 |
| k = 10 | 0.7 / 0.9 | +20% | 0.652 | 0.550 | 0.660 | 0.513 |
| **k = 3 (chosen)** | **0.7 / 0.9** | **+20%** | **0.673** | **0.518** | **0.685** | **0.507** |
| k = 3 | 0.5 / 0.9 | +20% | 0.672 | 0.545 | 0.680 | 0.503 |
| k = 1 | 0.7 / 0.9 | +40% | 0.675 | 0.516 | 0.683 | 0.506 |

## Findings

- **A flat rank curve wrecks the ranking.** With 1/(60 + rank) the top 10 scores differ by under 15%, so a 30%
  recency bonus reorders the whole top 10: overall nDCG drops by 0.11. It helps only `current_version` queries.
- **A steep curve (k = 3) is safe but nearly neutral**: within ±0.01 overall, no reliable gain on the 4
  `current_version` queries. The boost only swaps neighbouring documents.
- **The metadata is too thin to do more.** Of 38,810 searchable documents, 34,527 have status `unknown`, 4,048
  `in_force`, 160 `repealed`, 75 `amended`; a status factor touches almost nothing. Better status coverage (task 2.6
  relations, catalogue status for more sites) is what would make RQ5 measurable.
- Many relevant documents for non-`current_version` queries are old notices marked repealed (e.g. last year's
  deadline extension), so a strong status penalty hurts those queries.

**Decision:** boost stays **off by default** and is offered as an option (UI toggle "prefer current versions"), with
k = 3, repealed × 0.7, amended × 0.9, recency +20%. Frozen before the test split. RQ5 answer on dev: no measurable
effect at the current status coverage.

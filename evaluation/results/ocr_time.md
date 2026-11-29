# Re-OCR of unreadable text and time-aware ranking — dev, 2026-11-29

Two fixes from `error_analysis.md`, measured on the 40 dev queries. nDCG@10 (linear gain) against the same qrels;
every document in every top 10 was judged first (87 new Claude pre-labels, round 4 in
`evaluation/labels/working.claude.r4.jsonl`; 2,982 judged pairs). p = paired t-test over the 40 queries.

## 1. Unreadable text

`error_analysis.md` estimated 1,534 garbled documents with a common-word rule. That rule also flagged short English
press pages (names such as "Samdech Techo" are not common words). Two separate problems were behind it:

| Problem | Documents | Fix |
|---|---|---|
| Khmer typed in legacy fonts (Limon, ABC): the PDF text layer extracts as Latin noise (`iBu3t($nn…`) | 581 PDFs (Constitutional Council, GDT, MPWT, MAFF, laws) | new shape-based check `text.is_garbled` (capitals inside words, symbols mixed in, no vowels); these PDFs are now sent to Tesseract `khm+eng` |
| Khmer UTF-8 read as the Kazakh code page PTCP154 (`бһ‘бҹҶбһ–бҹҗбһҡ` = `ទំព័រ`) | 263 Phnom Penh Capital pages | `text.fix_mojibake` restores the bytes, including 0xA0 bytes the crawler had saved as plain spaces; 1.6 million characters repaired, titles included |

After the rebuild (OCR 6,002 pages in 2 h 25 min beside other jobs; 36,900 new chunks; vectors, BM25 and LADR graph
rebuilt) 2 documents remain garbled and none have mojibake. OCR quality on the 7,373 OCR'd documents: median Khmer
quality 0.996, median Tesseract confidence 74.

| Run | Before | After re-OCR | p |
|---|---|---|---|
| bm25_word | 0.488 | 0.503 | 0.02 |
| hybrid | 0.659 | 0.671 | 0.05 |
| dense | 0.648 | 0.655 | 0.26 |
| ladr_adaptive | 0.659 | 0.661 | 0.59 |
| dense + rerank | 0.688 | 0.688 | 0.87 |
| ladr_adaptive + rerank | 0.689 | 0.693 | 0.67 |

Lexical methods gain most: they could not match the garbled text at all. D023 (Sub-decree 109) goes from 0.52 to
0.82 with ladr+rerank: the reranker now reads the right sub-decree instead of noise. D007's Prakas 1461 is readable
but still ranks 30th for the English query (the cross-lingual problem, cause 3).

## 2. Years and "current" in the query

`retrieval.query_time` reads years (`2025`, `ឆ្នាំ២០២៥`, Buddhist-era `ព.ស. ២៥៦៨`) and "current" words (current,
latest, in force, ដែលកំពុងអនុវត្ត, ថ្មីបំផុត, បច្ចុប្បន្ន, ជាធរមាន). "New" alone does not count ("Khmer New Year",
"new model passport"), nor does a number after "No."/"លេខ". 8 of the 40 dev queries trigger it (D018, D025-D028,
D034, D036, D039).

`retrieval._time_order` reorders the first-stage top 30 before reranking:

1. **Families of look-alikes.** Documents whose titles share character trigrams (Jaccard >= 0.4, numbers and years
   removed) form a family: the yearly minimum-wage prakas, yearly deadline notices. Within a family, the version
   from the asked year (issued that year or the year before, or the year in its title) or, for "current", the
   newest non-repealed version takes the family's best place. This never moves an off-topic document.
2. **A mild factor** on the rank score 1/(10 + rank): x1.5 for a matching year; for "current", x(1 + 0.5 x recency)
   and x0.5 / x0.8 for repealed / amended documents.

A first version without families (x2 for the year, x0.7 for other years) was rejected on the stored runs: it pulled
unrelated documents of the right year above the right instrument (D026, D039 dropped). Settings were chosen on the
stored pre-OCR runs, then checked on the new runs below.

| Run (after re-OCR) | Time queries: off -> on | All dev: off -> on | p (all) |
|---|---|---|---|
| bm25_word | 0.561 -> 0.570 | 0.503 -> 0.505 | 0.69 |
| dense | 0.498 -> 0.555 | 0.655 -> 0.669 | 0.13 |
| hybrid | 0.529 -> 0.576 | 0.671 -> 0.683 | 0.17 |
| ladr_adaptive | 0.503 -> 0.577 | 0.661 -> 0.678 | 0.10 |
| dense + rerank | 0.521 -> 0.521 | 0.688 -> 0.688 | 1.00 |
| ladr_adaptive + rerank | 0.525 -> 0.547 | 0.693 -> 0.697 | 0.67 |

It lifts the first stage by 0.05-0.07 on the time queries; the cross-encoder then reorders the top 10 by topic alone
and keeps only part of the gain. It stays on by default (`search(time_aware=True)`; runs with `+notime` turn it off).
Only 8 dev queries trigger it, so none of these differences is significant; the test split will say more.

## Both together

| Run | Before | Now | p |
|---|---|---|---|
| bm25_word | 0.488 | 0.505 | 0.06 |
| dense | 0.648 | 0.669 | 0.05 |
| hybrid | 0.659 | 0.683 | 0.02 |
| ladr_adaptive | 0.659 | 0.678 | 0.08 |
| dense + rerank | 0.688 | 0.688 | 0.95 |
| ladr_adaptive + rerank | 0.689 | **0.697** | 0.54 |

ladr_adaptive + rerank stays the best setup. ("Before" numbers are slightly below earlier reports because the new
labels add relevant documents to the ideal ranking.)

## Still open

- The time fix depends on `issue_date` (73% of sources). The language-model metadata pass (`enrich --llm`, Gemini) is
  filling numbers, dates and titles for 2,965 file documents; rerun the time-aware runs when it finishes.
- What remains for D025/D028/D034 is cross-lingual: the 2025 wage prakas and the 2023 Law on Taxation are Khmer and
  rank low for the English queries before any reordering.
- Reranking passages with a date header could let the cross-encoder keep the time signal.

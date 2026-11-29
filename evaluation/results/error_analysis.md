# Error analysis on the dev queries (task 4.6, 2026-11-29)

> **Update:** fixes 1 (re-extract garbled text) and 3 (years and "current") are done and measured in `ocr_time.md`.
> The garbled count below (1,534) came from a rule that also flagged English press pages; the real numbers were 581
> legacy-font PDFs and 263 pages with Khmer mojibake.

Scope: the 40 dev queries, the frozen dev runs (`runs/working/`), qrels on 2,895 judged pairs (model pre-labels, no
human labels imported yet). "Best run" is `ladr_adaptive+rerank` (nDCG@10 0.694). Per-query numbers are in the results
dashboard (per-query heatmap) and come from `evaluation/viz/per_query.json`.

## Where the best run fails

Nine queries score below 0.6 on the best run; five below 0.5.

| Query | Type / lang | BM25 | Dense | Best | Main cause |
|---|---|---|---|---|---|
| D025 What is the current minimum wage for garment workers? | current_version / en | 0.30 | 0.17 | **0.08** | Time: the 2025 Prakas No. 214 ranks 17th, below 2017-2019 speeches and the superseded 2019 prakas |
| D034 Water Festival 2025 cancelled | announcements / en | 0.69 | 0.16 | **0.18** | Time: the 2025 circular ranks 13th, below coverage of the 2017 festival |
| D007 What documents do I need for an ordinary passport? | required_documents / en | 0.00 | 0.09 | **0.28** | Unreadable text: the only grade-3 document (Prakas 1461) is a legacy-font PDF and is never retrieved; its amendment ranks 1st but is graded 1 |
| D032 who handles registration of intellectual property marks | responsible_office / en | 0.14 | 0.41 | **0.38** | Cross-lingual: the Khmer notice from the IP department is never retrieved for the English query |
| D028 current law on taxation in Cambodia | current_version / en | 0.06 | 0.30 | **0.40** | Time + cross-lingual: the 2023 Law on Taxation ranks 7th, below finance laws for 2018 and 2025 |
| D019 deadline extension for submitting tax declarations | deadlines / en | 0.00 | 0.33 | 0.51 | Look-alikes: yearly extension notices (2013-2019) all look relevant; the query names no year |
| D023 Sub-decree No. 109 on the Ministry of Interior | exact_lookup / km | 0.83 | 0.83 | 0.52 | Unreadable text + reranker: 4 sub-decrees are numbered 109, so no exact match is pinned; the reranker reads the right one's garbled chunk and drops it below a press item |
| D030 Which office issues construction permits? | responsible_office / en | 0.48 | 0.51 | 0.54 | Look-alikes: four drafts of the Environment Code fill ranks 2-7 |
| D003 customs declaration procedure for imports | procedure / km | 0.51 | 0.52 | 0.56 | Look-alikes: seven GDCE pages share the title "នីតិវិធីប្រតិវេទន៍គយ"; the general ones (grade 1) outrank the import pages (grade 3) |

Every failing query except D003 and D023 is in English, and four of the nine ask for a specific year or "current"
version.

## Cause 1: unreadable text (legacy Khmer fonts)

Many Khmer PDFs were typed in pre-Unicode fonts (Limon, ABC). Their text layer extracts as Latin noise
(`iBu3t($nnYMtunlmnis …`), and OCR was skipped because a text layer exists. Titles come from the web pages and stay
readable, so search finds these documents through the title in the chunk header only.

**1,534 of 30,908 parsed documents (5%) are garbled**, concentrated in the legal sources:

| Site | Garbled | Share |
|---|---|---|
| Constitutional Council (`ccc`) | 107 of 107 | 100% |
| General Department of Taxation (`gdt`) | 104 of 116 | 90% |
| Agriculture (`maff`) | 44 of 79 | 56% |
| Public Works and Transport (`mpwt`) | 502 of 941 | 53% |
| Open Development laws (`odc_laws`) | 157 of 584 | 27% |
| Mines and Energy, Commerce, Health, Customs | 13-52 each | 10-28% |
| Phnom Penh, Council of Ministers press | 500 together | 1-7% |

Effect on retrieval, over the 165 relevant (grade ≥ 2) dev pairs:

| Run | Clean Khmer doc in top 10 | Garbled doc in top 10 | Garbled doc in top 100 |
|---|---|---|---|
| bm25_word | 38% | 9% | 18% |
| dense | 62% | 36% | 73% |
| ladr_adaptive + rerank | 66% | 45% | 82% |

Only 11 of the 165 relevant pairs are garbled, but this is a floor: the pool holds only documents some run retrieved,
and garbled documents are retrieved less, so relevant garbled documents are under-judged. The reranker adds a second
loss: it scores (query, best chunk) and a garbled chunk scores low even when the title is an exact match (D023).

Detection rule used for these counts: the first 6,000 characters have more Latin than Khmer letters, and under 8% of
the Latin words are common English words.

## Cause 2: time and "current version"

Neither the dense model nor the cross-encoder reads dates. A query that names a year (D034 "2025") or asks for the
current instrument (D025, D028) gets documents on the right topic from any year. The status and recency boost
(`boost.md`) cannot repair this: it only reorders near neighbours (k = 3), and 89% of documents have unknown status.
Older versions and press coverage outrank the instrument asked for by 7 to 17 places.

## Cause 3: English queries on a Khmer corpus

| Query language → document language | Pairs | Best run top 10 | BM25 top 10 |
|---|---|---|---|
| Khmer → Khmer | 86 | 73% | 60% |
| English → Khmer | 59 | 54% | 5% |
| English → English | 8 | 88% | 100% |

Dense retrieval makes cross-lingual search possible (BM25 finds 5%), but it still loses about 20 points against
Khmer queries. Short Khmer notices with OCR noise are hit hardest (D032).

## Cause 4: look-alike documents fill the top 10

Several sites publish many near-identical documents: GDCE pages that share one title (D003), successive drafts of
the same code (D030: 4th, 5th, 7th and 10th drafts of the Environment Code), and yearly notices with the same wording
(D019). They crowd out the document a reader needs and use up the ten slots. The MinHash near-duplicate check
(task 1.6) groups byte-similar copies only, not versions of one instrument.

## Label problems found

- D007: Prakas 5067 amends clause 1 of Prakas 1461 on ordinary passports; the rubric makes an amendment of the right
  instrument grade 2, but it is labelled 1. With grade 2 the best run's nDCG@10 on D007 rises from 0.28 to 0.47.
- D019 has a single grade-3 document while seven yearly extension notices are grade 2; the query is ambiguous
  without a year, and reviewers should agree how to grade it.
- These are model pre-labels; the human review (task 4.7) should start with the nine queries above.

## What would fix most, in order

1. **Re-extract the garbled PDFs.** Flag them at parse time (the rule above), then OCR them with Tesseract `khm`
   (already in the pipeline for scanned PDFs) or convert the legacy encoding to Unicode. This touches the tax,
   transport and law collections that citizens ask about most. Then re-chunk, re-index and re-embed only those
   documents.
2. **Rerank on the title when the chunk is garbled.** Until the text is fixed, pass `context_header` alone to the
   cross-encoder for a garbled chunk (fixes the D023 pattern).
3. **Read years in the query.** A year in the query ("2025") becomes a soft filter or strong boost on `issue_date`;
   "current" / "ថ្មីបំផុត" / "កំពុងអនុវត្ត" turns the recency boost on for that query. Filling `issue_date` for more
   sites (enrichment, task 2.6) makes both work.
4. **Group versions and look-alikes.** Show one result per document family (same title and institution, drafts of
   one code, yearly notices) with the others folded under it.
5. **Fix the labels above** during the human review.

Fixes 2 and 3 change retrieval settings that were frozen on dev; if the team adopts them, they are tuned on dev again
and frozen before the test split is run.

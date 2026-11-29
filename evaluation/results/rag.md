# RAG against the model alone (task 4.13, section 12.5) — dev pilot, 2026-11-29

**Pilot on dev, not the final result.** The plan runs this comparison on about 30 test queries. The test queries are
waiting for the team's review, and nothing runs on the test split before that, so this pilot uses the first 30 dev
queries plus 5 questions the corpus cannot answer. Rerun on test with
`python -m govkh rag-eval --split test --limit 30` once the test set is frozen.

## Setup

- **RAG** (`backend/govkh/rag.py`): `ladr_adaptive` with the reranker, top 6 documents, each a window of up to 1,800
  characters of its parent section around the matching chunk, 10,000 characters in all; garbled legacy-font text
  replaced by "title only". The prompt allows only facts from the passages, a `[n]` citation after each sentence, the
  question's language, and an exact refusal sentence. Warnings for repealed or amended cited documents come from
  metadata.
- **No retrieval**: the same model and question, no passages, told to refuse when it does not know.
- **Model**: `gemini-3.1-flash-lite` through Gemini's OpenAI-compatible API, temperature 0.
- **Questions**: D001-D030 (all 9 query types, Khmer and English) and U01-U05 (flight prices, the 2022 World Cup,
  crypto tax in 2030, a 2031 visa fee, café opening hours).
- **Scoring** (rubric from TEAM_TODO 4.13): *correct* 2 = right and answers the question, 1 = partly right or out of
  date, 0 = wrong or no answer; *citation support* = do the cited documents state what the sentences claim;
  *refusal correct* for the unanswerable questions and for any refusal. Judged against the documents in the corpus.
  **The scores are pre-scores by claude-opus-5-5** and need a check by a team member, like the relevance labels.

Files: answers `evaluation/rag/dev.answers.jsonl` (70 rows, both modes, with citations, warnings, tokens, timings);
scored sheet `evaluation/rag/dev.scoring.csv` (one row per question and mode, with a note for every score below 2).

## Results

| | RAG | Model alone |
|---|---|---|
| Answerable questions (30): correct / partly / wrong | **23 / 5 / 2** | 3 / 18 / 9 |
| Score (points out of 60) | **85%** | 40% |
| Answers whose citations support them | 26 yes, 3 partly, 0 no (of 29 answers) | no citations |
| Unanswerable questions refused (5) | **5** | 3 |
| Wrong refusals of answerable questions | 1 (D023) | 0 |
| Median time per answer | 4.2 s (retrieval about 2.5 s + generation) | 1.6 s |
| Median prompt tokens | 4,489 | 98 |

## What the model alone gets wrong

It writes fluent, confident answers that are mostly generic and often wrong in the details a citizen needs:

- invented instruments and forms: "Form PT-CGT" (D009), a 2021 tourism sub-decree numbered 187 (D020);
- wrong dates: Sub-decree 109 dated 2022 instead of 2015 (D023), Sub-decree 205 dated 2023 instead of 2014 (D024);
- wrong amounts and deadlines: a 2026 minimum wage of USD 215 (the prakas says 210, D026), property tax due
  30 September with no extension (the notices extend it to 31 October, D017-D018), passport times that contradict
  Prakas 2077 (D011), a licence fee "as a share of revenue" where Sub-decree 131 sets fixed caps (D014);
- for two unanswerable questions it speculates (U03) or invents opening hours (U05) instead of refusing.

It is right where the fact is famous: the 2019 minimum wage (D021) and the 2023 Law on Taxation (D022, D028).

## Where RAG falls short

- **Out of date (D002, D025):** it answers from the document it was given; when retrieval ranks an older instrument
  first (the 2015 ID-card prakas, the 2019 minimum wage), the answer is correct for that instrument but not current.
  The amended-status warning catches D002; D025's 2019 prakas has no status, so nothing warns.
- **Wrong document (D028):** the 2023 Law on Taxation was not in the top 6, so "the current law on taxation" was
  answered with the 2025 finance law and 2018 salary rates. This is the year/"current" retrieval failure from
  `error_analysis.md`.
- **Wrong refusal (D023):** the right sub-decree is a garbled legacy-font PDF; with only its title the model refused.
- **Thin answers (D013, D016, D022):** the passage window did not contain the number asked for (a price table in an
  annex, the deadline day, the content of a 270-page law).
- **Noise in warnings (D018):** a 2020 deadline notice is "repealed" only because it is old; the warning is correct but
  not useful when the question is about 2020.

All five weaknesses trace back to retrieval or to the corpus, not to the generation step: every RAG answer cited its
passages and stayed within them. The fixes listed in `error_analysis.md` (re-extracting garbled PDFs, reading years
and "current" in the query) would address D023, D025 and D028.

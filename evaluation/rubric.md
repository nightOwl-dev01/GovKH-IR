# Relevance rubric (draft for team agreement, task 4.1)

**Status:** draft written 2026-11-27. The team agrees on it (or edits it) before labelling starts.
Any change after labelling has begun must be dated here, and labels made under the old wording rechecked.

## What is judged

- **Unit:** one *document* (`source_id`) for one query. Judge the whole document, not only the excerpt shown.
  Both chunking strategies share these judgments (PROGRESS.md section 6).
- **Question to ask:** *Would this document help a citizen or official answer this query from an official source?*
- **Language does not matter.** A Khmer document can be fully relevant to an English query, and the reverse.
  This is what the cross-lingual queries test.
- **Status matters for one type only.** For `current_version` queries, a repealed or superseded document is at most
  grade 1 when a newer one exists. For every other type, judge the content and ignore whether it is still in force.
- **Press releases** are judged like any other document: a news item that states the answer is relevant.

## Grades

| Grade | Name | Meaning |
|---|---|---|
| **3** | Highly relevant | Answers the query directly and authoritatively: the instrument, form, notice or procedure itself. A reader needs nothing else. |
| **2** | Relevant | Contains a substantial part of the answer, or is the right instrument but an amendment, annex or implementing text that has to be read with another. |
| **1** | Partially relevant | On the topic and mentions the answer only in passing, or would point the reader to the right document without answering. News about the topic usually lands here. |
| **0** | Not relevant | A different topic, or the query words appear without bearing on the question. Unreadable OCR text counts as 0. |

When torn between two grades, choose the lower one and write a short note.

## Worked examples (from the corpus)

| Query | Document | Grade | Why |
|---|---|---|---|
| D001 នីតិវិធីស្នើសុំអត្តសញ្ញាណប័ណ្ណសញ្ជាតិខ្មែរ | Prakas No. 6375 (Ministry of Interior, 2015) on the procedures and conditions for applying for the Khmer ID card | **3** | It is the procedure itself. |
| D001 (same) | Prakas No. 65 (2016) amending clause 3 of Prakas 6375 | **2** | The right instrument chain, but only one amended clause. |
| D001 (same) | Phnom Penh news: police post runs an ID card drive in Prek Pnov | **1** | On topic and tells you where people go, but no procedure. |
| D001 (same) | Prakas on vehicle registration procedures | **0** | Shares procedure words, different topic. |
| D002 How do I apply for a Khmer national identity card? | Prakas No. 6375 (Khmer only) | **3** | Language does not matter. |
| D025 What is the current minimum wage for garment workers? | Prakas No. 214 (2025) setting the minimum wage | **3** | The current instrument (as of the corpus snapshot). |
| D025 (same) | Prakas No. 389/19 (2019) on the minimum wage | **1** | Superseded; `current_version` caps it at 1. |
| D025 (same) | Facebook post by the Prime Minister on the next year's minimum wage | **2** | States the figure, but is an announcement, not the instrument. |
| D034 Water Festival 2025 cancelled | Circular suspending the 2025 Water Festival celebrations | **3** | Answers it directly. |
| D012 court fees in Cambodia | Law on Court Fees | **3** | The instrument. |

## Procedure

1. **Pooling:** the top 20 documents from every method in the experiments, per query (task 4.5).
2. **Model pre-labels:** `gpt-4.1-mini` labels every pooled pair with this rubric and a one-line reason;
   these rows are stored as `labeled_by = model` (task 4.6).
3. **Human check:** team members verify at least 30% of all labels, and every label for the top results of the
   test queries. A checked label is stored as `labeled_by = human` with the assessor's name (task 4.7).
4. **Agreement:** two assessors label the same ~100 pairs independently; report Cohen's kappa, plus model-versus-human
   agreement. Discuss disagreements and update this rubric if a rule was unclear (task 4.8).
5. **Export:** TREC qrels, `query_id 0 source_id grade` (task 4.9).

## Files

- `queries.jsonl`: one query per line: `query_id, text, language (km|en|mixed), query_type, split (dev|test),
  seed_source_id, notes`. `query_type` is one of: `procedure, required_documents, fees_time, deadlines,
  exact_lookup, current_version, responsible_office, announcements, cross_lingual`.
  The 40 `D…` queries are a dev draft by Claude with one known relevant seed document each. They are a starting
  point: the team reviews them and adds its own (about 25 per member), and writes the **test** queries separately,
  without looking at system output, so the test set stays fair.
- `runs/<snapshot>/<method>.<strategy>.trec`: run files written by `python -m govkh run` (from `backend/`).
- `qrels/<snapshot>.qrels`: judgments, once labelling is done.

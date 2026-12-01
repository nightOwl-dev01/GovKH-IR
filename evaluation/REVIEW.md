# Relevance review task (TEAM_TODO 4.7 and 4.8)

**Status:** open since 2026-11-28. **Who:** the four reviewers (the lead is on other tasks). **Time:** about 3 hours each (~165 rows).

## Why

The E1 results in `results/working.dev.md` are computed on relevance labels that a model (Claude) wrote from
document titles and metadata only. The course rules (CONTRIBUTING.md, "Rules for evaluation") say a label counts as
human only after a team member checks it. We need:

- **4.7:** humans check at least 30% of the 1,818 pooled (query, document) pairs. The four sheets cover 562 pairs (31%).
- **4.8:** two people label the same 100 pairs independently, so we can report Cohen's kappa in the report.

## Your sheet

| Reviewer | File |
|---|---|
| Reviewer 1 | `evaluation/review/reviewer_1.csv` |
| Reviewer 2 | `evaluation/review/reviewer_2.csv` |
| Reviewer 3 | `evaluation/review/reviewer_3.csv` |
| Reviewer 4 | `evaluation/review/reviewer_4.csv` |

The lead announces who is reviewer 1-4. Each sheet has about 10 whole queries (you judge every sampled document of a
query, so your grades are consistent), plus 25 rows from another reviewer's queries. Those 20 are the kappa overlap: **do not discuss them with anyone
until everyone has submitted.**

The model's grade is deliberately **not** in the sheet. Judge each row yourself.

## Steps

1. `git pull` on `main`.
2. Read `evaluation/rubric.md` (one page; grades 0-3 with worked examples). Key rules:
   - Judge the **whole document**, not just the title. Open the `url` column when the title is not enough.
   - Language does not matter: a Khmer document can be grade 3 for an English query.
   - Status only matters for `current_version` queries: a repealed or superseded document is at most 1 there.
   - When torn between two grades, choose the **lower** one and write why in `notes`.
3. Open your CSV in LibreOffice Calc, Excel or Google Sheets (encoding **UTF-8**, separator **comma**, so the Khmer
   text shows correctly).
4. Fill `human_grade` with **0, 1, 2 or 3** for **every** row. Use `notes` for anything unclear: a broken link,
   unreadable OCR, a duplicate document, a judgement call.
5. Save as **CSV (UTF-8)** with the same file name. Do not add, remove, reorder or rename columns, and do not change
   `query_id` or `source_id`.
6. Submit straight to `main` (lead's decision for this task; no branch or pull request). **Only add your own
   CSV.** Do not edit, add or commit any other file, so nobody gets a merge conflict:

   ```bash
   git pull                                    # get the latest main first
   git add evaluation/review/reviewer_N.csv    # your file only; never `git add .`
   git commit -m "Add human relevance labels for reviewer N"
   git pull --rebase                           # pick up the others' commits
   git push
   ```

   If `git status` shows other files changed on your machine, leave them uncommitted, or ask the lead.

## Grades at a glance

| Grade | Meaning | Typical example |
|---|---|---|
| 3 | Answers the query directly: the instrument, form, notice or procedure itself | The Prakas that sets the procedure asked about |
| 2 | Substantial part of the answer, or the right instrument but an amendment/annex/implementing text | A Prakas amending one clause of the main Prakas |
| 1 | On topic, mentions the answer only in passing, or points to the right document | News about the topic; the same notice for a different year |
| 0 | Different topic, or the query words appear without bearing on the question; unreadable | Vehicle registration Prakas for an ID card query |

## After everyone submits (Evaluation Engineer)

From `Project/backend`:

```bash
P=../.venv/bin/python
for r in reviewer_1 reviewer_2 reviewer_3 reviewer_4; do
  $P -m govkh review-import --file ../evaluation/review/$r.csv --assessor "<that member's name>"
done
$P -m govkh agreement     # kappa human-human (100 overlap pairs) and model-human -> evaluation/results/agreement.json
$P -m govkh qrels         # human grade replaces the model grade (lowest human grade if two people labelled it)
$P -m govkh metrics       # refreshed E1 table -> evaluation/results/working.dev.md
```

Then discuss the overlap rows where the two grades differ by 2 or more, and update `rubric.md` (dated) if a rule
was unclear.

Regenerating the sheets (`python -m govkh review-sheets`) overwrites them, so only do it before anyone has started.

## Test query review (task 4.2-4.3)

Sheet: `evaluation/review/test_queries.csv` (78 queries, T001-T078; open in LibreOffice or Google Sheets as UTF-8 CSV).
Claude drafted each query from one randomly sampled seed document, without running any search. Check that each one
reads like something a real citizen or official would ask, and that the corpus can answer it.

**Do not run these queries in the app or look at search results before or while reviewing.** The test split must stay
unseen by the system design, otherwise the final scores are not fair.

For each row fill:

- `decision`: `keep`, `edit` or `drop`.
  - `edit` when the wording is unnatural, too close to the seed title (copied words make it too easy), wrong type, or
    the Khmer/English is awkward. Put the new wording in `revised_query`.
  - `drop` when the question makes no sense, nobody would ask it, or the seed is unreadable and the title alone is
    too vague (`seed_garbled = yes` marks 25 of these; they can stay if the title is clear).
- `reviewer`: your name. `notes`: anything else (a better query type, a duplicate of a dev query).

Split the rows between members (for example T001-T020, T021-T040, T041-T060, T061-T078), then commit and push:

```bash
git add evaluation/review/test_queries.csv
git commit -m "Review test queries T0xx-T0yy"
git pull --rebase && git push
```

Keep at least 60 test queries in total, spread over the 9 types and both languages. After review, the Evaluation
Engineer applies the decisions to `evaluation/queries.jsonl` and locks the test split.

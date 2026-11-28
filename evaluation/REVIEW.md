# Relevance review task (TEAM_TODO 4.7 and 4.8)

**Status:** open since 2026-11-28. **Who:** all five members. **Time:** about 2-3 hours each (133 rows).

## Why

The E1 results in `results/working.dev.md` are computed on relevance labels that a model (Claude) wrote from
document titles and metadata only. The course rules (CONTRIBUTING.md, "Rules for evaluation") say a label counts as
human only after a team member checks it. We need:

- **4.7:** humans check at least 30% of the 1,818 pooled (query, document) pairs. Your sheets cover 562 pairs (31%).
- **4.8:** two people label the same 100 pairs independently, so we can report Cohen's kappa in the report.

## Your sheet

| Role | File |
|---|---|
| Data Engineer | `evaluation/review/data_engineer.csv` |
| Indexing Engineer | `evaluation/review/indexing_engineer.csv` |
| Retrieval Engineer | `evaluation/review/retrieval_engineer.csv` |
| Evaluation Engineer | `evaluation/review/evaluation_engineer.csv` |
| Application Engineer | `evaluation/review/application_engineer.csv` |

Each sheet has 14-16 whole queries (you judge every sampled document of a query, so your grades are consistent),
plus about 20 rows from another member's queries. Those 20 are the kappa overlap: **do not discuss them with anyone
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
6. Submit on a branch and open a pull request (CONTRIBUTING.md workflow):

   ```bash
   git checkout -b evaluation/review-<your-role>          # e.g. evaluation/review-data-engineer
   git add evaluation/review/<your-role>.csv
   git commit -m "Add human relevance labels for <your-role> review sheet"
   git push -u origin evaluation/review-<your-role>
   gh pr create --fill                                     # or open the PR on GitHub
   ```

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
for r in data_engineer indexing_engineer retrieval_engineer evaluation_engineer application_engineer; do
  $P -m govkh review-import --file ../evaluation/review/$r.csv --assessor "<that member's name>"
done
$P -m govkh agreement     # kappa human-human (100 overlap pairs) and model-human -> evaluation/results/agreement.json
$P -m govkh qrels         # human grade replaces the model grade (lowest human grade if two people labelled it)
$P -m govkh metrics       # refreshed E1 table -> evaluation/results/working.dev.md
```

Then discuss the overlap rows where the two grades differ by 2 or more, and update `rubric.md` (dated) if a rule
was unclear.

Regenerating the sheets (`python -m govkh review-sheets`) overwrites them, so only do it before anyone has started.

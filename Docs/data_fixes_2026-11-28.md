# Data fixes: duplicates, relations, document numbers (2026-11-28)

Tasks 1.7 (deduplication), 2.6 (relation extraction) and 2.7 (a number stored on two laws). Code:
`backend/govkh/enrich.py` (`duplicates`, `number_conflicts`, `relations`, rules), `retrieval.py` (hides duplicates),
`evaluate.py` (qrels). Tests: `backend/tests/test_enrich_rules.py`. Rerun with `python -m govkh enrich`; it is
idempotent (two consecutive runs give identical counts).

## Root cause shared by all three

Cambodian instrument numbers **restart every year**: "Sub-decree 189 អនក្រ.បក" is a different instrument in 2009,
2016 and 2023. The old code identified an instrument by its number alone. Now the identity is **number + year**,
except for Royal Kram/Kret numbers (`នស/រកម/1215/015`), which carry month and year themselves.

## 1. Cross-site duplicates (task 1.7)

GDT and the ODC archive both host some laws. MinHash missed them because one copy is a text layer and the other
is OCR, and the crawler only sees GDT's raw catalogue line as the title. New backend rule: legal instruments with
the same cleaned title (15+ characters) and the same issue date on different sites are one instrument. The issuer's
site is kept (same rule as the crawler: issuer over archive); the archive copy gets `sources.dup_of`, its URL is
added to the kept record's `alternate_urls`, and search never returns it.

**9 merged**, all GDT kept, ODC copy hidden: Law on Taxation 2023, Law on Public Finance System 2023, and the
Finance Laws for 2005, 2006, 2007, 2010, 2015, 2020 and the 2009 amendment. The Finance Law 2020 pair disagrees on
its number (GDT `1219/025`, ODC `1219/029`); GDT's is kept.

Evaluation: a hidden duplicate's judgment now counts for its kept copy (qrels), and the seeds of D022 and D028 point
to the GDT copy.

## 2. Relations (task 2.6)

Problems found (e.g. Prakas 6375 "amends" an unrelated Sub-decree 60):

| Problem | Fix |
|---|---|
| A citation without a year matched every instrument with that number | Resolve by number + the year in the citation's own date; an undated mention reuses the year of a dated mention of the same number in the document; still ambiguous = skipped |
| Amend/repeal words in the preamble ("- បានឃើញ ... ស្តីពីការកែសម្រួល ...") belong to the cited instrument's title | Citations inside "បានឃើញ / Having seen" clauses are `references` |
| Repeal clauses put the keyword after the number ("... ត្រូវទុកជានិរាករណ៍") | Look before and after the number, stopping where the cited title starts |
| Notifications "amending" sub-decrees; a prakas "amending" a sub-decree | Amends/repeals only from a law, royal decree, sub-decree, prakas or decision, and never from a lower to a higher instrument |
| "អនុវត្ត" matched "follow the procedure of" and "postpone applying X" | `implements` only from the document's own title, and not for postponements |
| Targets stored without an issuer code (`219`) were unreachable | Fallback key number + year + instrument type |

Counts (phrase-derived relations; `translation_of` and catalogue relations unchanged):

| Relation | Before | After |
|---|---|---|
| amends | 1,119 | 56 |
| repeals | 43 | 12 |
| implements | 262 | 4 |
| references | 15,959 | 9,999 |

Precision, checked by hand by Claude on random samples (different random seed each round):

| Sample | References | Amends / repeals / implements |
|---|---|---|
| Round 1 (first fix) | 11/15 | 8/15 |
| Round 2 | 13/15 | 8/15 |
| Final (after all fixes) | 14/15 (93%) | 13/15 (87%) |

Status from relations was recomputed (it is now reset first, so removed relations stop marking documents
amended/repealed): amended 188 → 75, repealed 179 → 164 (most "repealed" values come from the GDT catalogue).

Remaining known errors: preambles whose OCR lost the "- បានឃើញ" bullet, and a few documents with a wrong type
(a GDCE web page typed as a law).

## 3. Document numbers (task 2.7)

| Problem | Count | Fix |
|---|---|---|
| Number taken from a title after "ស្តីពី": the amended/cited instrument's number ("ស្តីពីការកែសម្រួល ... នៃអនុក្រឹត្យលេខ ១២៨") | 158 + 7 | Removed; own-number extraction now stops at "ស្តីពី"/"on" |
| Number type contradicts document type (a law's Royal Kram number on a prakas, a royal decree's number on a sub-decree): taken from the preamble | 19 | Removed; type check at extraction |
| Same number + year on two different instruments (incl. `នស/រកម/1215/015` on the Commune Election Law and the Telecommunications Law) | 18 conflicts, 39 documents | Flagged `meta_source.number_conflict`, kept for display, ignored for relations |

For `1215/015`, both laws' OCR text shows only "នស/រកម/១២១៥/" with the last digits unreadable, so the data cannot say
which law owns the number. Nothing was guessed.

**Data Engineer:** please verify the 39 documents in `Docs/number_conflicts_to_verify.csv` against the original
PDFs (fill `correct_number`). Also open: the crawler still extracts the first "លេខ N" of a title
(`govkh_crawler/classify.py`); the backend now corrects it, but fixing it at the source is cleaner.

## Effect on E1 (dev, unchecked pre-labels)

nDCG@10: bm25_word.structure 0.571, bm25_trigram 0.568, tfidf 0.553, bm25_word.fixed 0.546, nosplit 0.308
(`evaluation/results/working.dev.md`). Word and trigram remain statistically tied.

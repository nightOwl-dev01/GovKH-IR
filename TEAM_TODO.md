# GovKH Search: team to-do list by role

Detailed step-by-step tasks for the five roles, from the end of the crawl to the final demo.
Each task has a **Done when** line: the outcome that must exist before the box is ticked.
Status and figures live in [PROGRESS.md](PROGRESS.md); team rules in [CONTRIBUTING.md](CONTRIBUTING.md).
Section numbers (§) refer to the proposal.

**Written:** 2026-11-26. **Stage A completed 2026-11-27; Stage B exit check met 2026-11-27**: 38,819 retained
documents (13,363 without press), all parsed, OCR'd, chunked and lexically indexed. Figures in PROGRESS.md section 2.

---

## 0. How the work fits together

```
Data Engineer ──manifest──▶ Indexing Engineer ──chunks + indexes──▶ Retrieval Engineer ──search()──▶ Application Engineer
      │                            │                                       │
      └─────── corpus snapshot ────┴──────────── runs (TREC) ──────────────┴──▶ Evaluation Engineer ──▶ tables, plots, report
```

### Stages (work in this order; several roles run in parallel inside a stage)

| Stage | Goal | Exit check |
|---|---|---|
| A. Corpus close | Crawl finished, manifest rebuilt, full backend pipeline rerun | `corpus_report.md` shows ≥ 10,001 retained; `sources`, `documents`, `chunks` loaded; lexical indexes rebuilt |
| B. Baselines | Lexical search working end to end; dev queries written; API skeleton | E1 runs on dev queries; `/search?method=bm25` returns results in the UI |
| C. Dense + hybrid | Embedding model chosen and run; RRF hybrid; boost tuned on dev | E2, E3 on dev queries; method selector works in the UI |
| D. RAG + test eval | RAG with citations; test set frozen; all experiments run | E1–E8 tables; RAG vs no-retrieval comparison; feature-complete beta |
| E. Freeze + deliver | Snapshot and configs frozen, benchmark rerun, report, slides, demo | Reproducible run guide; final report; rehearsed demo |

Priority if time runs short: verified corpus > BM25 / dense / hybrid > evaluation > demo.
Drop in this order: table/form extraction, E8, reranker, E7.

### Interfaces to agree on in the first team meeting (owner in brackets)

1. **`search()` contract** [Retrieval]: one Python function used by both the API and the evaluation scripts.
   ```python
   search(query: str, method: str, k: int = 10, strategy: str = "structure",
          filters: dict | None = None, boost: bool = False, rerank: bool = False) -> SearchResponse
   # method: boolean | tfidf | bm25_nosplit | bm25_word | bm25_trigram | dense | hybrid
   # SearchResponse.results[i]: source_id, chunk_id, rank, score, title, excerpt, institution,
   #   doc_type, doc_number, issue_date, status, url, language, page_number
   # SearchResponse.latency_ms, SearchResponse.config_version
   ```
2. **Query file** [Evaluation]: `evaluation/queries.jsonl`, one object per query:
   `query_id, text, language (km|en|mixed), query_type (one of 9), split (dev|test), notes`.
3. **Run file** [Evaluation]: TREC run format `query_id Q0 source_id rank score run_name`, one file per method,
   in `evaluation/runs/<snapshot>/<method>.trec`. Judgments are at document level (`source_id`).
4. **Qrels** [Evaluation]: TREC qrels `query_id 0 source_id grade`, plus `evaluation/labels.csv` with
   `assessor` and `labeled_by` (human | model).
5. **API** [Application + Retrieval]: endpoint list in section 5 of this file, agreed before the frontend starts calling it.
6. **Corpus snapshot ID** [Data]: a name such as `snap-2026-12-xx` written into every run and result file.

---

## 1. Data Engineer (Phase 1, `crawler/`)

**Mission:** a verified, frozen corpus of at least 10,001 unique official documents with full provenance.

### Stage A: close the crawl
- [x] **1.1 Let the crawl finish or stop it cleanly.** Check with `python -m govkh_crawler status` and
      `pgrep -af "full_crawl|govkh_crawler run"`. Remaining pending: OCM press 1,059, MRD 816, MAFF 74.
      If OCM press is still slow and the count is already safe, stop it cleanly (command in PROGRESS.md §5).
      *Done when:* no crawl process is running and `status` shows pending = 0 or a written note says why the rest were skipped.
      ✅ Finished 2026-11-26 14:41. 896 left pending (MRD host paused after repeated HTTP 500, MAFF 74), noted in PROGRESS.md.
- [x] **1.2 Rebuild the manifest and report:** `python -m govkh_crawler process`.
      *Done when:* `data/reports/corpus_report.md` has today's date and shows the retained count with and without press releases.
      ✅ 2026-11-27 07:48: 38,819 retained, 13,363 excluding press releases.
- [x] **1.3 Get the press-release decision.** Show the lecturer (or team) both counts. Record the decision in
      PROGRESS.md §6 and set `include_press` in `config/settings.yaml`.
      *Done when:* the decision is written down and the counted total is ≥ 10,001 under that rule.
      ✅ 2026-11-27: keep and count press releases (`include_press: true`, already the setting, so no rerun). Recorded in
      PROGRESS.md section 6. Counted corpus 38,819. Still worth a quick confirmation with the lecturer.
- [x] **1.4 If the count is short,** add sources in this order: ODC `library_record` items issued by government bodies,
      retry NIS / National Assembly / MLVT, widen date ranges (PROGRESS.md §6). Each new source needs an audit entry first.
      *Done when:* the counted total is ≥ 10,001, or a recovery plan is agreed with the lecturer.
      ✅ Not needed: the count is above 10,001 under both rules.
- [x] **1.5 MoEYS (optional).** 300 files were skipped by the firewall. Try once with `delay: 5` in `sources.yaml`
      and reset the skipped rows; if still blocked, record MoEYS as partly crawlable and stop.
      *Done when:* MoEYS rows are either downloaded or documented as blocked.
      ✅ 2026-11-26: firewall still rejects file downloads (not a rate limit). Recorded as partly blocked in
      `sources.yaml` and PROGRESS.md (12 kept, 300 not collectable). Not bypassed.

### Stage A–B: quality checks on the corpus
- [ ] **1.6 Spot-check 50 random retained documents** (10 per large source): is it really government-issued,
      is the title right, does the file open, is the URL still the source.
      *Done when:* a short table in `data/reports/spot_check.md` with pass/fail per document and the error rate.
- [~] **1.7 Check deduplication.** Review 20 near-duplicate pairs flagged by MinHash: are they true duplicates
      or different versions (amendment, translation)?
      *Done when:* precision of the dedup on that sample is written down; any rule fix is merged with a test.
      🟡 2026-11-28: cross-site duplicates fixed (9 GDT/ODC laws merged via `sources.dup_of`, hidden from search;
      `Docs/data_fixes_2026-11-28.md`). The 20-pair MinHash precision review is still to do.
- [ ] **1.8 Remove ineligible items** (photo galleries, pages listing private individuals, non-government publishers).
      *Done when:* the manifest has an `excluded_reason` for every dropped item and the count is updated.
- [ ] **1.9 Rebuild the Excel status report:** `python report_xlsx.py . ../Docs/GovKH_Crawl_Status_Report.xlsx`.
      *Done when:* the spreadsheet matches the new manifest counts.

### Stage C–D: support the other roles
- [ ] **1.10 Help Indexing run `enrich --llm`** and review 50 extracted titles, numbers, dates and statuses against the originals.
      *Done when:* accuracy per field is written in the extraction-quality report (shared with Indexing).
- [ ] **1.11 Write the corpus section of the report:** sources used and blocked (with reasons), counts per
      institution / doc type / language / year, dedup numbers, provenance fields, ethics (robots.txt, rate limit, no bypass).
      *Done when:* the section and its tables/charts are in the report draft.
- [ ] **1.12 Help label queries** (target: verify at least 60 query pools; see 4.7).

### Stage E: freeze
- [ ] **1.13 Freeze the corpus snapshot.** Copy `manifest.jsonl`, `relations.jsonl` and the report to
      `data/snapshots/<snapshot-id>/`, record the checksum of the manifest, and announce the snapshot ID.
      *Done when:* everyone uses the same snapshot ID and nobody crawls or processes after this point.
- [ ] **1.14 Provenance validation script:** every retained `source_id` has URL, SHA-256, collected_at, institution,
      file type, and its file exists with that checksum.
      *Done when:* the script reports 0 errors on the frozen snapshot.

**Required outcomes (deliverables):** source audit; crawler scripts; frozen manifest with ≥ 10,001 unique retained
documents; dedup report; spot-check report; provenance validation result; corpus section of the report.

---

## 2. Indexing Engineer (Phase 2, `backend/govkh/` ingest, enrich, chunk, lexical, dense)

**Mission:** every retained document parsed, chunked, enriched and indexed (lexical and dense), with measured quality.

### Stage A: rerun the pipeline on the full manifest
- [x] **2.1 Start the database** (`pg_ctl -D ../.local/pg -l ../.local/pg.log -w start`) and run
      `load`, `parse` from `backend/`.
      *Done when:* `select count(*) from sources` equals the manifest count; documents removed from the manifest are gone.
      ✅ 38,819 sources = 38,819 manifest lines; 39 removed sources deleted; 0 orphan documents.
- [x] **2.2 OCR the new scanned files:** `ocr --workers 12`, then `parse` again. Budget: about 2.5 s per page,
      40 pages per file, so expect hours; run it detached overnight.
      *Done when:* `parse_status` has no rows waiting for OCR; failed OCR files are listed with a reason.
      ✅ 0 waiting, 0 failed: 6,792 documents OCR'd (mean confidence 72.5, 564 below 60). The 13 failures cached by
      the interrupted 2026-11-15 run (Tesseract killed mid-page) were retried and recovered.
- [x] **2.3 Run `enrich` (rules), then `chunk`, then `index`.**
      *Done when:* chunk counts per strategy (structure, fixed) are recorded in PROGRESS.md and all five lexical
      indexes (BM25 nosplit / word / trigram, TF-IDF, Boolean) are rebuilt for both strategies.
      ✅ Chunks: structure 294,606 children + 95,862 parents, fixed 211,357. Indexes built 2026-11-27 14:25: all five on
      `structure`; on `fixed`, BM25 word + TF-IDF + Boolean (by design `build()` gives `fixed` the word mode only,
      which is all E6 needs). Checked with real Khmer and English queries.
- [x] **2.4 Disk check.** Raw data is 27 GB; indexes and OCR cache add more. Keep at least 15 GB free.
      *Done when:* `df -h` is recorded after the rebuild.
      ✅ 40 GB free after the rebuild (indexes 2.2 GB, OCR cache 233 MB, raw data 27 GB).

### Stage B: quality and metadata
- [ ] **2.5 Run `enrich --llm`** with `gpt-4.1-mini` on documents where the rules left title, number, date or status empty.
      Log tokens and cost.
      *Done when:* missing-field counts before and after are in PROGRESS.md; cost is recorded.
- [x] **2.6 Rerun relation extraction** on the OCR text (amends, repeals, implements, references, translation_of).
      *Done when:* `doc_relations` row counts per type are recorded; 30 random relations checked by hand with precision written down.
      ✅ 2026-11-28: year-aware citation matching, preamble rule, hierarchy rule. amends 1,119 → 56, references 15,959 → 9,999.
      Final hand check: references 14/15, amends/repeals/implements 13/15 (`Docs/data_fixes_2026-11-28.md`).
- [ ] **2.7 Extraction-quality report** (`backend/data/reports/extraction_quality.md`):
      - parse success rate per file type; OCR rate, mean `ocr_confidence`, share of low-confidence files;
      - Khmer text quality before/after OCR on 20 legacy-font PDFs;
      - metadata accuracy per field on 50 documents (with the Data Engineer, task 1.10);
      - segmentation check against `experiments/segmentation_gold.csv` (word tokenizer accuracy).
      *Done when:* the report exists with real numbers and is linked from PROGRESS.md.
- [ ] **2.8 OCR engine comparison (optional, droppable):** Tesseract vs Surya or PaddleOCR on 30 pages,
      character error rate against hand-typed text.
      *Done when:* a CER table is in the extraction report, or the task is marked dropped.

### Stage C: embeddings and vector index
- [x] **2.9 Embedding model choice** (§9.1). With the Evaluation Engineer's ~30 dev queries, compare BGE-M3,
      multilingual-e5-large, Qwen3-Embedding and EmbeddingGemma by Recall@20 on a sample index
      (e.g. 20k chunks that include the dev pool).
      *Done when:* a table of Recall@20, throughput (chunks/s on the GTX 1650) and vector size per model; one model chosen
      and written in PROGRESS.md §6.
      *Result (2026-11-28):* EmbeddingGemma 2 chosen (tied with BGE-M3 on quality, faster and smaller); see `evaluation/results/model_choice.md`.
- [ ] **2.10 Plan the embedding run.** Estimate: at about 4 chunks/s, 100k chunks is about 7 hours.
      Embed the `structure` strategy first (needed for E2/E3); embed `fixed` only if time allows (needed for E6).
      Cap the sequence length (e.g. 512 tokens) if needed.
      *Done when:* the plan with chunk counts and hours is written in PROGRESS.md.
- [ ] **2.11 Run `embed`** detached overnight; it must resume after interruption.
      *Done when:* every chunk of the chosen strategy has a vector with `model_name` and `model_version`; count checked in SQL.
- [ ] **2.12 Build the vector indexes:** exact matrix and HNSW (m=16, ef_construction=64). Test the pgvector path in the
      Docker image (`docker-compose.yml`, port 5434) if Docker can be started; otherwise keep hnswlib.
      *Done when:* `dense.get("structure").search(q, k, ann=True/False)` both work; HNSW recall@100 vs exact on 100 queries is recorded (feeds E7).
- [ ] **2.13 Index cost numbers:** index size on disk per method, embedding storage, ingestion throughput
      (docs/hour per step). *Done when:* the table is handed to the Evaluation Engineer (§12.3 "index cost").

### Stage D: second chunking strategy and tables
- [ ] **2.14 Fixed-size chunk index for E6:** lexical indexes (already built) plus embeddings if time allows.
      *Done when:* the Retrieval Engineer can run `search(..., strategy="fixed")` for every method used in E6.
- [ ] **2.15 Tables (optional, first to drop):** run `ingest.tables` into `assets` on legal documents with tables.
      *Done when:* asset counts recorded, or marked dropped.
- [~] **2.16 Tests for `backend/govkh`** (`backend/tests/` is empty): normalisation, tokenisation (Khmer digits, ZWSP,
      document numbers), chunking boundaries, incremental reruns.
      *Done when:* at least 15 tests pass with `pytest` in `backend/`.
      🟡 2026-11-27: `backend/tests/test_query_processing.py`, 24 tests pass (references, instrument subtype, query language, Khmer digits). Normalisation, chunking and incremental-rerun tests still to write.

**Required outcomes:** full-corpus parse/OCR/chunk/index; chosen embedding model with its benchmark table; vectors and HNSW
index; extraction-quality report; index-cost table; tests; schema matching the database.

---

## 3. Retrieval Engineer (Phase 3, `backend/govkh/retrieval.py`, `rag.py`)

**Mission:** every retrieval method behind one `search()` function, plus a RAG layer that only answers from cited official sources.

### Stage A–B: read existing work and set up the interface
- [ ] **3.1 Review `experiments/KhmerIR_Complete_Retrieval_Benchmark.ipynb`** for reusable BM25 / segmentation code and results.
      *Done when:* a short note on what is reused and what is not.
- [x] **3.2 Write the `search()` contract** (section 0 above) as Pydantic models in `backend/govkh/retrieval.py`, with a
      stub that returns BM25 results. Share it with Application and Evaluation the same day.
      *Done when:* both other roles have called it once.
      ✅ 2026-11-27: `backend/govkh/retrieval.py` (Pydantic `Filters`, `Result`, `ChunkHit`, `SearchResponse`), used by `api.py` and `runs.py`.

### Stage B: lexical methods
- [~] **3.3 Query processing** (§10.2): language detection (km / en / mixed), the same `text.normalize` and tokenizer as the
      index, exact-reference detection (document number, date, fee) by rules, filter extraction (doc type, year).
      *Done when:* unit tests on 20 sample queries (Khmer, English, mixed, with numbers) pass.
      🟡 Language detection, shared normalisation and tokenisation, exact-reference detection (typed, numbered, suffixed and slashed numbers; Khmer digits) with 24 unit tests. Still to do: extracting filters (document type, year) from the query text.
- [x] **3.4 Boolean, TF-IDF + cosine, BM25 × 3** wired through `search()`, all returning chunk hits grouped to documents.
      *Done when:* each method returns results for 10 dev queries; latency per method recorded.
      ✅ All five run through `search()` on all 40 dev queries; latency in each run's report (p50 29-193 ms warm). Boolean and BM25-nosplit return nothing for 20 and 10 queries (RQ1 evidence).
- [~] **3.5 Exact-reference path:** a query that is a document number goes straight to a `doc_number` / pg_trgm lookup and
      ranks that document first.
      *Done when:* 10 exact-lookup dev queries return the right document at rank 1.
      🟡 Exact matches are placed first and flagged. 4 of the 5 exact-lookup dev queries return the right document at rank 1. D024 ("Sub-decree 205") is ambiguous by design: instrument numbers restart each year (5 sub-decrees are numbered 205), so a bare number with no year or issuer code is not treated as a reference. Needs 10 exact-lookup queries to meet the Done-when.
- [x] **3.6 Grouping and output:** max 3 chunks per document, top 10 documents, title / excerpt / provenance fields filled.
      *Done when:* the output matches the contract for every method.
      ✅ At most 3 chunks per document (`MAX_CHUNKS_PER_DOC`), top k documents, provenance fields and excerpts filled; k=50 returns 50 distinct documents.
- [x] **3.7 Run script for evaluation:** `python -m govkh run --method X --queries evaluation/queries.jsonl --split dev`
      writes a TREC run file and a `search_runs` row per result (with `config_version` and latency).
      *Done when:* the Evaluation Engineer can produce E1 runs alone.
      ✅ `python -m govkh run --method … --strategy … --split dev [--snapshot ID]` writes `evaluation/runs/<snapshot>/<method>.<strategy>.trec` and `search_runs` rows. E1 dev runs written for 5 methods (structure) and 3 (fixed).

### Stage C: dense, hybrid, boost
- [ ] **3.8 Dense search** through `dense.get(strategy).search()`, query embedded with the same model and instruction
      prefix as the chunks. *Done when:* dense returns results for all dev queries; exact and HNSW both selectable.
- [x] **3.9 Hybrid RRF** (§10.3): top 100 BM25 + top 100 dense, score = Σ 1/(k + rank), k = 60; choose which BM25 variant
      feeds the hybrid from E1 dev results. *Done when:* hybrid runs on dev; k is a setting.
      ✅ 2026-11-29: bm25_word, BM25 weight 0.5 km / 0 en (`evaluation/results/fusion.md`).
- [ ] **3.10 Metadata filters** (institution, doc type, year, language, status) applied after fusion.
      *Done when:* each filter tested on 3 queries.
- [x] **3.11 Status and recency boost:** demote `repealed`, mildly demote `amended`, favour newer `issue_date`.
      Tune weights on dev current-version queries only, then **freeze** them in config.
      *Done when:* the tuning grid and chosen weights are recorded; config committed before any test run.
      ✅ 2026-11-29: grid and weights in `evaluation/results/boost.md`; neutral on dev, off by default.
- [x] **3.12 Reranker (optional):** multilingual cross-encoder (e.g. bge-reranker-v2-m3) on the top 50.
      *Done when:* latency and dev nDCG with/without are recorded, or the task is marked dropped.
      ✅ 2026-11-29: top 10 / 256 tokens chosen, dense 0.654 → 0.693, ~1 s per query (`evaluation/results/rerank.md`).

### Stage D: RAG
- [ ] **3.13 Context builder:** top 5–8 results expanded to parent sections, each with title, number, date, status, URL;
      a token budget for the context. *Done when:* the context for 5 queries is printed and checked by hand.
- [ ] **3.14 RAG prompt** (§10.4): answer only from context, cite `[n]` after each claim, answer in the query language,
      reply "not found in official sources" when unsupported, warn when a cited document is repealed or amended.
      *Done when:* 10 test prompts behave correctly, including 3 questions with no answer in the corpus.
- [ ] **3.15 `answer()` function** returning answer text, citations (source_id, chunk_id, title, URL), refusal flag,
      warnings, model name, tokens and latency. *Done when:* the Application Engineer calls it from the API.
- [ ] **3.16 No-retrieval baseline** for §12.5: same model, same question, no context.
      *Done when:* answers for the ~30 RAG evaluation queries are saved for both modes.
- [ ] **3.17 Experiment configs:** one YAML per experiment (method, strategy, k, boost weights, model versions) in
      `evaluation/configs/`. *Done when:* every E1–E8 run can be regenerated from its config.

**Required outcomes:** `retrieval.py` with all methods, query processing, RRF, boost, filters (reranker if feasible);
`rag.py` with citations and refusal; run script; frozen experiment configs.

---

## 4. Evaluation Engineer (Phase 4, `evaluation/`)

**Mission:** a fair, reproducible benchmark that answers RQ1–RQ3 and RQ5 with measured numbers (RQ4 and RQ6 if time allows).

### Stage A–B: queries and rubric (start immediately; everything else waits on this)
- [~] **4.1 Write the relevance rubric** for grades 0–3 with one worked example per grade for Khmer and English.
      *Done when:* `evaluation/rubric.md` is agreed by the team.
      🟡 Draft in `evaluation/rubric.md` with worked examples from the corpus. Needs team agreement.
- [~] **4.2 Write 100–150 queries** after browsing the corpus (§12.1), across the 9 types: procedure, required documents,
      fees and processing time, deadlines, exact legal lookup, current version, responsible office, announcements,
      cross-lingual. Aim for about half Khmer, half English, at least 10 per type, and at least 15 current-version
      queries (for E5) and 15 cross-lingual queries (for E8). Each team member drafts about 25; the Evaluation Engineer reviews.
      *Done when:* `evaluation/queries.jsonl` follows the query-file contract; counts per type and language are tabled.
      🟡 40 dev queries drafted (`evaluation/queries.jsonl`, D001-D040: 9 types, 21 km / 19 en), each with a verified seed document. The team still writes its own ~25 each and the whole test set.
- [~] **4.3 Split dev / test** (about 40 / 60), stratified by type and language. Lock the test split in git.
      *Done when:* the split file is committed and nobody tunes on test queries.
      🟡 The 40 drafts are all dev. Test queries must be written by the team without looking at system output.
- [x] **4.4 Load queries into the `queries` table** and give the Indexing Engineer the first ~30 dev queries for the model choice (2.9).
      ✅ `python -m govkh queries` loaded 40 dev queries.

### Stage B–C: pooling and labeling
- [x] **4.5 Pooling script:** union of the top 20 documents from every method in the experiments, per query.
      *Done when:* `evaluation/pools/<snapshot>.jsonl` with pool sizes per query.
      ✅ 2026-11-28: `python -m govkh pool` (`backend/govkh/evaluate.py`). E1 dev pool: 8 runs + seeds, 1,818 pairs, 27-73 per query (mean 45.5).
- [x] **4.6 LLM pre-labeling** with the rubric (`gpt-4.1-mini`): document title + best chunks → grade + reason.
      Mark `labeled_by = model`. Log cost. *Done when:* every pooled pair has a model label.
      🟡 2026-11-28: `python -m govkh label [--limit N]` written (rubric prompt, metadata + document start + 3 best chunks,
      JSON grade + reason, 8 threads, incremental, cost logged to `evaluation/labels/cost_log.jsonl`). **Blocked:** the
      OpenAI account has no credits (HTTP 429 insufficient_quota). Estimated cost for the 1,818 pairs: about $3-5.
      ✅ 2026-11-28: instead, Claude (claude-opus-5-5) pre-labelled all 1,818 pairs in a session from compact cards
      (title, number, institution, date, status, short excerpt when the title is uninformative): 0: 1,530, 1: 173, 2: 56, 3: 59.
      File `evaluation/labels/working.claude.jsonl`, imported with `evaluate.import_labels` (assessor `claude-opus-5-5`,
      labeled_by `model`). Judged from titles, not full text, so human checks (4.7) matter. Known judgement calls: D020
      (5 sub-decrees numbered 187: seed 3, others 2), D027 (Prakas 575/2024 graded current, seed 543/2021 capped at 1).
- [~] **4.7 Human verification:** at least 30% of all labels, and all labels for the test set's top results.
      Split the work across all five members (simple labeling sheet or a small admin page from the Application Engineer).
      🟡 2026-11-28: blind review sheets in `evaluation/review/reviewer_1..4.csv` (562 pairs = 31%, ~165 rows each, four reviewers; submit to main),
      instructions in `evaluation/REVIEW.md`; import with `python -m govkh review-import --file ... --assessor ...`.
      *Done when:* verified labels are marked `labeled_by = human` with the assessor's name.
      ✅ 2026-12-01 (dev part): all four sheets imported, 562 pairs (31%) `labeled_by = human` under the reviewers' GitHub
      names. Still to do: the test set's top results once the test runs exist.
- [x] **4.8 Agreement:** two assessors label the same ~100 pairs; report Cohen's kappa (and model-vs-human agreement).
      *Done when:* kappa values are in the report; disagreements are discussed and the rubric updated if needed.
      🟡 100 overlap pairs are inside the review sheets (`evaluation/review/overlap.csv`); `python -m govkh agreement`
      reports human-human and model-human kappa (plain and linear-weighted).
      🟡 2026-12-01: human-human kappa 0.472 (linear 0.629), model-human 0.514 (linear 0.646), 66.7% exact
      (`evaluation/results/agreement.json`). 62/100 pairs agree exactly, 30 differ by 1, 8 by 2+; those 8 are in
      `evaluation/review/disagreements.csv`. ✅ Adjudicated 2026-12-01: reviewer A's grade judged wrong in most cases, so
      reviewer B's grade is the `agreed_grade` for all 8; `govkh qrels` uses it ahead of the lowest-grade rule. Rubric unchanged
      (the errors were misreadings, not unclear rules).
- [x] **4.9 Export qrels** in TREC format. *Done when:* `evaluation/qrels/<snapshot>.qrels` loads in ranx.
      ✅ `python -m govkh qrels` -> `evaluation/qrels/working.qrels` (1,818 pairs, 40 queries; lowest human grade wins, else model).

### Stage B–D: metrics and experiments
- [x] **4.10 Metric script** with ranx: nDCG@10 (main), Recall@50, MRR, P@5, MAP; per query type, per language and overall;
      significance test (paired t-test or randomisation) between methods. *Done when:* one command turns run files into tables.
      ✅ 2026-11-28: `python -m govkh metrics` -> `evaluation/results/<snapshot>.<split>.md` (overall, per type, per language,
      paired t-test vs the best run, latency from search_runs). Preliminary seed-only E1 table: `evaluation/results/working.seed-only.dev.md`.
- [ ] **4.11 Latency measurement:** p50 / p95 per method over all queries, warm cache, hardware recorded.
- [ ] **4.12 Experiments on dev first, then test with frozen configs:**
      - [~] E1 Khmer lexical (dev done on model pre-labels 2026-11-28: `evaluation/results/working.dev.md`): BM25 nosplit vs word vs trigram, TF-IDF reference (RQ1)
      - [ ] E2 Semantic: BM25 vs dense (RQ2)
      - [ ] E3 Hybrid: BM25, dense, RRF (RQ3)
      - [ ] E4 Reranking: hybrid vs hybrid + reranker, quality vs latency (RQ4, droppable)
      - [ ] E5 Status and recency: hybrid with/without boost on current-version queries (RQ5)
      - [ ] E6 Chunking: fixed-size vs structure-aware
      - [ ] E7 Vector index: exact vs HNSW, recall vs latency (droppable)
      - [ ] E8 Cross-lingual: English→Khmer and Khmer→English queries (RQ6, droppable)
      *Done when:* each experiment has a results table, the config used and the snapshot ID.
- [ ] **4.13 RAG evaluation** (§12.5) on ~30 test queries: RAG vs model alone; check correctness, citation support
      (does the cited chunk support the claim) and correct refusals. *Done when:* a scored table with the rubric used.

### Stage D–E: analysis
- [ ] **4.14 Plots:** bar charts per method and per query type, recall–latency for E4/E7, Khmer vs English breakdown.
- [ ] **4.15 Error analysis:** 5 successes and 10 failures with explanations (segmentation errors, OCR noise, wrong
      status, cross-lingual misses). *Done when:* written in the report draft.
- [ ] **4.16 Rerun the full benchmark on the frozen snapshot** in Stage E and confirm the numbers match.

**Required outcomes:** queries + rubric; pools; qrels with labeled_by; kappa; metric scripts; E1–E8 tables (dropped ones
documented); RAG comparison; plots; error analysis; evaluation section of the report.

---

## 5. Application Engineer (Phase 5, `backend/govkh/api.py`, `frontend/`)

**Mission:** a working bilingual web app that shows official, cited, status-aware results, plus a reproducible Docker setup.

### Stage A–B: skeleton
- [ ] **5.1 Wireframe** of the search page, results, document view, answer view and admin view.
      *Done when:* the team has reviewed it (paper or Figma is fine).
- [x] **5.2 FastAPI skeleton** (`backend/govkh/api.py`, run with uvicorn), Pydantic models from the `search()` contract:
      - `GET /api/search?q=&method=&strategy=&k=&institution=&doc_type=&year=&language=&status=`
      - `GET /api/documents/{source_id}` (metadata, text, pages, related documents from `doc_relations`)
      - `POST /api/answer` (RAG)
      - `POST /api/feedback` (query, source_id, relevant yes/no → `feedback` table)
      - `GET /api/admin/stats` (corpus counts, ingestion status, latest experiment summary)
      - `GET /api/health`
      *Done when:* OpenAPI docs at `/docs` show all endpoints; search returns real BM25 results.
      ✅ `backend/govkh/api.py`: health, methods, search, documents, feedback, admin/stats; `/api/answer` returns 501 until RAG exists. All endpoints tested, including the 404/409/422 error paths.
- [x] **5.3 Frontend project:** React + TypeScript + Vite + Tailwind + shadcn/ui in `frontend/`, a Khmer-capable font
      (e.g. Noto Sans Khmer / Kantumruy Pro), API base URL from env.
      *Done when:* `npm run dev` shows a page that calls `/api/health`.
      ✅ `frontend/`: React 19 + TypeScript + Vite 6 + Tailwind 4, Noto Sans Khmer, `/api` proxy. shadcn/ui not added yet. Builds and lints cleanly.

### Stage B–C: search experience
- [~] **5.4 Search page:** one box for Khmer or English, method selector (BM25 variants, dense, hybrid), result list with
      title, excerpt (query terms highlighted), institution, document number, issue date, status, original link.
      *Done when:* 5 Khmer and 5 English queries display correctly (no broken Khmer shaping).
      🟡 Search box, method selector (unavailable methods disabled with the reason), chunking selector, excerpts, institution, number, date, status, original link. Khmer checked in Chrome; the 5 + 5 query check is still to do. No query-term highlighting yet.
- [~] **5.5 Official badge and status warning** on every result; repealed/amended in a clear warning style with a link to
      the replacing document. *Done when:* a known repealed document shows the warning.
      🟡 Badge and amended/repealed warnings on every result. The link to the replacing document is in the document panel's related list, not yet on the card.
- [~] **5.6 Filters:** institution, doc type, year, language, legal status; reflected in the URL so searches can be shared.
      🟡 Document type and press releases in the UI and URL. The API also takes institution, year, language and status; the UI does not show them yet.
- [~] **5.7 Loading, empty and error states;** latency shown in small text; pagination or "load more".
      🟡 Loading, empty and error states and latency are shown. No pagination yet.

### Stage D: documents, answers, feedback, admin
- [~] **5.8 Document view:** extracted text with page / article references, metadata panel, related documents
      (amended by, repealed by, translation), link to the original file.
      🟡 Side panel with page text, OCR note, metadata, related documents (clickable) and the original file link. No article navigation yet.
- [x] **5.9 Answer view:** RAG answer with numbered citations that open the cited chunk; "not found in official sources"
      state; status warnings; the notice "information with sources, not legal advice".
      ✅ "Answer · ឆ្លើយ" on the search page (2026-11-29). Citations open the document panel scrolled to the cited chunk,
      highlighted, with its article, section and page (`GET /api/documents/{id}?chunk_id=`, 2026-11-30).
- [x] **5.10 Feedback buttons** (relevant / not relevant) saved through `/api/feedback`.
      ✅ Yes/No on each result, saved through `/api/feedback`.
- [ ] **5.11 Admin view:** corpus counts per institution / type / language, ingestion status, experiment summary table.
- [ ] **5.12 Labeling helper (high value for Evaluation):** a simple page that shows a query and one pooled document and
      saves a 0–3 grade with the assessor's name. *Done when:* the team uses it for task 4.7, or the team agrees on a spreadsheet instead.

### Stage E: packaging and demo
- [ ] **5.13 Docker Compose** for frontend + API + database (pgvector image); a seed/restore step for the frozen snapshot.
      If Docker cannot run on the dev machine, document the non-Docker run.
      *Done when:* a teammate starts the app on a clean machine from the README alone.
- [ ] **5.14 README:** setup, run steps, known limitations, demo steps.
- [ ] **5.15 Demo script:** 6–8 queries that show the strengths (Khmer exact lookup, cross-lingual, repealed warning,
      RAG refusal) and a backup screen recording in case the live demo fails.
      *Done when:* rehearsed twice with timings.

**Required outcomes:** working React + FastAPI app with every §13.1 feature; Docker Compose and README; demo script and recording.

---

## 6. Shared tasks (all five)

- [ ] **6.1 First meeting:** agree on the interfaces in section 0, the snapshot naming, and the stage dates.
- [ ] **6.2 Draft ~25 queries each** (task 4.2) and **verify labels** (task 4.7); split the labeling load evenly.
- [ ] **6.3 Code review:** every pull request reviewed by one other member (CONTRIBUTING.md).
- [ ] **6.4 End-to-end test** after each stage: query → API → result → document view → answer.
- [ ] **6.5 Final report:** one section per role, plus introduction, related work, research questions with results, limitations.
- [ ] **6.6 Slides and demo:** every member can explain the whole pipeline, not only their part.
- [ ] **6.7 Keep PROGRESS.md current:** tick boxes and update "Last updated" in the same pull request as the work.

## 7. Definition of done for the project (§17.2)

- [ ] ≥ 10,001 unique eligible government documents, all with traceable provenance (frozen snapshot)
- [ ] Khmer and English queries return ranked results with institution, number, date, status and original link
- [ ] BM25 × 3, dense and hybrid implemented and evaluated on the same benchmark
- [ ] RQ1, RQ2, RQ3, RQ5 answered with measured results; RQ4 and RQ6 answered or documented as limitations
- [ ] RAG answers carry citations and refuse when unsupported
- [ ] Corpus audit, index build, experiments and demo reproducible from the README

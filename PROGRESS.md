# GovKH Search: implementation tracker

Single source of truth for where the project stands. Read this first; do not re-read the proposal
(`Docs/GovKH Search Project Proposal.docx`) unless a section number below is not enough.
Update the status boxes and the "Last updated" line whenever work is done.

**Last updated:** 2026-12-01 (human relevance review imported: 562 pairs, kappa 0.47 human-human / 0.51 model-human, dev scores refreshed on human-corrected qrels; public demo link via `demo.sh` + Cloudflare quick tunnel; RAG citations open the cited passage, highlighted; retrieval tuned on dev; dashboard; 78 test queries drafted; dev error analysis; Gemini LLM; RAG with citations + answer view; RAG dev pilot 85% vs 40%; re-OCR of legacy-font PDFs + mojibake repair; time-aware ranking)

## 1. Project in five lines

- IR course project (CADT, 5 members, 5 weeks): hybrid retrieval + RAG over official Cambodian
  government documents, Khmer and English. Corpus target: **at least 10,001 unique documents**.
- Stack: React + TS + Vite, FastAPI, PostgreSQL + pgvector + pg_trgm, Python ingestion/retrieval, Docker Compose.
- Academic core: fair comparison of lexical vs dense vs hybrid. RQ1 Khmer segmentation for BM25,
  RQ2 dense vs BM25, RQ3 hybrid (RRF), RQ4 reranking, RQ5 status/recency boost, RQ6 cross-lingual.
- Priority order if time is short: verified corpus > BM25/dense/hybrid > evaluation > demo.
  Drop order: table/form extraction, E8, reranker, E7.
- Python env: `Project/.venv` (Python 3.14). Crawler deps plus psycopg, bm25s, khmer-nltk, ranx, fastapi, uvicorn,
  pystemmer, openai, pdfplumber, hnswlib, torch (CUDA), sentence-transformers.
- Repo docs: `README.md` (setup and run), `CONTRIBUTING.md` (team rules), `LICENSE` (MIT, code only).

## 2. Where we are

**Stage A (TEAM_TODO.md) is complete as of 2026-11-27 14:30.** All 38,819 manifest sources are loaded, parsed, OCR'd
(0 OCR failures), enriched, chunked and indexed with the five lexical indexes for both chunking strategies, and real
Khmer and English queries return the expected documents. Press releases are kept and counted (38,819).

**Stage B exit check met 2026-11-27:** `backend/govkh/retrieval.py` (`search()` contract, five lexical methods, filters,
exact-reference lookup, grouping), `runs.py` (TREC runs + `search_runs`), `api.py` (FastAPI), `frontend/` (React search page),
40 draft dev queries and a draft rubric in `evaluation/`, and E1 dev runs in `evaluation/runs/working/`. Partly done
Stage B items are marked 🟡 in TEAM_TODO.md. (Since built: dense, hybrid, LADR, boost, reranker, model pre-labels. RAG still to do.)

| Figure (2026-11-27 14:30) | Value |
|---|---|
| Files downloaded by the crawler | 47,464 (896 left pending: MRD 821, host paused after HTTP 500s; MAFF 74) |
| Retained in the manifest | **38,819** (13,363 excluding press releases); rejected 4,906, duplicates 3,739 |
| Retained by family | legal_instrument 7,779, announcement 29,118, procedure 673, report 885, form_fee 350 |
| MoI-related records (via ODC archive) | 62 (28 direct "Ministry of Interior", 34 co-issued) |
| Original data on disk | about 27 GB in `crawler/data/raw` |
| Free disk space | 40 GB (backend indexes 2.2 GB, OCR cache 233 MB) |
| Loaded into PostgreSQL | 38,819 sources = manifest (0 orphan documents); documents: 32,011 parsed, 6,792 from OCR, 13 empty, 3 unsupported, 0 errors |
| OCR | **complete**: 6,792 documents, 0 failed. Mean confidence 72.5; 564 below 60. The 13 failures cached by the interrupted 2026-11-15 run were retried and recovered (bad caches kept in `backend/data/ocr_failed_2026-11-15/`) |
| Chunks | structure: 294,606 children + 95,862 parents; fixed: 211,357 (from 38,803 documents with text) |
| Lexical indexes | **built 2026-11-27 14:25** in 12.5 min. structure: BM25 nosplit (3.8M vocab, 489 MB), word (1.55M, 299 MB), trigram (1.30M, 773 MB), TF-IDF 151 MB, Boolean; fixed: BM25 word (299 MB), TF-IDF 149 MB. Query: 1-3 ms warm, 0.7-2.9 s first load |
| Relations / status | (2026-11-28) references 9,999, amends 56, repeals 12, implements 4 (phrase) + translation_of 292; status in force 4,051, amended 75, repealed 164, unknown 34,528; 9 duplicates hidden |

**Immediate next actions, in order:**
1. Team: review the 40 draft dev queries and the rubric (`evaluation/`), add ~25 queries each, write the **test** queries
   separately without looking at system output (tasks 4.1-4.3).
2. **E1 dev results** (`evaluation/results/working.dev.md`, on unchecked Claude pre-labels of the 1,818 pooled pairs):
   nDCG@10 bm25_trigram 0.560, bm25_word 0.551, tfidf 0.544 (structure; differences not significant), bm25_word.fixed 0.526,
   nosplit 0.288. Khmer queries ~0.77-0.82, English ~0.27-0.31: dense/cross-lingual is the gap. **Team review done 2026-12-01**
   (4.7): all four sheets imported (562 pairs, 31%; assessors = GitHub names). Agreement (`evaluation/results/agreement.json`,
   100 overlap pairs): human-human kappa 0.472 (linear 0.629), model-human 0.514 (linear 0.646), exact model-human 66.7%.
   Qrels rebuilt (2,982 pairs, 559 human). Dev on human-corrected qrels (38 of 40 queries; D007 and D039 now have no
   document graded >= 2): ladr_adaptive+rerank 0.670, hybrid 0.664, ladr_adaptive 0.664, dense+rerank 0.663, dense 0.657,
   bm25_word 0.509. Same ranking, but the reranker gain is no longer significant (p = 0.22-0.61 vs the dense family).
   The 8 overlap pairs that differed by >= 2 were adjudicated by the Evaluation Engineer: reviewer B's grade kept in all 8
   (`agreed_grade` in `evaluation/review/disagreements.csv`, used by `govkh qrels` ahead of the lowest-grade rule); rubric unchanged.
   OpenAI labelling (`govkh label`) stays available once the account has credits.
3. Full `embed` **done 2026-11-29**: 294,606 structure chunks with EmbeddingGemma 2 in 9.3 h (8.8 chunks/s, batch 4 beside another GPU job; `GOVKH_EMBED_BATCH`), 768-dim, 453 MB float16. Pool extended with dense, hybrid and LADR runs (2,526 judged pairs, 712 new Claude pre-labels; no unjudged doc in any top 10). E1 dev nDCG@10: ladr_adaptive 0.678, dense 0.667, hybrid 0.596, bm25_word 0.501 (`evaluation/results/working.dev.md`, `ladr.md`). Hybrid RRF trailed dense (BM25 drags English queries down): fixed in 3.9.
   Stage C retrieval tuned on dev 2026-11-29 (pool re-extended to 2,895 judged pairs, 369 new pre-labels in `labels/working.claude.r3.jsonl`): hybrid 0.665 with language-weighted RRF (`fusion.md`); reranker top 10 / 256 tokens: dense+rerank 0.693 (p = 0.02 vs dense), MRR 0.821, ~1 s extra per query (`rerank.md`); boost neutral, off by default (`boost.md`).
   Model choice (2.9) **done**: EmbeddingGemma 2 (`evaluation/results/model_choice.md`). Tied with BGE-M3 (p > 0.5), chosen for speed (9.2 vs 6.2 chunks/s), smaller vectors (768) and less GPU memory; BGE-M3 has the better Khmer MRR, which the reranker (3.12) should recover. e5 and Qwen3 behind. `dense` and `hybrid` turn on once vectors exist.
4. Data fixes done 2026-11-28 (`Docs/data_fixes_2026-11-28.md`): 9 cross-site duplicate laws merged and hidden,
   relations rebuilt with number + year identity (amends 1,119 → 56; hand precision 13/15 typed, 14/15 references),
   184 wrong document numbers removed, 18 number conflicts (39 docs, incl. `1215/015`) flagged for the Data Engineer
   to verify in `Docs/number_conflicts_to_verify.csv`.
5. Long runs: wrap them in `systemd-inhibit --what=sleep:idle` (laptop sleep killed one `index` run).

## 3. Phases and tasks

Detailed per-role steps with a "Done when" outcome for each: [TEAM_TODO.md](TEAM_TODO.md) (written 2026-11-26).

Status: `[x]` done, `[~]` partly done, `[ ]` not started. Section numbers refer to the proposal.

### Phase 1: Collection (Data Engineer, weeks 1-3) — `[~]`
- [x] Crawler package `crawler/govkh_crawler/` (whitelist, robots.txt, 1 req/s per host, retries, resumable SQLite state) — 8.1
- [x] Adapters: `ckan` (ODC), `wordpress`, `sitemap`, `crawl` (listing pages), `moeys` (site API); Playwright rendering (`render: true`); Google Drive embeds
- [x] Provenance per file: URL, SHA-256, collected_at, institution, file type — 6.5
- [x] Dedup: exact checksum, normalised text, MinHash near-duplicates; alternates kept — 6.4
- [x] Manifest (`data/manifest/manifest.jsonl|csv`), relations, change list, corpus report — 6.4, 6.5
- [x] Source audit (`data/reports/source_audit.md`) — 6.3
- [x] Excel status report: `Docs/GovKH_Crawl_Status_Report.xlsx` (rebuild: `report_xlsx.py`)
- [x] Tests: 14 pass (`../.venv/bin/python -m pytest` in `crawler/`)
- [x] Full crawl: finished 2026-11-26 14:41, 47,464 downloaded; 896 left pending (MRD host paused on HTTP 500, MAFF 74)
- [x] Reach 10,001 retained: 38,819 retained, 13,349 excluding press releases (`data/reports/corpus_report.md`)
- [x] MoEYS: rechecked 2026-11-26 with one request after 12 days idle: the F5/Volterra firewall still answers "Request Rejected" (HTTP 200, HTML) for the crawler's file URLs, so it is not a rate limit. Recorded as blocked (12 files kept, 300 not collectable);
- [x] Press releases: kept and counted (team decision 2026-11-27; `include_press: true`). Counted corpus 38,819 (13,363 without press)
- [ ] Freeze corpus snapshot (week 5)

### Phase 2: Parsing and indexing (Indexing Engineer, weeks 1-4) — `[~]`
Code: `backend/govkh/`. CLI: `python -m govkh <step>` from `backend/`.
- [x] PostgreSQL schema v1 (`schema.sql`): sources, documents, chunks, embeddings, doc_relations, assets, queries,
      relevance_judgments, search_runs, feedback; B-tree and pg_trgm indexes — 11
- [ ] Docker Compose (Docker daemon needs sudo to start; development uses a user-owned cluster, see section 6)
- [x] Loader (`ingest.load`): `manifest.jsonl` -> `sources`; `relations.jsonl` -> `doc_relations`; removes sources that left the manifest
- [x] OCR (`ingest.ocr`): Tesseract khm+eng at 200 dpi, first 40 pages per file, cached in `backend/data/ocr/<sha>.json`,
      `ocr_confidence` stored — 8.2
- [ ] Compare Tesseract with Surya or PaddleOCR on a sample — 8.2
- [x] Parsers (`ingest.parse`): PDF text layer per page (PyMuPDF, pages kept as form feeds), HTML/DOCX from crawler text.
      PDFs with a broken Khmer text layer (legacy fonts) are detected by `text.khmer_quality` < 0.95 and sent to OCR — 8.2.
      2026-11-29: legacy-font PDFs whose text extracts as Latin noise (`text.is_garbled`) are also OCRed (581 PDFs, 6,002
      pages); Khmer read as PTCP154 mojibake repaired (`text.fix_mojibake`, 263 Phnom Penh Capital pages). 2 garbled
      documents left — `evaluation/results/ocr_time.md`
- [~] Tables (`ingest.tables`, pdfplumber -> `assets`): written, not run yet (droppable)
- [x] Khmer normalisation (`text.normalize`): NFC, ZWSP as a segmentation hint then removed, Khmer digits -> ASCII — 8.3
- [x] Tokenisation (`text.tokenize`): `nosplit`, `word` (khmer-nltk), `trigram`; English lowercase + Snowball stemming;
      document numbers kept whole and also indexed by part — 8.4
- [x] Chunking (`chunk.py`): chapter/article parent-child for legal instruments, paragraph-based for the rest,
      contextual header, fixed 512-token baseline with 64 overlap — 8.5
- [~] Metadata enrichment (`enrich.py`): rules done (GDT catalogue gives number, date and status for 258 documents;
      title and pre-preamble text rules; relations by cited number; status from relations). The language-model pass
      (`enrich --llm`) is written but has not been run. Rerun on the OCR text 2026-11-27: 17,626 relations (see section 2) — 8.6.
      2026-11-29: `enrich --llm` running on Gemini for 2,965 file documents (rate-limited, ~4-5 h; resumable, skips
      documents already done); titles it writes now survive `load`
- [~] Indexes: BM25 word / trigram / nosplit (bm25s), TF-IDF and Boolean (`lexical.py`) built on the full corpus 2026-11-27;
      `build()` now does one tokeniser mode at a time (peak memory one mode; the all-modes version hit 10 GB + full swap).
      B-tree and pg_trgm in the schema. Vector index: `dense.py` written (exact matrix + hnswlib HNSW m=16, ef_construction=64; pgvector when present),
      **not run yet** — 9
- [x] Embedding model choice on 40 dev queries: **EmbeddingGemma 2** (tied with BGE-M3, faster, 768-dim; e5 and Qwen3 behind) — 9.1, `evaluation/results/model_choice.md`
- [~] Tests for `backend/govkh`: 55 pass (query processing 24, enrich rules 15, LADR + weighted RRF 5, RAG 5, mojibake 3, time 3)

### Phase 3: Retrieval (Retrieval Engineer, weeks 1-4) — `[~]`
- [x] Boolean, TF-IDF + cosine, BM25 x3 (no segmentation, word, trigram) through `retrieval.search()` — 10.1
- [x] Dense search (exhaustive, 294,606 vectors) and hybrid RRF (k=60, top 100 + 100) — 10.3
- [x] Hybrid fusion tuned (3.9): BM25 weight 0.5 for Khmer queries, 0 for English (`config.HYBRID_LEX_WEIGHT`); dev nDCG@10 0.596 → 0.665 — `evaluation/results/fusion.md`
- [x] LADR (Lexically-Accelerated Dense Retrieval, SIGIR 2023): `ladr` / `ladr_adaptive` methods, 128-NN chunk graph (95 s build). Adaptive matches exhaustive dense (nDCG@10 0.678 vs 0.667, p = 0.10) scoring 0.56% of vectors — `evaluation/results/ladr.md`
- [~] Query processing: language detection, same normalisation, exact-reference detection (24 tests), metadata filters;
      filter extraction from query text still to do. Instrument numbers restart yearly: a bare number is only used
      when unambiguous or narrowed by an instrument word — 10.2. 2026-11-29: years and "current" read from the query
      (`retrieval.query_time`) reorder the first-stage top 30 within families of look-alike titles, on by default;
      time queries 0.503 -> 0.577 for ladr_adaptive, 0.525 -> 0.547 with rerank (8 dev queries, n.s.) — `ocr_time.md`
- [x] Status and recency boost (3.11): built and tuned (k = 3, repealed × 0.7, amended × 0.9, recency +20%); neutral on dev because 89% of documents have unknown status, so off by default, offered as an option — 10.3, `evaluation/results/boost.md`
- [x] Cross-encoder rerank (3.12): bge-reranker-v2-m3 over the first-stage top 10, 256-token passages (deeper reranking hurt Khmer and current_version queries); dense+rerank 0.693 vs 0.654 (p = 0.02), ~1 s per query on the GTX 1650 (float32 layers, float16 embedding table) — 10.3, `evaluation/results/rerank.md`
- [x] RAG (3.13-3.16, `backend/govkh/rag.py`, `POST /api/answer`): top 6 of ladr_adaptive+rerank expanded to parent-section
      windows, `[n]` citations parsed, exact refusal sentence, repealed/amended warnings from metadata, uncited answers
      flagged, garbled text passed as title only; no-retrieval baseline. LLM: Gemini `gemini-3.1-flash-lite` via the
      OpenAI-compatible API, key in `Project/.env` (git-ignored) — 10.4

### Phase 4: Evaluation (Evaluation Engineer, weeks 1-5) — `[~]`
- [~] 100-150 queries: 118 in `evaluation/queries.jsonl` — 40 dev (D001-D040) and 78 test (T001-T078, drafted by Claude
      2026-11-29 from randomly sampled seed documents without running any search; 25 seeds have garbled text, noted per
      query). Team review of the test queries still to do; no test runs until then (the main blocker for 12.4-12.6). Rubric in `evaluation/rubric.md` — 12.1
- [~] Pooling top 20 per method (done: 2,895 dev pairs incl. dense/hybrid/LADR/reranked runs), model pre-labels (done by Claude), qrels (done, 559 human grades); human check done on dev 2026-12-01 (562 pairs, 31%), kappa 0.472 human-human / 0.514 model-human; 8 large disagreements adjudicated (reviewer B's grade), graded 0-3, LLM pre-label + 30% human check, Cohen's kappa, TREC qrels — 12.2
- [x] Metrics script (`govkh metrics`; latency p50/p95 from search_runs; index cost still to tabulate) with ranx: nDCG@10 (main), Recall@50, MRR, P@5, MAP, latency p50/p95, index cost — 12.3
- [~] Experiments E1-E8 and RAG vs no-retrieval on ~30 queries — 12.4, 12.5. RAG dev pilot done (`evaluation/results/rag.md`:
      30 dev + 5 unanswerable; RAG 85% vs model alone 40%, 5/5 vs 3/5 refusals; Claude pre-scores in
      `evaluation/rag/dev.scoring.csv` to be checked). Test-split run after the test queries are reviewed:
      `python -m govkh rag-eval --split test --limit 30`
- [~] Report per query type and per language; error analysis — 12.6. Fixes 1 and 3 done and measured on dev
      (`evaluation/results/ocr_time.md`: hybrid 0.659 -> 0.683 p = 0.02; ladr_adaptive+rerank 0.689 -> 0.697; 87 round-4
      Claude pre-labels). Dev error analysis done
      (`evaluation/results/error_analysis.md`: garbled legacy-font PDFs, year/current-version queries, English queries on
      Khmer documents, look-alike documents; fixes ranked). Test-split analysis after the test runs. Charts done: results dashboard
      https://claude.ai/artifact/KyYuwUcLMcAags69yqvjzK (private until shared from its Share menu; ranking of all runs,
      heatmaps by query type and per query, English vs Khmer, quality vs latency, model choice, LADR, fusion, boost and
      rerank sweeps). Data from `evaluation/viz/export.py` (run from `backend/`, writes `evaluation/viz/*.json`); rerun and
      re-upload after human labels are imported.

### Phase 5: Application (Application Engineer, weeks 1-5) — `[~]`
- [~] FastAPI (`govkh/api.py`): health, methods, search, documents, feedback, admin stats; answer (RAG) — 7
- [~] React UI (`frontend/`, search page + document panel; see TEAM_TODO 5.x for what is missing): bilingual search, method selector, filters, results with official badge and status warning, document view, RAG citations view, admin counts — 13.1.
      2026-11-29: LADR methods listed; "Rerank results" and "Prefer current versions" switches (API `rerank`/`boost`,
      kept in the URL as `rerank=1` / `current=1`); warm search about 1.2 s, about 2 s with reranking; "Answer · ឆ្លើយ" button shows the cited answer above
      the results (citations open the document panel, refusal state, status warnings, not-legal-advice notice)
      2026-11-30: a citation opens the panel scrolled to the cited chunk, highlighted (also across page breaks), with
      article / section / page; `GET /api/documents/{id}?chunk_id=` returns the span (located verbatim: 200/200 sampled
      chunks found). Page text wraps long unbroken runs (garbled pages no longer scroll sideways). TEAM_TODO 5.9 done
- [~] Public demo (2026-11-30): `./demo.sh` runs the database, API, built frontend (`vite preview`) and a Cloudflare
      quick tunnel from the laptop; tested end to end through the public link (search, cited passage, Gemini answer;
      warm search with rerank ~3.5 s, first search ~35 s). Free hosting checked and rejected: HF free accounts get only
      Static Spaces + 2 ZeroGPU (Gradio-only) Spaces, CPU Basic/Docker need PRO; Oracle free VM would fit but needs a card.
      README has run and demo steps.
- [ ] Docker Compose for app + API + DB — 17.1

### Phase 6: Integration and delivery (all, week 5) — `[ ]`
- [ ] Freeze corpus and configs, rerun benchmark, validate provenance
- [ ] Final report, slides, demo

## 4. Existing work outside the crawler

- `experiments/KhmerIR_Complete_Retrieval_Benchmark.ipynb` with `khmerir_results/` and `segmentation_gold.csv`:
  an earlier retrieval benchmark notebook by the user. Check it before building Phase 3; it may already
  cover BM25 variants and segmentation tests.
- `Docs/AI_Technology_Hybrid_Multimodal_IR_Project_Proposal.docx`: an older, different proposal. Ignore.

## 5. Quick reference

### Crawler (run from `Project/crawler`)

```bash
../.venv/bin/python -m govkh_crawler status                                   # per-source progress
setsid nohup ./full_crawl.sh >> data/logs/full_crawl.out 2>&1 < /dev/null &   # resume full crawl (detached)
kill -TERM $(pgrep -f "bash ./full_crawl.sh"); kill -INT $(pgrep -f "python -m govkh_crawler")   # stop cleanly
../.venv/bin/python -m govkh_crawler process                                  # rebuild manifest + report (offline)
../.venv/bin/python report_xlsx.py . ../Docs/GovKH_Crawl_Status_Report.xlsx   # rebuild Excel report
../.venv/bin/python -m pytest                                                 # tests
```

- Details: `crawler/README.md`. Registry: `crawler/config/sources.yaml`. Settings: `crawler/config/settings.yaml`.
- Do not run `pkill -f` / `kill $(pgrep -f ...)` from a shell command whose own text matches the pattern; it kills itself.
- Downstream input contract: `data/manifest/manifest.jsonl` (first 16 fields = `sources` table of section 11),
  originals at `data/<storage_uri>`, pre-extracted text at `data/<text_uri>`, `needs_ocr` flag, `relations.jsonl`.

### Backend (run from `Project/backend`)

```bash
pg_ctl -D ../.local/pg -l ../.local/pg.log -w start        # start the database (port 5433) after a reboot
psql -h 127.0.0.1 -p 5433 -U govkh govkh                   # SQL shell
P=../.venv/bin/python
$P -m govkh initdb; $P -m govkh load; $P -m govkh parse    # schema, manifest -> sources, text
$P -m govkh ocr --workers 12; $P -m govkh parse            # OCR (hours), then pick up the results
$P -m govkh enrich [--llm]; $P -m govkh chunk; $P -m govkh index; $P -m govkh embed
$P -m govkh stats                                          # corpus, chunk, index and query counts
$P -m govkh queries; $P -m govkh run --strategy structure --split dev   # evaluation runs (TREC + search_runs)
$P -m govkh pool; $P -m govkh label; $P -m govkh qrels; $P -m govkh metrics   # pools -> model labels -> qrels -> tables
$P ../evaluation/viz/export.py                                                # metrics -> evaluation/viz/*.json for the dashboard
$P -m govkh.model_choice                                   # embedding model comparison -> evaluation/results/model_choice.md
../.venv/bin/uvicorn govkh.api:app --port 8000             # API, docs at http://127.0.0.1:8000/docs
../.venv/bin/python -m pytest                              # backend tests
```

Frontend (from `Project/frontend`): `npm install` once, then `npm run dev` (http://localhost:5173, proxies `/api`).

- Every step is incremental. Settings and env overrides: `backend/govkh/config.py`. Logs: `backend/data/logs/`.
- Search entry point for the API and evaluation: `retrieval.search(query, method, k, strategy, filters)`.
- Indexes: `backend/data/index/<structure|fixed>/`. Low-level API: `lexical.get(strategy).bm25(query, mode, k)`,
  `.tfidf()`, `.boolean()` return **row positions** (map them with `.chunk_ids`); `dense.get(strategy).search(query, k, ann=False)`.

## 6. Decisions and constraints already made

- `contact` in the crawler User-Agent stays empty (user decision).
- Google Drive files embedded on official pages are downloaded even though Drive's robots.txt disallows
  its download endpoint (user decision; `fetch_embedded_files` in settings).
- Bot protection is never bypassed. Not crawlable: MEF, NBC, MoI, TRC, MFAIC (challenge/WAF even in a
  headless browser). MoI direct crawl returns Cloudflare 403; MoI content reaches corpus via ODC archive (62 records). MoEYS is partly blocked (firewall rejects file downloads; 12 kept, 300 not collectable). Also off: NSSF (no content), MLVT (HTTP 500), Senate (photo galleries), NIS and
  National Assembly (unreachable).
- Press releases are kept, indexed and counted toward 10,001 (team decision 2026-11-27): they serve the announcements
  query type and recent events. They stay flagged `is_press` so search can filter or down-weight them, and the report
  states both counts (38,819 with, 13,363 without). Confirm with the lecturer that news items count as documents.
- OCM press and MoE WordPress APIs are very slow (35-140 s per batch); MRD posts API returns 500, so MRD uses its sitemap.
- If the corpus falls short: add ODC `library_record` items issued by government bodies, retry NIS/National
  Assembly/MLVT, widen date ranges (proposal 6.3), or ask the lecturer about the counting rule.
- Embedding model: **EmbeddingGemma 2** (`google/embeddinggemma-2`, user decision 2026-11-28). Tied with BGE-M3 on the 40 dev
  queries (Recall@20 0.880 both, MRR 0.762 vs 0.789, p > 0.5); chosen for speed, 768-dim vectors and lower GPU memory.
  BGE-M3's stronger Khmer top-1 is to be recovered by the cross-encoder reranker (3.12).
- Retrieval settings frozen on dev before the test split (2026-11-29): hybrid BM25 weight km 0.5 / en 0; reranker top 10,
  256 tokens; boost off by default. On the 4 GB GPU run with `GOVKH_EMBED_DEVICE=cpu` so the reranker gets the GPU.
- Database: Docker cannot be started without sudo, so development uses a user-owned PostgreSQL 18 cluster at
  `Project/.local/pg`, port 5433, user and database `govkh`, trust auth on localhost.
- pgvector is not installed (building it locally was blocked). `dense.py` uses pgvector when the extension exists and
  otherwise keeps vectors in a float16 matrix file with hnswlib for HNSW. The pgvector path is untested.
- Tesseract Khmer model: `backend/data/tessdata/khm.traineddata` (tessdata_best). About 2.5 s per page.
- GPU (GTX 1650, 4 GB): BGE-M3 runs at about 4.2 chunks/s in float32 for 400-500 token chunks; float16 is slower (1.0).
  A full corpus of ~150k chunks would take about 10 hours. Options: embed the `structure` strategy only, cap the
  sequence length, or pick a smaller model in the model-choice step.
- Language model: `OPENAI_API_KEY` is set, but on 2026-11-28 the account had **no credits** (HTTP 429 insufficient_quota).
  Default model `gpt-4.1-mini`. Not used yet.
- Evaluation is planned at document level (qrels keyed by `source_id`) so both chunking strategies share judgments.
- Licence: MIT for code; collected documents are not redistributed.

# GovKH Search frontend

React + TypeScript + Vite + Tailwind CSS. One search page with a method and chunking selector, document-type and
press-release filters, result cards (official-source badge, status warnings, press label, excerpt, original link,
relevance feedback) and a document panel (page text, OCR note, related documents).

## Run (development)

Start the API first, from `Project/backend` (the database must be running, see `PROGRESS.md` section 5):

```bash
../.venv/bin/uvicorn govkh.api:app --port 8000
```

Then, from `Project/frontend`:

```bash
npm install        # first time only
npm run dev        # http://localhost:5173
```

Vite proxies `/api` to `http://127.0.0.1:8000`; set `GOVKH_API` to point elsewhere. Searches are kept in the URL
(`?q=…&method=…&strategy=…`), so a search can be shared.

## Files

- `src/api.ts`: types and calls, kept in sync with `backend/govkh/retrieval.py` and `api.py`.
- `src/App.tsx`: the page, result card and document panel.

## Not built yet (TEAM_TODO.md section 5)

Wireframe review (5.1), shadcn/ui components, institution / year / language / status filters in the UI (the API
already accepts them, 5.6), pagination (5.7), the RAG answer view (5.9, needs the answer endpoint), the admin view
(5.11), the labelling helper (5.12) and Docker Compose (5.13).

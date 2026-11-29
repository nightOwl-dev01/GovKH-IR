import { useEffect, useState, type FormEvent } from 'react'
import * as api from './api'
import type { DocumentView, MethodInfo, Result, SearchResponse } from './api'

const METHOD_LABELS: Record<string, string> = {
  bm25_word: 'BM25 (word)',
  bm25_trigram: 'BM25 (trigram)',
  bm25_nosplit: 'BM25 (no segmentation)',
  tfidf: 'TF-IDF',
  boolean: 'Boolean',
  dense: 'Dense',
  hybrid: 'Hybrid (RRF)',
  ladr: 'LADR (proactive)',
  ladr_adaptive: 'LADR (adaptive)',
}

const DOC_TYPES: [string, string][] = [
  ['', 'All types · គ្រប់ប្រភេទ'],
  ['legal_instrument', 'Legal instruments · លិខិតបទដ្ឋានគតិយុត្ត'],
  ['procedure', 'Procedures · នីតិវិធី'],
  ['form_fee', 'Forms and fees · ទម្រង់ និងតម្លៃសេវា'],
  ['announcement', 'Announcements · សេចក្តីជូនដំណឹង'],
  ['report', 'Reports · របាយការណ៍'],
]

const STATUS_STYLE: Record<string, [string, string]> = {
  in_force: ['In force · កំពុងអនុវត្ត', 'bg-emerald-100 text-emerald-800'],
  amended: ['Amended · បានធ្វើវិសោធនកម្ម', 'bg-amber-100 text-amber-900'],
  repealed: ['Repealed · ត្រូវបានលុបចោល', 'bg-red-100 text-red-800'],
}

// Searches are reflected in the URL so they can be shared and survive a reload.
function readUrl() {
  const p = new URLSearchParams(window.location.search)
  return {
    q: p.get('q') ?? '',
    method: p.get('method') ?? 'bm25_word',
    strategy: p.get('strategy') ?? 'structure',
    includePress: p.get('press') !== '0',
    docType: p.get('type') ?? '',
    rerank: p.get('rerank') === '1',
    boost: p.get('current') === '1',
  }
}

export default function App() {
  const initial = readUrl()
  const [q, setQ] = useState(initial.q)
  const [method, setMethod] = useState(initial.method)
  const [strategy, setStrategy] = useState(initial.strategy)
  const [includePress, setIncludePress] = useState(initial.includePress)
  const [docType, setDocType] = useState(initial.docType)
  const [rerank, setRerank] = useState(initial.rerank)
  const [boost, setBoost] = useState(initial.boost)
  const [shown, setShown] = useState({ rerank: false, boost: false }) // options used for the results on screen
  const [available, setAvailable] = useState<MethodInfo[]>([])
  const [res, setRes] = useState<SearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [openDoc, setOpenDoc] = useState<string | null>(null)

  useEffect(() => {
    api.methods().then(setAvailable).catch(() => setAvailable([]))
    if (initial.q) run(initial)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function run(p = { q, method, strategy, includePress, docType, rerank, boost }) {
    if (!p.q.trim()) return
    setLoading(true)
    setError('')
    const url = new URLSearchParams({ q: p.q, method: p.method, strategy: p.strategy })
    if (!p.includePress) url.set('press', '0')
    if (p.docType) url.set('type', p.docType)
    if (p.rerank) url.set('rerank', '1')
    if (p.boost) url.set('current', '1')
    window.history.replaceState(null, '', `?${url}`)
    try {
      setRes(await api.search({ ...p, docType: p.docType || undefined }))
      setShown({ rerank: p.rerank, boost: p.boost })
    } catch (e) {
      setRes(null)
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    run()
  }
  const methodsFor = available.filter((m) => m.strategy === strategy)

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white">
        <div className="mx-auto max-w-5xl px-4 py-4">
          <h1 className="text-xl font-semibold">GovKH Search · ស្វែងរកឯកសាររដ្ឋាភិបាល</h1>
          <p className="text-sm text-slate-600">
            Official Cambodian government documents, in Khmer and English.
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-6">
        <form onSubmit={onSubmit} className="space-y-3">
          <div className="flex gap-2">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="ស្វែងរក… / Search, e.g. អត្តសញ្ញាណប័ណ្ណ or value added tax"
              className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-base focus:border-blue-500 focus:outline-none"
              aria-label="Search query"
            />
            <button
              type="submit"
              disabled={loading || !q.trim()}
              className="rounded-lg bg-blue-700 px-5 py-2.5 font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
            >
              {loading ? 'Searching…' : 'Search'}
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-1.5">
              Method
              <select value={method} onChange={(e) => setMethod(e.target.value)} className="rounded border bg-white px-2 py-1">
                {(methodsFor.length ? methodsFor : Object.keys(METHOD_LABELS).map((m) => ({ method: m, available: true, reason: '' }))).map((m) => (
                  <option key={m.method} value={m.method} disabled={!m.available} title={m.reason}>
                    {METHOD_LABELS[m.method] ?? m.method}
                    {m.available ? '' : ' (not built yet)'}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1.5">
              Chunking
              <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="rounded border bg-white px-2 py-1">
                <option value="structure">Structure-aware</option>
                <option value="fixed">Fixed-size</option>
              </select>
            </label>
            <label className="flex items-center gap-1.5">
              Type
              <select value={docType} onChange={(e) => setDocType(e.target.value)} className="rounded border bg-white px-2 py-1">
                {DOC_TYPES.map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={includePress} onChange={(e) => setIncludePress(e.target.checked)} />
              Include press releases
            </label>
            <label className="flex items-center gap-1.5" title="A cross-encoder rereads the top 10 results and reorders them. Best quality on our tests; adds about a second.">
              <input type="checkbox" checked={rerank} onChange={(e) => setRerank(e.target.checked)} />
              Rerank results (slower)
            </label>
            <label className="flex items-center gap-1.5" title="Moves repealed and amended documents down and recent ones up. Most documents have no known status, so the effect is small.">
              <input type="checkbox" checked={boost} onChange={(e) => setBoost(e.target.checked)} />
              Prefer current versions
            </label>
          </div>
        </form>

        <p className="mt-4 rounded border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
          This service gives information with its official sources. It is not legal advice. ·
          សេវានេះផ្ដល់ព័ត៌មានព្រមទាំងប្រភពផ្លូវការ មិនមែនជាការប្រឹក្សាផ្លូវច្បាប់ទេ។
        </p>

        {error && <div className="mt-4 rounded border border-red-200 bg-red-50 px-4 py-3 text-red-800">{error}</div>}

        {res && (
          <section className="mt-5">
            <p className="mb-3 text-sm text-slate-600">
              {res.results.length} documents · {METHOD_LABELS[res.method] ?? res.method} · {res.strategy} ·{' '}
              query language {res.query.language}
              {shown.rerank && <> · reranked</>}
              {shown.boost && <> · current versions preferred</>}
              {res.query.references.length > 0 && <> · reference {res.query.references.join(', ')}</>} · {res.latency_ms} ms
            </p>
            {res.results.length === 0 && (
              <p className="rounded border bg-white px-4 py-6 text-center text-slate-600">
                No official documents matched. Try other words, another method, or include press releases. ·
                រកមិនឃើញឯកសារផ្លូវការទេ។
              </p>
            )}
            <ol className="space-y-3">
              {res.results.map((r) => (
                <ResultCard key={r.source_id} r={r} query={res.query.text} method={res.method} onOpen={() => setOpenDoc(r.source_id)} />
              ))}
            </ol>
          </section>
        )}
      </main>

      {openDoc && <DocumentPanel id={openDoc} onClose={() => setOpenDoc(null)} onOpen={setOpenDoc} />}
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const s = STATUS_STYLE[status]
  return s ? <span className={`rounded px-2 py-0.5 text-xs font-semibold ${s[1]}`}>{s[0]}</span> : null
}

function ResultCard({ r, query, method, onOpen }: { r: Result; query: string; method: string; onOpen: () => void }) {
  const [fb, setFb] = useState<'' | 'yes' | 'no' | 'error'>('')
  const send = (relevant: boolean) =>
    api.sendFeedback(query, method, r.source_id, relevant).then(() => setFb(relevant ? 'yes' : 'no'), () => setFb('error'))

  return (
    <li className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded bg-blue-50 px-2 py-0.5 font-semibold text-blue-800">✓ Official source</span>
        {r.exact_match && <span className="rounded bg-violet-100 px-2 py-0.5 font-semibold text-violet-800">Exact reference</span>}
        {r.is_press && <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">Press release · ព័ត៌មាន</span>}
        <StatusBadge status={r.status} />
      </div>
      <button onClick={onOpen} className="text-left text-lg font-semibold text-blue-800 hover:underline">
        {r.rank}. {r.title || '(untitled)'}
      </button>
      <p className="mt-0.5 text-sm text-slate-600">
        {r.institution}
        {r.doc_number && <> · No. {r.doc_number}</>}
        {r.issue_date && <> · {r.issue_date}</>}
        {r.page_number != null && <> · page {r.page_number}</>}
      </p>
      {r.status === 'repealed' && (
        <p className="mt-2 rounded bg-red-50 px-3 py-1.5 text-sm text-red-800">
          ⚠ This document has been repealed. Check the replacing document before relying on it.
        </p>
      )}
      {r.status === 'amended' && (
        <p className="mt-2 rounded bg-amber-50 px-3 py-1.5 text-sm text-amber-900">
          ⚠ This document has been amended. Some provisions may have changed.
        </p>
      )}
      {r.excerpt && <p className="mt-2 text-sm text-slate-800">{r.excerpt}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
        <a href={r.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
          Original ↗
        </a>
        <span className="text-slate-400">|</span>
        {fb === '' ? (
          <>
            <span className="text-slate-500">Relevant?</span>
            <button onClick={() => send(true)} className="rounded border px-2 py-0.5 hover:bg-slate-50">Yes</button>
            <button onClick={() => send(false)} className="rounded border px-2 py-0.5 hover:bg-slate-50">No</button>
          </>
        ) : (
          <span className="text-slate-500">{fb === 'error' ? 'Could not save feedback' : 'Thanks for the feedback'}</span>
        )}
      </div>
    </li>
  )
}

function DocumentPanel({ id, onClose, onOpen }: { id: string; onClose: () => void; onOpen: (id: string) => void }) {
  const [doc, setDoc] = useState<DocumentView | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setDoc(null)
    setError('')
    api.documentView(id).then(setDoc, (e) => setError(String(e.message ?? e)))
  }, [id])

  return (
    <div className="fixed inset-0 z-10 flex justify-end bg-black/30" onClick={onClose}>
      <aside className="h-full w-full max-w-3xl overflow-y-auto bg-white p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <button onClick={onClose} className="float-right rounded border px-3 py-1 text-sm hover:bg-slate-50">
          Close
        </button>
        {error && <p className="text-red-700">{error}</p>}
        {!doc && !error && <p className="text-slate-500">Loading…</p>}
        {doc && (
          <>
            <h2 className="pr-20 text-xl font-semibold">{doc.title || '(untitled)'}</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-slate-600">
              <span>{doc.institution}</span>
              {doc.doc_number && <span>· No. {doc.doc_number}</span>}
              {doc.issue_date && <span>· {doc.issue_date}</span>}
              <StatusBadge status={doc.status} />
              {doc.is_press && <span className="rounded bg-slate-100 px-2 py-0.5 text-xs">Press release</span>}
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {doc.file_type.toUpperCase()}
              {doc.page_count != null && <> · {doc.page_count} pages</>}
              {doc.ocr_used && <> · text from OCR (confidence {doc.ocr_confidence?.toFixed(0)})</>} ·{' '}
              <a href={doc.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                original file ↗
              </a>
            </p>

            {doc.related.length > 0 && (
              <div className="mt-4 rounded border bg-slate-50 p-3 text-sm">
                <p className="mb-1 font-semibold">Related documents</p>
                <ul className="space-y-1">
                  {doc.related.map((r) => (
                    <li key={`${r.source_id}-${r.relation}-${r.direction}`}>
                      <span className="text-slate-500">
                        {r.direction === 'incoming' ? `${r.relation} this document:` : `this document ${r.relation}:`}
                      </span>{' '}
                      <button onClick={() => onOpen(r.source_id)} className="text-left text-blue-700 hover:underline">
                        {r.title || r.source_id}
                      </button>
                      {r.doc_number && <span className="text-slate-500"> (No. {r.doc_number})</span>}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="mt-5 space-y-4">
              {doc.pages.map((p, i) =>
                p.trim() ? (
                  <section key={i}>
                    {doc.pages.length > 1 && <p className="mb-1 text-xs font-semibold text-slate-500">Page {i + 1}</p>}
                    <p className="whitespace-pre-wrap text-sm leading-7">{p}</p>
                  </section>
                ) : null,
              )}
            </div>
          </>
        )}
      </aside>
    </div>
  )
}

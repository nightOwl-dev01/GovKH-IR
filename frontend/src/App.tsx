import { useEffect, useRef, useState, type FormEvent } from 'react'
import * as api from './api'
import type { Answer, DocumentView, MethodInfo, Result, SearchResponse } from './api'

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

// Example questions in both languages, taken from the dev queries (evaluation/queries.jsonl) so they find documents.
const SUGGESTIONS = [
  'នីតិវិធីស្នើសុំអត្តសញ្ញាណប័ណ្ណសញ្ជាតិខ្មែរ',
  'What documents do I need for an ordinary passport?',
  'ប្រាក់ឈ្នួលអប្បបរមាកម្មករវាយនភណ្ឌ កាត់ដេរ ឆ្នាំ២០២៦',
  'How do I file tax returns online?',
  'កាលបរិច្ឆេទកំណត់ដាក់លិខិតប្រកាសពន្ធ និងបង់ប្រាក់ពន្ធប្រចាំខែ',
  'Which office issues construction permits?',
]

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
  const [openDoc, setOpenDoc] = useState<OpenDoc | null>(null) // chunk: scroll to and mark this cited passage
  const [ans, setAns] = useState<Answer | null>(null)
  const [asking, setAsking] = useState(false)
  const [askError, setAskError] = useState('')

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

  // A cited answer from the top documents (POST /api/answer); the search results stay below it.
  async function ask() {
    if (!q.trim()) return
    setAsking(true)
    setAskError('')
    setAns(null)
    try {
      setAns(await api.answer(q, method, true))
    } catch (e) {
      setAskError(e instanceof Error ? e.message : String(e))
    } finally {
      setAsking(false)
    }
    if (!res || res.query.text !== q) run()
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
            <button
              type="button"
              onClick={ask}
              disabled={asking || !q.trim()}
              title="Write an answer from the top official documents, with citations"
              className="rounded-lg border border-blue-700 bg-white px-5 py-2.5 font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-50"
            >
              {asking ? 'Answering…' : 'Answer · ឆ្លើយ'}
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

        {!res && !ans && !loading && (
          <div className="mt-4">
            <p className="mb-2 text-sm text-slate-600">Try a question · សាកល្បងសំណួរ</p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => {
                    setQ(s)
                    run({ q: s, method, strategy, includePress, docType, rerank, boost })
                  }}
                  className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 hover:border-blue-500 hover:bg-blue-50 hover:text-blue-800"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        <p className="mt-4 rounded border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
          This service gives information with its official sources. It is not legal advice. ·
          សេវានេះផ្ដល់ព័ត៌មានព្រមទាំងប្រភពផ្លូវការ មិនមែនជាការប្រឹក្សាផ្លូវច្បាប់ទេ។
        </p>

        {askError && (
          <div className="mt-4 rounded border border-red-200 bg-red-50 px-4 py-3 text-red-800">Could not get an answer: {askError}</div>
        )}
        {asking && <div className="mt-4 rounded border bg-white px-4 py-3 text-slate-600">Reading the top documents and writing an answer…</div>}
        {ans && <AnswerCard a={ans} onOpen={(id, chunk) => setOpenDoc({ id, chunk })} />}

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
                <ResultCard key={r.source_id} r={r} query={res.query.text} method={res.method} onOpen={() => setOpenDoc({ id: r.source_id })} />
              ))}
            </ol>
          </section>
        )}
      </main>

      {openDoc && (
        <DocumentPanel id={openDoc.id} chunk={openDoc.chunk} onClose={() => setOpenDoc(null)} onOpen={(id) => setOpenDoc({ id })} />
      )}
    </div>
  )
}

type OpenDoc = { id: string; chunk?: number | null }

function AnswerCard({ a, onOpen }: { a: Answer; onOpen: (id: string, chunk: number | null) => void }) {
  const byN = new Map(a.context.map((c) => [c.n, c]))
  const cite = (n: number, key: string) => {
    const c = byN.get(n)
    return c ? (
      <button key={key} type="button" onClick={() => onOpen(c.source_id, c.chunk_id)} title={c.title}
        className="mx-0.5 rounded bg-blue-100 px-1 text-xs font-semibold text-blue-800 hover:bg-blue-200">
        {c.n}
      </button>
    ) : null
  }
  return (
    <section className="mt-5 rounded-lg border border-blue-200 bg-white p-4" aria-label="Answer">
      <h2 className="mb-2 text-sm font-semibold text-blue-900">Answer from official sources · ចម្លើយពីប្រភពផ្លូវការ</h2>
      {a.refused ? (
        <p className="rounded bg-slate-100 px-3 py-2 text-slate-700">
          {a.answer} The documents found do not answer this question; try the search results below or other words.
        </p>
      ) : (
        <Markdown text={a.answer} cite={cite} />
      )}
      {a.warnings.map((w) => (
        <p key={w} className="mt-2 rounded bg-amber-50 px-3 py-1.5 text-sm text-amber-900">⚠ {w}</p>
      ))}
      {a.citations.length > 0 && (
        <ol className="mt-3 space-y-1 border-t pt-2 text-sm">
          {a.citations.map((c) => (
            <li key={c.n} className="flex items-baseline gap-2">
              <span className="font-semibold text-blue-800">[{c.n}]</span>
              <button type="button" onClick={() => onOpen(c.source_id, c.chunk_id)} className="text-left hover:underline">
                {c.title}
              </button>
              <span className="shrink-0 text-xs text-slate-500">
                {[c.doc_number, c.issue_date?.slice(0, 4), c.institution].filter(Boolean).join(' · ')}
              </span>
              <StatusBadge status={c.status} />
            </li>
          ))}
        </ol>
      )}
      <p className="mt-3 text-xs text-slate-500">
        {a.notice} · {a.model} · {Math.round(a.retrieval_ms + a.generation_ms)} ms
      </p>
    </section>
  )
}

// The model answers in light markdown: headings, "*"/"-"/"1." lists, **bold**, *italic*, `code`, and [n] or [1, 2]
// citations. A small renderer is enough for that (no HTML is ever injected, so model output cannot add markup).
type Cite = (n: number, key: string) => React.ReactNode

function inline(text: string, cite: Cite, key: string): React.ReactNode[] {
  const out: React.ReactNode[] = []
  const re = /\*\*(.+?)\*\*|__(.+?)__|(?<![*\w])\*(?!\s)(.+?)\*(?!\*)|`([^`]+)`|\[(\d+(?:\s*,\s*\d+)*)\]/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index))
    const k = `${key}-${m.index}`
    if (m[1] ?? m[2]) out.push(<strong key={k} className="font-semibold">{inline(m[1] ?? m[2], cite, k)}</strong>)
    else if (m[3]) out.push(<em key={k}>{inline(m[3], cite, k)}</em>)
    else if (m[4]) out.push(<code key={k} className="rounded bg-slate-100 px-1 text-[0.9em]">{m[4]}</code>)
    else {
      const ns = m[5].split(/\s*,\s*/).map(Number)
      const btns = ns.map((n, i) => cite(n, `${k}-${i}`))
      out.push(...(btns.every(Boolean) ? btns : [m[0]]))
    }
    last = re.lastIndex
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

function Markdown({ text, cite }: { text: string; cite: Cite }) {
  const blocks: React.ReactNode[] = []
  let list: { ordered: boolean; items: string[] } | null = null
  let para: string[] = []
  const flushPara = () => {
    if (para.length) blocks.push(<p key={blocks.length}>{inline(para.join(' '), cite, `p${blocks.length}`)}</p>)
    para = []
  }
  const flushList = () => {
    if (!list) return
    const k = blocks.length
    const items = list.items.map((t, i) => <li key={i}>{inline(t, cite, `l${k}-${i}`)}</li>)
    blocks.push(list.ordered
      ? <ol key={k} className="list-decimal space-y-1 pl-6">{items}</ol>
      : <ul key={k} className="list-disc space-y-1 pl-6">{items}</ul>)
    list = null
  }
  for (const raw of text.split('\n')) {
    const line = raw.trim()
    const h = line.match(/^#{1,6}\s+(.*)$/)
    const li = line.match(/^(?:[*\-•]|(\d+)[.)])\s+(.*)$/)
    if (!line) { flushPara(); flushList() }
    else if (h) {
      flushPara(); flushList()
      blocks.push(<h3 key={blocks.length} className="mt-1 font-semibold text-slate-900">{inline(h[1], cite, `h${blocks.length}`)}</h3>)
    } else if (li) {
      flushPara()
      const ordered = li[1] !== undefined
      if (list && list.ordered !== ordered) flushList()
      list ??= { ordered, items: [] }
      list.items.push(li[2])
    } else if (list && /^\s{2,}/.test(raw)) list.items[list.items.length - 1] += ' ' + line  // wrapped list item
    else { flushList(); para.push(line) }
  }
  flushPara(); flushList()
  return <div className="space-y-3 leading-relaxed">{blocks}</div>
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

function DocumentPanel({ id, chunk, onClose, onOpen }: { id: string; chunk?: number | null; onClose: () => void; onOpen: (id: string) => void }) {
  const [doc, setDoc] = useState<DocumentView | null>(null)
  const [error, setError] = useState('')
  const mark = useRef<HTMLElement | null>(null)

  useEffect(() => {
    setDoc(null)
    setError('')
    api.documentView(id, chunk).then(setDoc, (e) => setError(String(e.message ?? e)))
  }, [id, chunk])

  // bring the cited passage into view once the text is on screen
  useEffect(() => {
    if (doc?.highlight) mark.current?.scrollIntoView({ block: 'center' })
  }, [doc])

  const h = doc?.highlight
  let first = true // the ref goes on the first marked piece (a passage can cross a page break)
  const pageOffsets: number[] = []
  doc?.pages.reduce((at, p) => (pageOffsets.push(at), at + p.length + 1), 0)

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

            {chunk != null && (
              <p className="mt-4 rounded border border-yellow-300 bg-yellow-50 px-3 py-2 text-sm text-yellow-900">
                {h ? (
                  <>
                    The cited passage is highlighted below
                    {[h.article_number, h.section_title, doc.pages.length > 1 ? `page ${h.page}` : ''].filter(Boolean).map((x) => ` · ${x}`)}
                    .{' '}
                    <button type="button" onClick={() => mark.current?.scrollIntoView({ block: 'center' })} className="font-semibold underline">
                      Go to passage
                    </button>
                  </>
                ) : (
                  'The cited passage could not be located in this text; the whole document is shown.'
                )}
              </p>
            )}

            <div className="mt-5 space-y-4">
              {doc.pages.map((p, i) => {
                if (!p.trim()) return null
                // the part of the highlight that falls on this page, in page-local offsets
                const a = h ? Math.max(0, h.start - pageOffsets[i]) : 0
                const b = h ? Math.min(p.length, h.end - pageOffsets[i]) : 0
                const marked = h != null && a < b
                const isFirst = marked && first
                if (marked) first = false
                return (
                  <section key={i}>
                    {doc.pages.length > 1 && <p className="mb-1 text-xs font-semibold text-slate-500">Page {i + 1}</p>}
                    <p className="whitespace-pre-wrap break-words text-sm leading-7">
                      {marked ? (
                        <>
                          {p.slice(0, a)}
                          <mark ref={isFirst ? mark : undefined} className="rounded bg-yellow-200 px-0.5 text-inherit">
                            {p.slice(a, b)}
                          </mark>
                          {p.slice(b)}
                        </>
                      ) : (
                        p
                      )}
                    </p>
                  </section>
                )
              })}
            </div>
          </>
        )}
      </aside>
    </div>
  )
}

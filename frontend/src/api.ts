// Types and calls for the GovKH Search API (backend/govkh/api.py). Keep in sync with retrieval.py's models.

export type ChunkHit = {
  chunk_id: number
  score: number
  excerpt: string
  page_number: number | null
  section_title: string
  article_number: string
}

export type Result = {
  rank: number
  source_id: string
  chunk_id: number | null
  score: number
  title: string
  excerpt: string
  institution: string
  doc_type: string
  doc_subtype: string
  doc_number: string
  issue_date: string | null
  status: 'in_force' | 'amended' | 'repealed' | 'unknown'
  url: string
  language: string
  page_number: number | null
  is_press: boolean
  exact_match: boolean
  chunks: ChunkHit[]
}

export type SearchResponse = {
  query: { text: string; language: string; references: string[] }
  method: string
  strategy: string
  k: number
  results: Result[]
  total_candidates: number
  latency_ms: number
  config_version: string
}

export type MethodInfo = { method: string; strategy: string; available: boolean; reason: string }

export type Related = {
  source_id: string
  relation: string
  direction: 'outgoing' | 'incoming'
  title: string
  doc_number: string
  issue_date: string | null
  status: string
}

export type DocumentView = {
  source_id: string
  title: string
  institution: string
  institution_km: string
  doc_type: string
  doc_subtype: string
  doc_number: string
  issue_date: string | null
  status: string
  language: string
  url: string
  landing_url: string
  is_press: boolean
  file_type: string
  parse_status: string | null
  ocr_used: boolean
  ocr_confidence: number | null
  page_count: number | null
  pages: string[]
  related: Related[]
  // set when the document was opened from a chunk (a RAG citation): [start, end) in pages.join('\f')
  highlight: Highlight | null
}

export type Highlight = {
  chunk_id: number
  start: number
  end: number
  page: number
  section_title: string
  article_number: string
}

export type SearchParams = {
  q: string
  method: string
  strategy: string
  k?: number
  includePress: boolean
  docType?: string
  rerank?: boolean // cross-encoder over the top 10 (about 1 s more)
  boost?: boolean // prefer current versions: repealed/amended down, recent up
}

async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init)
  if (!r.ok) {
    let detail = r.statusText
    try {
      detail = (await r.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return r.json() as Promise<T>
}

export function search(p: SearchParams): Promise<SearchResponse> {
  const qs = new URLSearchParams({
    q: p.q,
    method: p.method,
    strategy: p.strategy,
    k: String(p.k ?? 10),
    include_press: String(p.includePress),
  })
  if (p.docType) qs.append('doc_type', p.docType)
  if (p.rerank) qs.append('rerank', 'true')
  if (p.boost) qs.append('boost', 'true')
  return getJson(`/api/search?${qs}`)
}

export const methods = () => getJson<MethodInfo[]>('/api/methods')
export const documentView = (id: string, chunkId?: number | null) =>
  getJson<DocumentView>(`/api/documents/${encodeURIComponent(id)}${chunkId != null ? `?chunk_id=${chunkId}` : ''}`)

export function sendFeedback(query: string, method: string, source_id: string, relevant: boolean) {
  return getJson<{ feedback_id: number }>('/api/feedback', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ query, method, source_id, relevant }),
  })
}

export type Citation = {
  n: number
  source_id: string
  chunk_id: number | null
  title: string
  doc_number: string
  issue_date: string | null
  status: string
  institution: string
  url: string
}

export type Answer = {
  query: string
  language: string
  answer: string
  refused: boolean
  citations: Citation[]
  context: Citation[]
  warnings: string[]
  notice: string
  mode: string
  method: string
  model: string
  prompt_tokens: number | null
  completion_tokens: number | null
  retrieval_ms: number
  generation_ms: number
}

export function answer(q: string, method = 'ladr_adaptive', rerank = true): Promise<Answer> {
  return getJson('/api/answer', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ q, method, rerank }),
  })
}

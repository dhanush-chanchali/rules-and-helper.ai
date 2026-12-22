export interface Segment { page: number; bbox: [number, number, number, number] }

export interface Citation {
  marker: number
  chunk_id: string
  document: string
  document_id: string
  section: string
  subsection: string
  pdf_pages: number[]
  printed_pages: number[]
  content_type: string
  excerpt: string
  segments: Segment[]
}

export interface Stated<T> { value: T; source: Citation }
export interface AttendanceLimits {
  minimum: Stated<number>
  condonation: Stated<number> | null
  /** Weight of each kind of class, for example Lecture 100 and Practical 50. */
  weights: Stated<Record<string, number>> | null
}

export interface RetrievedChunk { chunk_id: string; heading: string; pdf_pages: number[]; score: number | null }

export interface ChatResponse {
  conversation_id: string
  question: string
  search_query: string
  answer: string
  answered: boolean
  citations: Citation[]
  warnings: string[]
  retrieved: RetrievedChunk[]
  model: string
  latency_ms: number
}

export type DocumentKind = 'rules' | 'study'

export interface SummaryPart { title: string; pages: number[]; text: string }
export interface Summary { overview: string; questions: string[]; parts: SummaryPart[]; model: string }

export interface DocumentStatus {
  id: string
  document: string
  official: boolean
  kind: 'official' | DocumentKind
  skipped_images: number
  printed_offset: number | null
  ocr_pages: number[]
  unread_pages: number[]
  indexed: boolean
  pages: number
  chunks: number
  sections: number
  table_chunks: number
  sha256: string
  embedding_model: string
  reranker_model: string
}

export interface Health {
  status: 'ok' | 'degraded'
  index_ready: boolean
  llm: { provider: string; model: string; ready: boolean; problem: string | null }
}

export interface SectionInfo { section: string; first_page: number; chunks: number }

export interface EvalResult {
  id: string
  category: string
  question: string
  expected_pages: number[][]
  answer: string
  answered: boolean
  citations: Pick<Citation, 'section' | 'subsection' | 'pdf_pages' | 'printed_pages'>[]
  facts_total: number
  facts_missing: string[]
  forbidden_found: string[]
  citations_ok: boolean
  latency_ms: number
  passed: boolean
}

export interface EvalReport {
  scope: string
  model: string
  finished_at: string
  summary: {
    passed: number
    total: number
    fact_coverage: number | null
    citation_coverage: number | null
    citation_precision: number | null
    out_of_scope_rejection: number | null
    median_latency_ms: number | null
  }
  results: EvalResult[]
}

export type EvalScope = 'official' | 'all'

export interface EvalState {
  running: boolean
  scope: EvalScope | null
  done: number
  total: number
  error: string | null
  reports: Partial<Record<EvalScope, EvalReport>>
}

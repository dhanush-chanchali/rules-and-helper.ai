import type { AttendanceLimits, ChatResponse, Citation, DocumentKind, DocumentStatus, EvalScope, EvalState, Health, SectionInfo, Summary, SummaryPart } from '../types/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, init)
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `The server returned an error (${response.status}).`)
  }
  return response.status === 204 ? (null as T) : response.json()
}

export const api = {
  health: () => request<Health>('/health'),
  documents: (kind: DocumentKind) => request<DocumentStatus[]>(`/documents?kind=${kind}`),
  upload: (file: File, kind: DocumentKind) =>
    request<DocumentStatus>(`/documents?kind=${kind}&name=${encodeURIComponent(file.name.slice(0, 200))}`, {
      method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
    }),
  remove: (id: string) => request<null>(`/documents/${id}`, { method: 'DELETE' }),
  attendance: (doc: string) => request<AttendanceLimits>(`/document/attendance?doc=${doc}`),
  highlights: (doc: string) => request<Citation[]>(`/document/highlights?doc=${doc}`),
  summary: (id: string) => request<Summary | null>(`/documents/${id}/summary`),
  sections: (doc: string) => request<SectionInfo[]>(`/document/sections?doc=${doc}`),
  evaluation: () => request<EvalState>('/evaluate/results'),
  startEvaluation: (scope: EvalScope) =>
    request<EvalState>('/evaluate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope }),
    }),
}

export const pageImage = (doc: string, page: number) => `/api/document/pages/${page}/image?doc=${doc}`
export const pdfLink = (doc: string, page: number) => `/api/document/file?doc=${doc}#page=${page}`

interface StreamHandlers {
  onStatus: (text: string) => void
  onToken: (text: string) => void
  onFinal: (response: ChatResponse) => void
}

/** Sends a question and reads the server-sent events. Rejects on any failure. */
export async function streamChat(question: string, conversationId: string, documentId: string, signal: AbortSignal, on: StreamHandlers) {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, conversation_id: conversationId, document_id: documentId }),
    signal,
  })
  let finished = false
  await readEvents(response, (name, data) => {
    if (name === 'status') on.onStatus(data as string)
    else if (name === 'token') on.onToken(data as string)
    else if (name === 'final') { finished = true; on.onFinal(data as ChatResponse) }
  })
  if (!finished) throw new Error('The answer was cut off. Please try again.')
}

interface SummaryHandlers {
  onPart: (part: { title: string; pages: number[]; number: number; total: number }) => void
  onToken: (text: string) => void
  onPartDone: (part: SummaryPart) => void
  onOverview: () => void
  onFinal: (summary: Summary) => void
}

export async function streamSummary(id: string, signal: AbortSignal, on: SummaryHandlers) {
  const response = await fetch(`/api/documents/${id}/summary`, { method: 'POST', signal })
  let finished = false
  await readEvents(response, (name, data) => {
    if (name === 'part') on.onPart(data as Parameters<SummaryHandlers['onPart']>[0])
    else if (name === 'token') on.onToken(data as string)
    else if (name === 'part_done') on.onPartDone(data as SummaryPart)
    else if (name === 'overview') on.onOverview()
    else if (name === 'final') { finished = true; on.onFinal(data as Summary) }
  })
  if (!finished) throw new Error('The summary was cut off. Please try again.')
}

/** Reads server-sent events until the response ends. Rejects on a failed request or an error event. */
async function readEvents(response: Response, onEvent: (name: string, data: unknown) => void) {
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `The server returned an error (${response.status}).`)
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    const events = buffer.split('\n\n')
    buffer = events.pop() ?? ''
    for (const raw of events) {
      const name = /^event: (.*)$/m.exec(raw)?.[1]
      const data = JSON.parse(/^data: (.*)$/m.exec(raw)?.[1] ?? 'null')
      if (name === 'error') throw new Error(data)
      if (name) onEvent(name, data)
    }
  }
}

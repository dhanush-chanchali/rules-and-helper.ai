import { useCallback, useEffect, useRef, useState } from 'react'
import { api, streamSummary } from '../services/api'
import type { SummaryPart } from '../types/api'

export interface SummaryState {
  state: 'idle' | 'loading' | 'working' | 'done' | 'stopped' | 'error'
  parts: SummaryPart[]
  overview: string
  questions: string[]
  progress: string
  error: string
}
const EMPTY: SummaryState = { state: 'idle', parts: [], overview: '', questions: [], progress: '', error: '' }

/** The summary of one document: loads the saved one, or writes it the first time the document is opened. */
export function useSummary(id: string, visible: boolean) {
  const [summary, setSummary] = useState<SummaryState>(EMPTY)
  const controller = useRef<AbortController | null>(null)
  const opened = useRef('')

  const create = useCallback(async (doc: string) => {
    controller.current?.abort()
    const abort = new AbortController()
    controller.current = abort
    const update = (change: (s: SummaryState) => Partial<SummaryState>) =>
      setSummary((s) => (controller.current === abort ? { ...s, ...change(s) } : s))
    setSummary({ ...EMPTY, state: 'working', progress: 'Starting' })
    let writing: 'part' | 'overview' = 'part'
    const last = (parts: SummaryPart[], part: (p: SummaryPart) => SummaryPart) => parts.map((p, i) => (i === parts.length - 1 ? part(p) : p))
    try {
      await streamSummary(doc, abort.signal, {
        onPart: (p) => update((s) => ({ progress: `Reading part ${p.number} of ${p.total}`, parts: [...s.parts, { title: p.title, pages: p.pages, text: '' }] })),
        onToken: (t) => update((s) => (writing === 'overview' ? { overview: s.overview + t } : { parts: last(s.parts, (p) => ({ ...p, text: p.text + t })) })),
        onPartDone: (done) => update((s) => ({ parts: last(s.parts, () => done) })),
        onOverview: () => { writing = 'overview'; update(() => ({ progress: 'Writing the overview' })) },
        onFinal: (f) => update(() => ({ state: 'done', overview: f.overview, questions: f.questions, parts: f.parts })),
      })
    } catch (e) {
      if (!abort.signal.aborted) update(() => ({ state: 'error', error: e instanceof TypeError ? 'Cannot reach the server. Check that the backend is running.' : (e as Error).message }))
    }
  }, [])

  const stop = useCallback(() => {
    controller.current?.abort()
    setSummary((s) => (s.state === 'working' ? { ...s, state: 'stopped' } : s))
  }, [])

  useEffect(() => {
    if (id === opened.current || (id && !visible)) return
    opened.current = id
    controller.current?.abort()
    controller.current = null
    setSummary(id ? { ...EMPTY, state: 'loading' } : EMPTY)
    if (!id) return
    api.summary(id).then((saved) => {
      if (opened.current !== id) return
      if (saved) setSummary({ ...EMPTY, ...saved, state: 'done' })
      else create(id)
    }, (e: Error) => { if (opened.current === id) setSummary({ ...EMPTY, state: 'error', error: e.message }) })
  }, [id, visible, create])

  return { ...summary, create: () => create(id), stop }
}

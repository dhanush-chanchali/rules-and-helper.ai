import { SquarePen } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { useChat } from '../hooks/useChat'
import type { Citation } from '../types/api'
import { Composer } from './Composer'
import { TurnView } from './TurnView'

interface Props {
  chat: ReturnType<typeof useChat>
  document?: string
  source: Citation | null
  onSource: (c: Citation | null) => void
}

/** The questions and answers so far, with the question box below. */
export function Conversation({ chat, document, source, onSource }: Props) {
  const { turns, busy, ask, stop, clear } = chat
  const scroller = useRef<HTMLDivElement>(null)
  const pinned = useRef(true)

  // Follow the answer as it is written, unless the reader has scrolled up.
  useEffect(() => {
    const el = scroller.current
    if (el && pinned.current && busy) el.scrollTop = el.scrollHeight
  }, [turns, busy])

  const send = (question: string, replaceId?: string) => { pinned.current = true; onSource(null); ask(question, replaceId) }

  return (
    <>
      <div className="flex items-center justify-between gap-3 border-b border-line bg-white px-5 py-2.5">
        <p className="min-w-0 truncate text-sm text-soft">Answering from {document}</p>
        <button onClick={() => { clear(); onSource(null) }} className="inline-flex shrink-0 items-center gap-1.5 rounded-md px-2 py-1 text-sm text-soft hover:bg-paper hover:text-ink">
          <SquarePen size={15} />New conversation
        </button>
      </div>
      <div ref={scroller} className="flex-1 overflow-y-auto"
        onScroll={(e) => { const el = e.currentTarget; pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80 }}>
        <div className="mx-auto max-w-3xl divide-y divide-line px-5">
          {turns.map((t) => (
            <TurnView key={t.id} turn={t} busy={busy} activeId={source?.chunk_id} onOpen={onSource} onRetry={() => send(t.question, t.id)} />
          ))}
        </div>
      </div>
      <div className="mx-auto w-full max-w-3xl px-5 pb-6 pt-2"><Composer busy={busy} onAsk={send} onStop={stop} /></div>
    </>
  )
}

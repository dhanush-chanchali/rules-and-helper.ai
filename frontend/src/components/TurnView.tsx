import { motion } from 'framer-motion'
import { AlertTriangle, Check, Copy, FileSearch, LoaderCircle, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import type { Turn } from '../hooks/useChat'
import type { Citation } from '../types/api'
import { Answer } from './Answer'
import { SourceList } from './SourceList'

interface Props {
  turn: Turn
  busy: boolean
  activeId?: string
  onOpen: (c: Citation) => void
  onRetry: () => void
}

const action = 'inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm text-soft hover:bg-white hover:text-ink disabled:opacity-40'

export function TurnView({ turn, busy, activeId, onOpen, onRetry }: Props) {
  const [copied, setCopied] = useState(false)
  const r = turn.response

  const copy = async () => {
    const sources = r?.citations.map((c) => `[${c.marker}] ${c.section}, PDF page ${c.pdf_pages.join(', ')}`).join('\n')
    await navigator.clipboard.writeText([turn.text, sources && `Sources\n${sources}`].filter(Boolean).join('\n\n'))
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <motion.article initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }} className="py-10">
      <h2 className="font-serif text-[1.75rem] leading-tight tracking-tight text-navy sm:text-[2rem]">{turn.question}</h2>

      <div className="mt-6" aria-live="polite" aria-busy={turn.state === 'working'}>
        {turn.state === 'working' && (
          <p className="mb-3 flex items-center gap-2 text-sm text-soft">
            <LoaderCircle size={16} className="animate-spin text-gold-ink" /> {turn.text ? 'Writing the answer' : turn.status}
          </p>
        )}
        {turn.state === 'working' && !turn.text && (
          <div className="space-y-3 pt-1" aria-hidden="true">
            {['w-full', 'w-11/12', 'w-2/3'].map((w) => <div key={w} className={`shimmer h-4 rounded-full ${w}`} />)}
          </div>
        )}
        {r && !r.answered ? (
          <div className="flex gap-3 rounded-xl bg-white p-5 shadow-panel ring-1 ring-line">
            <FileSearch size={20} className="mt-0.5 shrink-0 text-gold-ink" />
            <div><p className="font-semibold">Not in the document</p><p className="mt-1 text-soft">{turn.text}</p></div>
          </div>
        ) : (
          turn.text && <Answer text={turn.text} onCite={r && ((n) => { const c = r.citations.find((x) => x.marker === n); if (c) onOpen(c) })} />
        )}
        {turn.state === 'stopped' && <p className="mt-2 text-sm text-soft">Stopped. This answer is incomplete and its sources were not checked.</p>}
        {turn.state === 'error' && (
          <p role="alert" className="flex gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">
            <AlertTriangle size={18} className="mt-0.5 shrink-0" /> {turn.error}
          </p>
        )}
        {r && r.warnings.length > 0 && (
          <p className="mt-3 flex gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
            <AlertTriangle size={18} className="shrink-0" /> <span>Check this answer against its sources. {r.warnings.join(' ')}</span>
          </p>
        )}
        {r && r.citations.length > 0 && <SourceList citations={r.citations} activeId={activeId} onOpen={onOpen} />}

        {turn.state !== 'working' && (
          <div className="mt-3 flex flex-wrap items-center gap-1">
            {turn.text && (
              <button className={action} onClick={copy}>{copied ? <Check size={15} /> : <Copy size={15} />}{copied ? 'Copied' : 'Copy'}</button>
            )}
            <button className={action} onClick={onRetry} disabled={busy}><RotateCcw size={15} />Retry</button>
            {r && r.retrieved.length > 0 && (
              <details className="w-full text-sm text-soft sm:ml-auto sm:w-auto open:w-full">
                <summary className="cursor-pointer rounded-md px-2 py-1 hover:text-ink">
                  {r.retrieved.length} passages searched in {(r.latency_ms / 1000).toFixed(1)} s
                </summary>
                {r.search_query !== r.question && <p className="px-2 pt-2">Searched for: {r.search_query}</p>}
                <ul className="mt-2 space-y-1 px-2">
                  {r.retrieved.map((x) => (
                    <li key={x.chunk_id} className="flex justify-between gap-4">
                      <span>{x.heading}, p. {x.pdf_pages.join(', ')}</span>
                      <span className="shrink-0 tabular-nums">{x.score === null ? 'same section' : `relevance ${x.score.toFixed(1)}`}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}
      </div>
    </motion.article>
  )
}

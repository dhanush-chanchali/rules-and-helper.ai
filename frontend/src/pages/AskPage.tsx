import { AnimatePresence } from 'framer-motion'
import { useCallback, useEffect, useState } from 'react'
import { Composer } from '../components/Composer'
import { Conversation } from '../components/Conversation'
import { DocumentBar, DocumentNotes, DropArea } from '../components/Documents'
import { EvidencePanel } from '../components/EvidencePanel'
import { RulePreview } from '../components/RulePreview'
import type { useChat } from '../hooks/useChat'
import { api } from '../services/api'
import type { Library } from '../hooks/useLibrary'
import type { Citation, Health } from '../types/api'

const SUGGESTIONS = [
  'What is the minimum attendance requirement?',
  'How does the grading system work?',
  'What are the rules for branch change?',
  'What are the semester credit limits?',
  'What happens if I miss an examination?',
]

export function AskPage({ chat, health, library }: { chat: ReturnType<typeof useChat>; library: Library; health: Health | null }) {
  const { turns, busy, ask, stop } = chat
  const [source, setSource] = useState<Citation | null>(null)
  const [suggestions, setSuggestions] = useState(SUGGESTIONS)
  const close = useCallback(() => setSource(null), [])

  const current = library.current
  // For an uploaded document, suggest questions about its own sections.
  useEffect(() => {
    if (!current || current.official) { setSuggestions(SUGGESTIONS); return }
    let active = true
    api.sections(current.id).then((all) => {
      if (active) setSuggestions([...all].sort((a, b) => b.chunks - a.chunks).slice(0, 4).map((s) => `What are the rules on ${s.section.replace(/^[\d.]+\s+/, '')}?`))
    }, () => { if (active) setSuggestions([]) })
    return () => { active = false }
  }, [current])

  return (
    <DropArea library={library} text="Drop the PDF to answer from it">
      <div className="flex min-w-0 flex-1 flex-col">
        {health && !health.llm.ready && (
          <p role="alert" className="border-b border-amber-300 bg-amber-50 px-5 py-2.5 text-sm text-amber-900">{health.llm.problem}</p>
        )}
        {turns.length === 0 ? (
          <div className="stage flex min-h-0 flex-1">
            <div className="flex-1 overflow-y-auto">
              <div className="mx-auto flex min-h-full max-w-2xl flex-col justify-center px-5 py-10 sm:px-10 xl:pr-3">
                <h1 className="font-serif text-[2.6rem] leading-[1.02] tracking-tight text-white sm:text-6xl">Your University Rules. <span className="sm:block">Understood.</span></h1>
                <p className="mb-9 mt-5 max-w-lg text-lg leading-relaxed text-slate-300">
                  {current && !current.official ? 'Ask about the document you uploaded.' : 'Ask about the KLH Y25 B.Tech. AI & DS regulations.'} Answers come only from the document and show the page.
                </p>
                <Composer busy={busy} onAsk={ask} onStop={stop} onDark
                  toolbar={<DocumentBar library={library} label="Answer from" accept="application/pdf,.pdf" action="Upload new rules" />} />
                <DocumentNotes library={library} onDark />
                <ul className="mt-7 flex flex-wrap gap-2.5" aria-label="Suggested questions">
                  {suggestions.map((s) => (
                    <li key={s}>
                      <button onClick={() => ask(s)} className="rounded-full bg-white/8 px-4 py-2 text-left text-[15px] text-slate-200 ring-1 ring-white/15 transition-colors hover:bg-white hover:text-navy">{s}</button>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
            {current && <RulePreview key={current.id} document={current} />}
          </div>
        ) : (
          <Conversation chat={chat} document={current?.document} source={source} onSource={setSource} />
        )}
      </div>
      <AnimatePresence>{source && <EvidencePanel key="evidence" citation={source} onClose={close} />}</AnimatePresence>
    </DropArea>
  )
}

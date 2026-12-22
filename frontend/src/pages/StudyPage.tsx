import { AnimatePresence } from 'framer-motion'
import { ArrowRight, Check, Copy, LoaderCircle, RotateCcw, Square } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Answer } from '../components/Answer'
import { Composer } from '../components/Composer'
import { Conversation } from '../components/Conversation'
import { DocumentBar, DocumentNotes, DropArea, UploadBox } from '../components/Documents'
import { EvidencePanel } from '../components/EvidencePanel'
import type { useChat } from '../hooks/useChat'
import type { Library } from '../hooks/useLibrary'
import type { useSummary } from '../hooks/useSummary'
import type { Citation, Health, SummaryPart } from '../types/api'

interface Props {
  library: Library
  chat: ReturnType<typeof useChat>
  summary: ReturnType<typeof useSummary>
  health: Health | null
}

const pageRange = (pages: number[]) =>
  pages.length > 1 ? `Pages ${pages[0]} to ${pages[pages.length - 1]}` : `Page ${pages[0]}`
const ACCEPT = '.pdf,.docx,.doc'
const action = 'inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm text-soft hover:bg-white hover:text-ink'

export function StudyPage({ library, chat, summary, health }: Props) {
  const [tab, setTab] = useState<'summary' | 'questions'>('summary')
  const [source, setSource] = useState<Citation | null>(null)
  const [copied, setCopied] = useState(false)
  const close = useCallback(() => setSource(null), [])
  const document = library.current

  const ask = (question: string) => { setTab('questions'); setSource(null); chat.ask(question) }
  const openPages = (part: SummaryPart, index: number) => document && setSource({
    marker: 0, chunk_id: `part-${index}`, document: document.document, document_id: document.id, section: part.title, subsection: '',
    pdf_pages: part.pages, printed_pages: [], content_type: 'paragraph', excerpt: '', segments: [],
  })
  const copy = async () => {
    const text = [summary.overview, ...summary.parts.map((p) => `**${p.title}** (${pageRange(p.pages)})\n${p.text}`)].join('\n\n')
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const tabButton = (id: typeof tab, label: string) => (
    <button role="tab" aria-selected={tab === id} onClick={() => { setTab(id); setSource(null) }}
      className={`-mb-px border-b-2 px-1 py-2.5 text-sm font-medium ${tab === id ? 'border-gold text-ink' : 'border-transparent text-soft hover:text-ink'}`}>
      {label}
    </button>
  )

  return (
    <DropArea library={library} text="Drop the file to study it">
      <div className="flex min-w-0 flex-1 flex-col">
        {health && !health.llm.ready && (
          <p role="alert" className="border-b border-amber-300 bg-amber-50 px-5 py-2.5 text-sm text-amber-900">{health.llm.problem}</p>
        )}
        {document ? (
          <div className="border-b border-line bg-white">
            <div className="mx-auto max-w-4xl px-5 pt-6 sm:px-10">
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
                <h1 className="font-serif text-3xl tracking-tight text-navy">Academic help</h1>
                <div className="w-full min-w-0 sm:w-auto sm:min-w-80"><DocumentBar library={library} label="Study document" accept={ACCEPT} action="Upload" /></div>
              </div>
              <DocumentNotes library={library} />
              <div role="tablist" className="mt-3 flex gap-7">{tabButton('summary', 'Summary')}{tabButton('questions', 'Ask questions')}</div>
            </div>
          </div>
        ) : (
          <div className="stage flex-1 overflow-y-auto">
            <div className="mx-auto flex min-h-full max-w-4xl flex-col justify-center px-5 py-10 sm:px-10">
              <h1 className="font-serif text-[2.6rem] leading-[1.02] tracking-tight text-white sm:text-6xl">Academic help</h1>
              <p className="mb-9 mt-5 max-w-xl text-lg leading-relaxed text-slate-300">Turn notes, a chapter or a paper into a detailed summary with practice questions, then ask anything about it.</p>
              <UploadBox library={library} accept={ACCEPT} title="Choose a PDF or Word file" hint="or drop it anywhere on this page" />
              <DocumentNotes library={library} onDark />
            </div>
          </div>
        )}

        {document && tab === 'summary' && (
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-4xl px-5 py-6 sm:px-10">
              <div className="mb-4 flex flex-wrap items-center gap-2" aria-live="polite">
                {summary.state === 'working' && (
                  <>
                    <p className="flex items-center gap-2 text-sm text-soft"><LoaderCircle size={16} className="animate-spin text-gold-ink" />{summary.progress}</p>
                    <button className={action} onClick={summary.stop}><Square size={13} fill="currentColor" />Stop</button>
                  </>
                )}
                {summary.state === 'stopped' && <p className="text-sm text-soft">Stopped. This summary is incomplete.</p>}
                {summary.state === 'error' && <p role="alert" className="text-sm text-red-700">{summary.error}</p>}
                {summary.state === 'done' && <button className={action} onClick={copy}>{copied ? <Check size={15} /> : <Copy size={15} />}{copied ? 'Copied' : 'Copy summary'}</button>}
                {['done', 'stopped', 'error'].includes(summary.state) && <button className={action} onClick={summary.create}><RotateCcw size={15} />Write again</button>}
              </div>
              {summary.overview && <div className="rounded-2xl bg-white p-6 shadow-panel ring-1 ring-line sm:p-8"><Answer text={summary.overview.split('**Practice questions**')[0]} /></div>}
              {summary.questions.length > 0 && (
                <section className="mt-6 stage rounded-3xl p-6 sm:p-8">
                  <h2 className="font-serif text-2xl">Practice questions</h2>
                  <p className="mt-1 text-slate-300">Try each one yourself, then click it to see the answer.</p>
                  <ul className="mt-3 divide-y divide-white/10">
                    {summary.questions.map((q) => (
                      <li key={q}>
                        <button onClick={() => ask(q)} disabled={chat.busy} className="group flex w-full items-center justify-between gap-3 py-3 text-left hover:text-gold disabled:opacity-50">
                          {q}<ArrowRight size={16} className="shrink-0 text-mist transition-transform group-hover:translate-x-1 group-hover:text-gold" />
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
              {summary.parts.length > 0 && <h2 className="mt-10 font-serif text-3xl tracking-tight text-navy">Detailed summary</h2>}
              {summary.parts.map((p, i) => (
                <section key={i} className="mt-5 border-t border-line pt-4">
                  <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
                    <h3 className="font-semibold">{p.title}</h3>
                    <button onClick={() => openPages(p, i)} className="text-sm text-gold-ink underline underline-offset-2 hover:text-ink">{pageRange(p.pages)}</button>
                  </div>
                  <Answer text={p.text} />
                </section>
              ))}
              {summary.state === 'done' && <p className="mt-8 text-sm text-soft">Written by AI from this document only. Check important points on the pages linked above.</p>}
            </div>
          </div>
        )}

        {document && tab === 'questions' && (chat.turns.length > 0
          ? <Conversation chat={chat} document={document.document} source={source} onSource={setSource} />
          : (
            <div className="mx-auto w-full max-w-4xl px-5 py-10 sm:px-10">
              <p className="mb-4 text-lg text-soft">Ask anything about this document. Answers show the page they came from.</p>
              <Composer busy={chat.busy} onAsk={ask} onStop={chat.stop} />
            </div>
          ))}
      </div>
      <AnimatePresence>{source && <EvidencePanel key="evidence" citation={source} onClose={close} />}</AnimatePresence>
    </DropArea>
  )
}

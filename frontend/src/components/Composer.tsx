import { ArrowUp, Mic, Square } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useVoice } from '../hooks/useVoice'

interface Props { busy: boolean; onAsk: (q: string) => void; onStop: () => void; toolbar?: ReactNode; onDark?: boolean }

export function Composer({ busy, onAsk, onStop, toolbar, onDark }: Props) {
  const [value, setValue] = useState('')
  const input = useRef<HTMLTextAreaElement>(null)

  useEffect(() => { if (!busy) input.current?.focus() }, [busy])
  useEffect(() => {
    const el = input.current
    if (el) { el.style.height = 'auto'; el.style.height = `${Math.min(el.scrollHeight, 160)}px` }
  }, [value])

  const submit = (text = value) => {
    const question = text.trim().slice(0, 1000)
    if (question.length < 2 || busy) return
    onAsk(question)
    setValue('')
  }

  const voice = useVoice(setValue, submit)

  const round = 'relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors'

  return (
    <div>
      <form onSubmit={(e) => { e.preventDefault(); voice.cancel(); submit() }}
        className="rounded-2xl bg-white text-ink shadow-panel ring-1 ring-line transition-shadow focus-within:ring-2 focus-within:ring-gold">
        <div className="flex items-end gap-2 p-2.5">
          <textarea ref={input} rows={1} value={value} maxLength={1000} aria-label="Your question"
            placeholder={voice.listening ? 'Listening, ask your question' : 'Ask a question'}
            onChange={(e) => { voice.cancel(); setValue(e.target.value) }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); voice.cancel(); submit() } }}
            className="min-w-0 flex-1 resize-none bg-transparent px-2.5 py-2 text-[17px] leading-6 outline-none placeholder:text-soft" />
          {busy ? (
            <button type="button" onClick={onStop} title="Stop" aria-label="Stop generating" className={`${round} bg-navy text-white hover:bg-slate-deep`}><Square size={16} fill="currentColor" /></button>
          ) : (
            <>
              <button type="button" onClick={voice.listening ? voice.finish : voice.start} aria-pressed={voice.listening}
                title={voice.listening ? 'Send now' : 'Ask by voice'} aria-label={voice.listening ? 'Stop listening and send' : 'Ask by voice'}
                className={`${round} ${voice.listening ? 'bg-red-600 text-white' : 'text-soft hover:bg-paper hover:text-ink'}`}>
                {voice.listening && <span className="absolute inset-0 rounded-xl bg-red-600/40 motion-safe:animate-ping" aria-hidden="true" />}
                <Mic size={20} className="relative" />
              </button>
              <button type="submit" disabled={value.trim().length < 2} title="Ask" aria-label="Ask"
                className={`${round} bg-gold text-navy hover:brightness-95 disabled:bg-paper disabled:text-mist`}><ArrowUp size={20} strokeWidth={2.5} /></button>
            </>
          )}
        </div>
        {toolbar && <div className="border-t border-line px-2 py-1.5">{toolbar}</div>}
      </form>
      <p role="status" className={`px-1 text-sm ${voice.error ? `pt-2 ${onDark ? 'text-red-300' : 'text-red-700'}` : voice.listening ? `pt-2 ${onDark ? 'text-slate-300' : 'text-soft'}` : ''}`}>
        {voice.error || (voice.listening && 'Listening. Your question is sent when you stop talking. Press Esc to cancel.')}
      </p>
    </div>
  )
}

import { useCallback, useEffect, useRef, useState } from 'react'

// The browser's speech API is not in TypeScript's standard types.
interface Recognition {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  stop: () => void
  abort: () => void
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
}
type RecognitionClass = new () => Recognition
const browser = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass }
const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition

const PAUSE_MS = 2000 // silence after speech that ends the question
const NO_SPEECH_MS = 10000
const UNAVAILABLE = 'Voice is not available in this browser. Open the portal in Chrome or Safari.'
const ERRORS: Record<string, string> = {
  'not-allowed': 'Microphone access is blocked. Allow it in the browser settings for this page, then try again.',
  'audio-capture': 'No microphone was found.',
  network: 'Voice could not reach the speech service. Check your internet, or open the portal in Chrome or Safari.',
  'service-not-allowed': UNAVAILABLE,
}

/** Written the way the regulations write it: "78%", "B+". */
const tidy = (text: string) => text.replace(/\s+/g, ' ').trim()
  .replace(/(\d)\s*per\s?cent\b/gi, '$1%').replace(/\b([ab]) plus\b/gi, (_, g: string) => `${g.toUpperCase()}+`)

/** Listens for one question. Calls onText while the user speaks, and onDone after they pause. */
export function useVoice(onText: (text: string) => void, onDone: (text: string) => void) {
  const [listening, setListening] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<Recognition | null>(null)
  const timer = useRef<number>(undefined)
  const handlers = useRef({ onText, onDone })
  useEffect(() => { handlers.current = { onText, onDone } })

  /** Stop without sending. */
  const cancel = useCallback(() => {
    window.clearTimeout(timer.current)
    const recognition = active.current
    active.current = null
    recognition?.abort()
    setListening(false)
  }, [])

  /** Stop and send what was heard. */
  const finish = useCallback(() => active.current?.stop(), [])

  const start = useCallback(() => {
    if (active.current) return
    if (!Speech) { setError(UNAVAILABLE); return }
    const recognition = new Speech()
    let heard = ''
    let failed = ''
    const endAfter = (ms: number) => {
      window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => recognition.stop(), ms)
    }
    recognition.lang = 'en-IN'
    recognition.continuous = true
    recognition.interimResults = true
    recognition.onresult = (e) => {
      if (active.current !== recognition) return
      heard = tidy(Array.from(e.results, (r) => r[0].transcript).join(' '))
      handlers.current.onText(heard)
      endAfter(PAUSE_MS)
    }
    recognition.onerror = (e) => { failed = e.error }
    recognition.onend = () => {
      if (active.current !== recognition) return // cancelled
      window.clearTimeout(timer.current)
      active.current = null
      setListening(false)
      if (failed && failed !== 'no-speech') setError(ERRORS[failed] ?? 'Voice stopped unexpectedly. Please try again.')
      else if (heard.length < 2) setError('I did not hear anything. Click the microphone and try again.')
      else handlers.current.onDone(heard)
    }
    setError('')
    active.current = recognition
    try {
      recognition.start()
      setListening(true)
      endAfter(NO_SPEECH_MS)
    } catch {
      active.current = null
      setError('Voice could not start. Please try again.')
    }
  }, [])

  useEffect(() => cancel, [cancel])
  // On the window, because focus may be on the button or, in Safari, nowhere.
  useEffect(() => {
    if (!listening) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') cancel() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [listening, cancel])
  return { listening, error, start, finish, cancel }
}

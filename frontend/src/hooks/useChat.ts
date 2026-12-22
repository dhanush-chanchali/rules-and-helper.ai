import { useCallback, useRef, useState } from 'react'
import { streamChat } from '../services/api'
import type { ChatResponse } from '../types/api'

export interface Turn {
  id: string
  question: string
  text: string
  status: string
  state: 'working' | 'done' | 'stopped' | 'error'
  response?: ChatResponse
  error?: string
}

export function useChat(documentId: string) {
  const [turns, setTurns] = useState<Turn[]>([])
  const conversation = useRef<string>(crypto.randomUUID())
  const controller = useRef<AbortController | null>(null)
  const busy = turns.some((t) => t.state === 'working')

  const ask = useCallback(async (question: string, replaceId?: string) => {
    if (controller.current) return
    const id = crypto.randomUUID()
    const abort = new AbortController()
    controller.current = abort
    const patch = (change: Partial<Turn> | ((t: Turn) => Partial<Turn>)) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...(typeof change === 'function' ? change(t) : change) } : t)))

    setTurns((all) => [
      ...all.filter((t) => t.id !== replaceId),
      { id, question, text: '', status: 'Searching the document', state: 'working' },
    ])
    try {
      await streamChat(question, conversation.current, documentId, abort.signal, {
        onStatus: (status) => patch({ status }),
        onToken: (token) => patch((t) => ({ text: t.text + token })),
        onFinal: (response) => patch({ response, text: response.answer, state: 'done' }),
      })
    } catch (e) {
      if (abort.signal.aborted) patch({ state: 'stopped' })
      else patch({ state: 'error', error: e instanceof TypeError ? 'Cannot reach the server. Check that the backend is running.' : (e as Error).message })
    } finally {
      if (controller.current === abort) controller.current = null
    }
  }, [documentId])

  const stop = useCallback(() => controller.current?.abort(), [])
  const clear = useCallback(() => {
    controller.current?.abort()
    controller.current = null
    conversation.current = crypto.randomUUID()
    setTurns([])
  }, [])

  return { turns, busy, ask, stop, clear }
}

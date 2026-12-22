import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { Health } from '../types/api'

/** Polls backend health. */
export function useSystem() {
  const [health, setHealth] = useState<Health | null>(null)
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    let active = true
    const check = async () => {
      try {
        const h = await api.health()
        if (active) { setHealth(h); setOffline(false) }
      } catch {
        if (active) setOffline(true)
      }
    }
    check()
    const timer = setInterval(check, 15000)
    return () => { active = false; clearInterval(timer) }
  }, [])

  return { health, offline }
}

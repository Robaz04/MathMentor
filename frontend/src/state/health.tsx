/*
 * Status server dari GET /health (PRD 9.1).
 * Dicek saat aplikasi dibuka, lalu setiap 60 detik selama tab terlihat.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import type { Health } from '../api/types'
import { HEALTH_POLL_MS } from '../lib/config'

export type HealthStatus = 'checking' | 'online' | 'not-loaded' | 'offline'

interface HealthApi {
  status: HealthStatus
  health: Health | null
  refresh(): Promise<void>
}

const Ctx = createContext<HealthApi | null>(null)

export function HealthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<HealthStatus>('checking')
  const [health, setHealth] = useState<Health | null>(null)
  const inFlight = useRef(false)

  const refresh = useCallback(async () => {
    if (inFlight.current) return
    inFlight.current = true
    setStatus((s) => (s === 'offline' || s === 'checking' ? 'checking' : s))
    try {
      const h = await api.health()
      setHealth(h)
      setStatus(h.loaded ? 'online' : 'not-loaded')
    } catch {
      setHealth(null)
      setStatus('offline')
    } finally {
      inFlight.current = false
    }
  }, [])

  useEffect(() => {
    void refresh()
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') void refresh()
    }, HEALTH_POLL_MS)
    const onVisible = () => {
      if (document.visibilityState === 'visible') void refresh()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearInterval(id)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [refresh])

  return <Ctx.Provider value={{ status, health, refresh }}>{children}</Ctx.Provider>
}

export function useHealth(): HealthApi {
  const v = useContext(Ctx)
  if (!v) throw new Error('useHealth must be used inside <HealthProvider>')
  return v
}

import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api/client'
import type { Health } from '../api/types'
import { isSession, isUser } from './session'
import type { Session, User } from './session'

function read<T>(key: string, valid: (value: unknown) => value is T) {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(key) ?? 'null')
    return valid(data) ? data : null
  } catch { return null }
}

function AppState() {
  const [user, setUser] = useState(() => read('mm_user', isUser))
  const [session, setSession] = useState(() => read('mm_session', isSession))
  const current = useRef(session)
  const [health, setHealth] = useState<Health | null | undefined>(undefined)
  const [checking, setChecking] = useState(false)
  const checkInFlight = useRef(false)
  const [notice, setNotice] = useState('')
  const toastTimer = useRef(0)
  const [storageIssue, setStorageIssue] = useState(false)

  function persist(key: string, value: User | Session | null) {
    try {
      if (value) localStorage.setItem(key, JSON.stringify(value))
      else localStorage.removeItem(key)
    } catch { setStorageIssue(true) }
  }
  function saveUser(value: User) { setUser(value); persist('mm_user', value) }
  function saveSession(next: Session | null | ((previous: Session | null) => Session | null)) {
    const value = typeof next === 'function' ? next(current.current) : next
    if (value === current.current) return
    current.current = value
    setSession(value)
    persist('mm_session', value)
  }
  function reset() {
    try {
      for (const key of Object.keys(localStorage)) if (key.startsWith('mm_')) localStorage.removeItem(key)
    } catch { setStorageIssue(true); return false }
    setUser(null)
    current.current = null
    setSession(null)
    setStorageIssue(false)
    return true
  }
  function toast(text: string) {
    window.clearTimeout(toastTimer.current)
    setNotice(text)
    toastTimer.current = window.setTimeout(() => setNotice(''), 3000)
  }
  const checkHealth = useCallback(async () => {
    if (checkInFlight.current) return
    checkInFlight.current = true
    setChecking(true)
    try { setHealth(await api.health()) } catch { setHealth(null) }
    finally { checkInFlight.current = false; setChecking(false) }
  }, [])
  useEffect(() => {
    let interval = 0
    function sync() {
      window.clearInterval(interval)
      if (document.visibilityState !== 'visible') return
      void checkHealth()
      interval = window.setInterval(checkHealth, 60_000)
    }
    sync()
    document.addEventListener('visibilitychange', sync)
    return () => { window.clearInterval(interval); window.clearTimeout(toastTimer.current); document.removeEventListener('visibilitychange', sync) }
  }, [checkHealth])

  return { user, saveUser, session, saveSession, reset, toast, notice, health, checking, checkHealth, storageIssue }
}

const Context = createContext<ReturnType<typeof AppState> | null>(null)
export function AppProvider({ children }: { children: ReactNode }) {
  return <Context.Provider value={AppState()}>{children}</Context.Provider>
}
export function useApp() {
  const context = useContext(Context)
  if (!context) throw new Error('AppProvider required')
  return context
}
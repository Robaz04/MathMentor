// Toast singkat yang hilang otomatis setelah 3 detik (PRD 9.7).
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react'
import { TOAST_MS } from '../lib/config'

interface ToastItem {
  id: number
  message: string
}

const Ctx = createContext<(message: string) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const nextId = useRef(1)

  const show = useCallback((message: string) => {
    const id = nextId.current++
    setItems((list) => [...list.slice(-2), { id, message }])
    window.setTimeout(() => setItems((list) => list.filter((t) => t.id !== id)), TOAST_MS)
  }, [])

  return (
    <Ctx.Provider value={show}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 top-16 z-[60] flex flex-col items-center gap-2 px-4"
      >
        {items.map((t) => (
          <div key={t.id} role="status" className="mm-in rounded-xl border border-line bg-elevated px-4 py-2.5 text-small shadow-lg shadow-black/40">
            {t.message}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  )
}

export const useToast = () => useContext(Ctx)

/*
 * Daftar pesan: role="log" + aria-live, auto-scroll ke pesan terbaru,
 * KECUALI pengguna sedang menggulir ke atas → tampilkan chip "Jump to latest".
 */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { prefersReducedMotion } from '../../lib/format'

interface Props {
  /** Ubah nilai ini setiap ada konten baru (mis. jumlah pesan + status loading) */
  changeKey: string
  /** Ubah nilai ini saat pindah soal, supaya langsung lompat ke bawah */
  resetKey: string
  children: ReactNode
}

export function ChatList({ changeKey, resetKey, children }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const nearBottom = useRef(true)
  const [showJump, setShowJump] = useState(false)

  const scrollToBottom = (smooth: boolean) => {
    const el = ref.current
    if (!el) return
    el.scrollTo({ top: el.scrollHeight, behavior: smooth && !prefersReducedMotion() ? 'smooth' : 'auto' })
    nearBottom.current = true
    setShowJump(false)
  }

  useLayoutEffect(() => {
    scrollToBottom(false)
  }, [resetKey])

  useEffect(() => {
    if (nearBottom.current) scrollToBottom(true)
    else setShowJump(true)
  }, [changeKey])

  function onScroll() {
    const el = ref.current
    if (!el) return
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    nearBottom.current = atBottom
    if (atBottom) setShowJump(false)
  }

  return (
    <div className="relative min-h-0 flex-1">
      <div
        ref={ref}
        onScroll={onScroll}
        role="log"
        aria-live="polite"
        aria-label="Conversation with your tutor"
        className="h-full overflow-y-auto px-3 py-4 sm:px-5"
      >
        <div className="mx-auto flex max-w-3xl flex-col gap-3">{children}</div>
      </div>
      {showJump && (
        <button
          type="button"
          onClick={() => scrollToBottom(true)}
          className="mm-in absolute bottom-3 left-1/2 min-h-11 -translate-x-1/2 rounded-full border border-line bg-elevated px-4 text-small shadow-lg shadow-black/40 hover:border-primary"
        >
          ↓ Jump to latest
        </button>
      )}
    </div>
  )
}

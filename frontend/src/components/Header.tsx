// Header di semua halaman (PRD 9.1): logo, link How it works, status server, chip nama.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { avatarEmoji } from '../lib/avatars'
import { useHealth, type HealthStatus } from '../state/health'
import { useSession } from '../state/session'
import { Modal } from './Modal'
import { NicknameForm } from './NicknameForm'
import { useToast } from './Toast'

const STATUS_TEXT: Record<HealthStatus, string> = {
  checking: 'Checking server…',
  online: 'Tutor connected',
  'not-loaded': 'Server is up, model not loaded',
  offline: 'Tutor offline',
}

export function StatusDot() {
  const { status } = useHealth()
  const color =
    status === 'online' ? 'bg-success' : status === 'not-loaded' ? 'bg-warning' : status === 'offline' ? 'bg-danger' : 'bg-muted'
  return (
    <span className="flex items-center gap-2 text-small text-ink-2" title={STATUS_TEXT[status]}>
      <span className={`h-2.5 w-2.5 rounded-full ${color}`} aria-hidden="true" />
      {/* Teks selalu ada untuk pembaca layar; tampil di layar lebar supaya tidak hanya warna */}
      <span className="sr-only md:not-sr-only">{STATUS_TEXT[status]}</span>
    </span>
  )
}

export function Header() {
  const { user, saveUser } = useSession()
  const toast = useToast()
  const [menuOpen, setMenuOpen] = useState(false)
  const [editing, setEditing] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!menuOpen) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !menuRef.current?.contains(e.target as Node)) setMenuOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [menuOpen])

  return (
    <header className="sticky top-0 z-40 mm-header-h border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto flex h-full max-w-6xl items-center gap-3 px-4">
        <Link to="/" className="flex items-center gap-2 rounded-lg font-semibold whitespace-nowrap">
          <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-on-primary">
            ∑
          </span>
          MathMentor
        </Link>

        <div className="ml-auto flex min-w-0 items-center gap-1 sm:gap-3">
          <StatusDot />
          <Link to="/about" aria-label="How it works" className="flex min-h-11 items-center rounded-lg px-2 text-small whitespace-nowrap text-ink-2 hover:text-ink">
            <span className="sm:hidden">Help</span>
            <span className="hidden sm:inline">How it works</span>
          </Link>

          {user && (
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((o) => !o)}
                className="flex min-h-11 items-center gap-2 rounded-full border border-line bg-elevated px-3 text-small hover:border-primary"
              >
                <span aria-hidden="true">{avatarEmoji(user.avatar)}</span>
                <span className="max-w-16 truncate sm:max-w-28">{user.name}</span>
              </button>
              {menuOpen && (
                <div role="menu" className="mm-in absolute right-0 mt-2 w-44 rounded-xl border border-line bg-elevated p-1 shadow-lg shadow-black/40">
                  <button
                    type="button"
                    role="menuitem"
                    autoFocus
                    onClick={() => {
                      setMenuOpen(false)
                      setEditing(true)
                    }}
                    className="flex min-h-11 w-full items-center rounded-lg px-3 text-left text-small hover:bg-surface"
                  >
                    Change name
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <Modal open={editing} title="Change your name" onClose={() => setEditing(false)}>
        <NicknameForm
          initial={user}
          submitLabel="Save"
          onCancel={() => setEditing(false)}
          onSubmit={(u) => {
            saveUser(u)
            setEditing(false)
            toast('Name saved')
          }}
        />
      </Modal>
    </header>
  )
}

import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../state/app'
import { avatars } from '../state/session'
import type { Avatar, ChatMessage, User } from '../state/session'

const paths = {
  logo: 'M3 5.5h4.5l3 3 3-3H21v13h-7.5l-3 2-3-2H3z M10.5 8.5v12 M15 10h3 M16.5 8.5v3',
  arrow: 'M4 12h15m-6-6 6 6-6 6', back: 'M20 12H5m6-6-6 6 6 6',
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  chat: 'M21 11.5a8.5 8.5 0 0 1-8.5 8.5H4l1.7-4.2A8.5 8.5 0 1 1 21 11.5z M9 11.5h6',
  chart: 'M4 4v16h16 M9 15v-3 M14 15V9 M19 15V5',
  spark: 'M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z',
  light: 'M9 18v-2.7a6 6 0 1 1 6 0V18 M9 18h6 M10 22h4',
  chevron: 'm6 9 6 6 6-6', check: 'm5 12 4 4L19 6', shield: 'M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M9 12l2 2 4-4',
  book: 'M4 5h5a3 3 0 0 1 3 3 3 3 0 0 1 3-3h5v14h-5a3 3 0 0 0-3 2 3 3 0 0 0-3-2H4z M12 8v13',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M12 6v6l4 2',
  coin: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M15 8h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9 M12 6v12',
  fraction: 'M5 19 19 5 M5 6a2 2 0 1 0 4 0 2 2 0 0 0-4 0z M15 18a2 2 0 1 0 4 0 2 2 0 0 0-4 0z',
  send: 'm3 11 18-8-5 18-4-8-9-2z M12 13l9-10',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M12 11v6 M12 7h.01',
  close: 'm6 6 12 12 M18 6 6 18',
}
export function Icon({ name, size = 20 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}

export function Modal({ title, children, close }: { title: string; children: ReactNode; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const label = useId()
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    const trigger = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus()
    }
  }, [])
  return <dialog ref={ref} className="modal" aria-labelledby={label} onCancel={event => { event.preventDefault(); close() }}>
    <div className="flex items-center justify-between gap-3"><h2 id={label}>{title}</h2><button type="button" autoFocus className="button ghost icon-button" aria-label="Close dialog" onClick={close}><Icon name="close" /></button></div>
    {children}
  </dialog>
}
export function Confirm({ title, text, action, close, confirm }: { title: string; text: string; action: string; close: () => void; confirm: () => void }) {
  return <Modal title={title} close={close}>
    <p className="muted mt-2">{text}</p>
    <div className="flex flex-wrap justify-end gap-2 mt-6"><button className="button secondary" onClick={close}>Cancel</button><button className="button danger" onClick={confirm}>{action}</button></div>
  </Modal>
}

export function NameForm({ initial, action, onSave }: { initial?: User | null; action: string; onSave: (user: User) => void }) {
  const id = useId()
  const [name, setName] = useState(initial?.name ?? '')
  const [avatar, setAvatar] = useState<Avatar>(initial?.avatar ?? 'fox')
  const [error, setError] = useState('')
  function submit(event: FormEvent) {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) { setError('Enter a name to continue.'); document.getElementById(id)?.focus(); return }
    if (trimmed.length > 20) { setError('Use 20 characters or fewer.'); document.getElementById(id)?.focus(); return }
    onSave({ name: trimmed, avatar })
  }
  return <form onSubmit={submit} noValidate className="grid gap-4">
    <div><label className="field-label" htmlFor={id}>What should we call you?</label>
      <input className="field w-full" id={id} autoComplete="off" placeholder="Enter your first name or nickname" value={name} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined} onChange={event => { setName(event.target.value); setError('') }} />
      {error && <p id={`${id}-error`} className="error-text small mt-1" role="alert">{error}</p>}</div>
    <fieldset><legend className="field-label">Pick an avatar</legend><div className="flex flex-wrap gap-2">
      {(Object.keys(avatars) as Avatar[]).map(option => <label className="avatar-choice" key={option}>
        <input type="radio" name={`${id}-avatar`} checked={avatar === option} onChange={() => setAvatar(option)} />
        <span aria-hidden="true">{avatars[option]}</span><span className="sr-only">{option}</span>
      </label>)}
    </div></fieldset>
    <button className="button primary w-full mt-1" type="submit">{action}<Icon name="arrow" /></button>
    <p className="small muted flex items-center justify-center gap-2"><Icon name="shield" size={16} /> Your name stays on this device.</p>
  </form>
}

export function EditName({ close }: { close: () => void }) {
  const { user, saveUser, toast } = useApp()
  return <Modal title="Change name" close={close}>
    <div className="mt-3"><NameForm initial={user} action="Save name" onSave={value => { saveUser(value); close(); toast('Name saved') }} /></div>
  </Modal>
}

export function Header() {
  const { user, health } = useApp()
  const [editing, setEditing] = useState(false)
  const menu = useRef<HTMLDetailsElement>(null)
  const status = health === undefined ? 'Checking' : health === null ? 'Offline' : 'Connected'
  return <header className="site-header">
    <div className="shell flex min-h-[68px] flex-wrap items-center justify-between gap-x-4 gap-y-0">
      <Link className="brand" to="/"><span className="brand-mark"><img src="/mathmentor.png" alt="" width={28} height={28} /></span>MathMentor</Link>
      <nav aria-label="Main navigation" className="header-nav flex items-center gap-3 sm:gap-5">
        <Link className="nav-link" to="/about">How it works?</Link>
        <span className={`server-chip ${status.toLowerCase()}`} role="status" aria-label={`Server: ${status}`}>{status}</span>
        {user && <details ref={menu} className="profile" onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false }} onKeyDown={event => {
          if (event.key === 'Escape' && menu.current?.open) { menu.current.open = false; menu.current.querySelector('summary')?.focus() }
        }}>
          <summary className="button secondary profile-toggle"><span aria-hidden="true">{avatars[user.avatar]}</span><span className="profile-name">{user.name}</span><Icon name="chevron" size={15} /><span className="sr-only">Profile options</span></summary>
          <button className="button secondary profile-menu" onClick={() => { menu.current?.querySelector('summary')?.focus(); if (menu.current) menu.current.open = false; setEditing(true) }}>Change name</button>
        </details>}
      </nav>
    </div>
    {editing && <EditName close={() => setEditing(false)} />}
  </header>
}

export function ErrorBanner({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return <div className="notice error-banner"><p role="alert">{children}</p>{retry && <button className="button secondary" onClick={retry}>Retry</button>}</div>
}

export function ChatBubble({ message, name = 'You', avatar, debug = false }: { message: ChatMessage; name?: string; avatar?: Avatar; debug?: boolean }) {
  const student = message.role === 'student'
  return <div className={`chat-row ${student ? 'student' : ''}`}>
    <span className="chat-avatar" aria-hidden="true">{student && avatar ? avatars[avatar] : student ? <Icon name="chat" size={18} /> : <img src="/mathmentor.png" alt="" width={20} height={20} />}</span>
    <div className="chat-cell"><div className="chat-caption"><span>{student ? name : 'Tutor'}</span>{message.hint && <span className="hint-tag"><Icon name="light" size={15} /> Hint {message.hint}/3</span>}</div>
      <div className="chat-bubble">{message.content}</div>
      {debug && message.source && <p className="small muted mt-1">Source: {message.source} · Flags: {message.flags?.join(', ') || 'none'}</p>}</div>
  </div>
}
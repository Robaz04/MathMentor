// Komponen kecil yang dipakai di banyak halaman: Card, Chip, ProgressBar,
// ErrorBanner, Skeleton, StatCard, ScoreRing, Accordion.
import { useId, useState, type ReactNode } from 'react'
import { Button } from './Button'

export function Card({ className = '', children }: { className?: string; children: ReactNode }) {
  return <div className={`rounded-xl border border-line bg-surface ${className}`}>{children}</div>
}

type Tone = 'neutral' | 'primary' | 'success' | 'warning' | 'danger' | 'accent'
const TONES: Record<Tone, string> = {
  neutral: 'border-line text-ink-2',
  primary: 'border-primary/50 text-primary-hover bg-primary/10',
  success: 'border-success/50 text-success bg-success/10',
  warning: 'border-warning/50 text-warning bg-warning/10',
  danger: 'border-danger/50 text-danger bg-danger/10',
  accent: 'border-accent/50 text-accent bg-accent/10',
}

export function Chip({ tone = 'neutral', children, className = '' }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-small ${TONES[tone]} ${className}`}>
      {children}
    </span>
  )
}

/** Bar progress tanpa angka persen (PRD 5.6). */
export function ProgressBar({ value, label = 'Progress' }: { value: number; label?: string }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100)
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      className="h-2.5 w-full overflow-hidden rounded-full bg-elevated"
    >
      <div className="h-full rounded-full bg-accent transition-[width] duration-200" style={{ width: `${pct}%` }} />
    </div>
  )
}

export function ErrorBanner({
  title,
  children,
  onRetry,
  retryLabel = 'Retry',
  tone = 'danger',
}: {
  title: string
  children?: ReactNode
  onRetry?: () => void
  retryLabel?: string
  tone?: 'danger' | 'warning'
}) {
  const border = tone === 'danger' ? 'border-danger/60' : 'border-warning/60'
  const icon = tone === 'danger' ? '⚠️' : '⏳'
  return (
    <div role="alert" className={`flex flex-col gap-3 rounded-xl border ${border} bg-elevated p-4 sm:flex-row sm:items-center`}>
      <div className="flex flex-1 gap-3">
        <span aria-hidden="true">{icon}</span>
        <div>
          <p className="font-semibold">{title}</p>
          {children && <div className="text-small text-ink-2">{children}</div>}
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div aria-hidden="true" className={`mm-skeleton rounded-xl bg-elevated ${className}`} />
}

export function StatCard({ label, value }: { label: string; value: ReactNode }) {
  return (
    <Card className="p-4">
      <p className="text-small text-ink-2">{label}</p>
      <p className="mt-1 text-h2 font-semibold">{value}</p>
    </Card>
  )
}

export function ScoreRing({ score, size = 160 }: { score: number; size?: number }) {
  const r = 52
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, score)) / 100
  return (
    <div className="relative" style={{ width: size, height: size }} role="img" aria-label={`Session score ${score} out of 100`}>
      <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx="60" cy="60" r={r} fill="none" stroke="var(--bg-elevated)" strokeWidth="10" />
        <circle
          cx="60" cy="60" r={r} fill="none" stroke="var(--accent)" strokeWidth="10" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)}
          className="transition-[stroke-dashoffset] duration-200"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center" aria-hidden="true">
        <span className="text-[40px] leading-none font-semibold">{score}</span>
        <span className="mt-1 text-small text-ink-2">/ 100</span>
      </div>
    </div>
  )
}

export function Accordion({ header, children }: { header: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <div className="rounded-xl border border-line bg-surface">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-11 w-full items-center gap-3 rounded-xl p-4 text-left"
      >
        <div className="flex-1">{header}</div>
        <span aria-hidden="true" className={`text-ink-2 transition-transform duration-150 ${open ? 'rotate-180' : ''}`}>
          ▾
        </span>
      </button>
      {open && (
        <div id={id} className="border-t border-line p-4">
          {children}
        </div>
      )}
    </div>
  )
}

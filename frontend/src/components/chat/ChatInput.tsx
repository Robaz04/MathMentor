/*
 * Bar input chat (PRD 9.4):
 * - textarea tumbuh sampai 4 baris
 * - Enter = kirim, Shift+Enter = baris baru
 * - penghitung karakter muncul mulai 400 dari 500
 * - chip pengisi cepat (hanya mengisi teks, tidak langsung mengirim)
 */
import { useEffect, useId, useRef, type KeyboardEvent } from 'react'
import { MAX_MESSAGE_LENGTH, SHOW_COUNTER_FROM } from '../../lib/config'

const QUICK_CHIPS = ['I think the answer is ', 'Can you explain that?', "I'm not sure how to start"]
const LINE_H = 24
const MAX_ROWS = 4

interface Props {
  value: string
  onChange: (v: string) => void
  onSend: () => void
  /** sedang menunggu balasan → tombol Send nonaktif, tapi masih boleh mengetik */
  busy: boolean
  /** soal sudah selesai → input dimatikan */
  disabled: boolean
}

export function ChatInput({ value, onChange, onSend, busy, disabled }: Props) {
  const ref = useRef<HTMLTextAreaElement>(null)
  const counterId = useId()
  const canSend = !busy && !disabled && value.trim().length > 0

  // Tinggi otomatis
  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, LINE_H * MAX_ROWS + 20) + 'px'
  }, [value])

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      if (canSend) onSend()
    }
  }

  function fill(text: string) {
    onChange(text)
    requestAnimationFrame(() => {
      const el = ref.current
      if (!el) return
      el.focus()
      el.setSelectionRange(text.length, text.length)
    })
  }

  const showCounter = value.length >= SHOW_COUNTER_FROM

  return (
    <div className="border-t border-line bg-surface mm-safe-bottom px-3 pt-3">
      {!disabled && (
        <div className="mb-2 flex gap-2 overflow-x-auto pb-1">
          {QUICK_CHIPS.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => fill(c)}
              className="min-h-11 shrink-0 rounded-full border border-line bg-elevated px-3 text-small text-ink-2 hover:border-primary hover:text-ink"
            >
              {c.trim()}
              {c.endsWith(' ') ? '…' : ''}
            </button>
          ))}
        </div>
      )}
      <div className="flex items-end gap-2">
        <label className="sr-only" htmlFor={counterId + '-ta'}>
          Message to your tutor
        </label>
        <textarea
          id={counterId + '-ta'}
          ref={ref}
          rows={1}
          value={value}
          disabled={disabled}
          maxLength={MAX_MESSAGE_LENGTH}
          aria-describedby={showCounter ? counterId : undefined}
          placeholder={disabled ? 'This problem is finished.' : 'Write your thinking or your answer…'}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          className="min-h-11 flex-1 resize-none rounded-xl border border-line bg-elevated px-4 py-2.5 text-body leading-6 placeholder:text-muted focus:border-primary disabled:opacity-60"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={!canSend}
          className="flex min-h-11 min-w-11 items-center justify-center rounded-xl bg-primary px-4 font-semibold text-on-primary transition-colors duration-150 hover:bg-primary-hover active:bg-primary-pressed disabled:cursor-not-allowed disabled:opacity-40"
        >
          Send
        </button>
      </div>
      <div className="mt-1 flex min-h-5 items-center justify-between gap-2 text-small text-muted">
        <span>The tutor is an AI and can make mistakes.</span>
        {showCounter && (
          <span id={counterId} className={value.length >= MAX_MESSAGE_LENGTH ? 'text-danger' : 'text-warning'}>
            {value.length}/{MAX_MESSAGE_LENGTH}
          </span>
        )}
      </div>
    </div>
  )
}

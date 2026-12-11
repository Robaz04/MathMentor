// Bubble chat dengan varian: tutor, student, hint, error (PRD 9.4 & 10).
import type { ReactNode } from 'react'
import { MAX_HINTS } from '../../lib/config'
import { isDebug } from '../../lib/format'
import type { ChatMsg } from '../../state/types'
import { Button } from '../Button'

function TutorAvatar() {
  return (
    <span
      aria-hidden="true"
      className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-small font-semibold text-on-primary"
    >
      ∑
    </span>
  )
}

function Row({ side, children }: { side: 'left' | 'right'; children: ReactNode }) {
  return <div className={`mm-in flex gap-2 ${side === 'right' ? 'justify-end' : 'justify-start'}`}>{children}</div>
}

export function ChatBubble({ msg }: { msg: ChatMsg }) {
  if (msg.role === 'student') {
    return (
      <Row side="right">
        <div className="max-w-[85%] rounded-2xl rounded-br-md bg-bubble-student px-4 py-2.5 whitespace-pre-wrap break-words">
          <span className="sr-only">You: </span>
          {msg.content}
        </div>
      </Row>
    )
  }

  const isHint = msg.kind === 'hint'
  return (
    <Row side="left">
      <TutorAvatar />
      <div
        className={`max-w-[85%] rounded-2xl rounded-bl-md px-4 py-2.5 ${
          isHint ? 'border border-accent/50 bg-elevated' : 'bg-elevated'
        }`}
      >
        {isHint && (
          <span className="mb-1.5 inline-flex items-center gap-1 rounded-full bg-accent/15 px-2 py-0.5 text-small font-medium text-accent">
            <span aria-hidden="true">💡</span> Hint {msg.hintNo ?? ''}/{MAX_HINTS}
          </span>
        )}
        <p className="whitespace-pre-wrap break-words">
          <span className="sr-only">Tutor: </span>
          {msg.content}
        </p>
        {isDebug() && (msg.source || msg.flags?.length) ? (
          <p className="mt-1 font-mono text-small text-muted">
            source={msg.source ?? '?'} flags=[{msg.flags?.join(', ')}]
          </p>
        ) : null}
      </div>
    </Row>
  )
}

export function ErrorBubble({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Row side="left">
      <TutorAvatar />
      <div role="alert" className="max-w-[85%] rounded-2xl rounded-bl-md border border-danger/60 bg-elevated px-4 py-3">
        <p className="text-ink">
          <span aria-hidden="true">⚠️ </span>
          {message}
        </p>
        <Button variant="secondary" size="sm" className="mt-2" onClick={onRetry}>
          Retry
        </Button>
      </div>
    </Row>
  )
}

export function TypingIndicator({ slow }: { slow: boolean }) {
  return (
    <Row side="left">
      <TutorAvatar />
      <div className="rounded-2xl rounded-bl-md bg-elevated px-4 py-3" role="status">
        <span className="flex items-center gap-2 text-ink-2">
          <span className="flex gap-1" aria-hidden="true">
            <span className="mm-dot h-1.5 w-1.5 rounded-full bg-ink-2" />
            <span className="mm-dot h-1.5 w-1.5 rounded-full bg-ink-2" />
            <span className="mm-dot h-1.5 w-1.5 rounded-full bg-ink-2" />
          </span>
          {slow ? 'This is taking a bit longer…' : 'Tutor is thinking…'}
        </span>
      </div>
    </Row>
  )
}

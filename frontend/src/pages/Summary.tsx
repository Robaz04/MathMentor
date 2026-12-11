// "/summary" — ringkasan sesi (PRD 9.5)
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { ChatBubble } from '../components/chat/ChatBubble'
import { useToast } from '../components/Toast'
import { Accordion, Card, Chip, ScoreRing, StatCard } from '../components/ui'
import { formatDuration, truncate } from '../lib/format'
import { scoreLabel, sessionScore } from '../lib/score'
import { pickProblems } from '../lib/topics'
import { useSession } from '../state/session'
import type { ProblemStatus, Session } from '../state/types'

const STATUS_CHIP: Record<ProblemStatus, { label: string; tone: 'success' | 'neutral' | 'warning' }> = {
  solved: { label: 'Solved', tone: 'success' },
  skipped: { label: 'Skipped', tone: 'neutral' },
  active: { label: 'Not finished', tone: 'warning' },
  pending: { label: 'Not started', tone: 'neutral' },
}

function sessionDurationMs(s: Session): number {
  const start = Date.parse(s.startedAt)
  const finishes = s.problems.map((p) => (p.finishedAt ? Date.parse(p.finishedAt) : 0))
  const end = s.endedAt ? Date.parse(s.endedAt) : Math.max(Date.now(), ...finishes)
  return Number.isFinite(start) && Number.isFinite(end) ? end - start : 0
}

export default function Summary() {
  const { user, session, startSession, clearSession } = useSession()
  const navigate = useNavigate()
  const toast = useToast()
  const [restarting, setRestarting] = useState(false)
  const s = session as Session // dijamin ada oleh RequireResult

  const score = sessionScore(s.problems) ?? 0
  const label = scoreLabel(score)
  const complete = s.problems.every((p) => p.status === 'solved' || p.status === 'skipped')
  const solved = s.problems.filter((p) => p.status === 'solved').length
  const skipped = s.problems.filter((p) => p.status === 'skipped').length
  const hints = s.problems.reduce((n, p) => n + p.hintsUsed, 0)

  async function practiceAgain() {
    setRestarting(true)
    try {
      const all = await api.problems()
      const picked = pickProblems(all, s.topic, s.difficulty)
      if (picked.length === 0) throw new Error('no problems')
      startSession({ topic: s.topic, topicName: s.topicName, difficulty: s.difficulty, problems: picked })
      navigate('/learn')
    } catch {
      toast("Couldn't start a new session. Check that the server is running.")
      setRestarting(false)
    }
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-8 px-4 py-8">
      <header>
        <h1 className="text-h1 font-semibold">{complete ? 'Session complete!' : 'Session so far'}</h1>
        <p className="mt-1 text-ink-2">
          {user?.name ? `${user.name} · ` : ''}
          {s.topicName} · {s.difficulty}
        </p>
      </header>

      <Card className="flex flex-col items-center gap-6 p-6 sm:flex-row sm:items-center">
        <ScoreRing score={score} />
        <div className="flex flex-col items-center gap-2 text-center sm:items-start sm:text-left">
          <Chip tone={label.tone} className="text-body font-semibold">
            {label.label}
          </Chip>
          <p className="text-h3">{label.tip}</p>
          <p className="text-small text-ink-2">
            This shows how this session went. It is not a test of everything you know.
          </p>
        </div>
      </Card>

      <section aria-label="Session stats" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Problems solved" value={`${solved}/${s.problems.length}`} />
        <StatCard label="Hints used" value={hints} />
        <StatCard label="Problems skipped" value={skipped} />
        <StatCard label="Time spent" value={formatDuration(sessionDurationMs(s))} />
      </section>

      <section aria-labelledby="per-problem" className="flex flex-col gap-3">
        <h2 id="per-problem" className="text-h2 font-semibold">
          Problem by problem
        </h2>
        {s.problems.map((p, i) => (
          <Accordion
            key={p.id}
            header={
              <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
                <span className="font-medium">
                  {i + 1}. {truncate(p.text, 60)}
                </span>
                <span className="flex flex-wrap items-center gap-2 text-small text-ink-2 sm:ml-auto">
                  <Chip tone={STATUS_CHIP[p.status].tone}>{STATUS_CHIP[p.status].label}</Chip>
                  <span>Score {p.score ?? '–'}</span>
                  <span>· {p.hintsUsed} {p.hintsUsed === 1 ? 'hint' : 'hints'}</span>
                </span>
              </div>
            }
          >
            <p className="leading-7">{p.text}</p>
            <h3 className="mt-4 mb-2 text-small font-medium text-ink-2">Conversation</h3>
            <div className="flex flex-col gap-3">
              {p.messages.map((m, j) => (
                <ChatBubble key={j} msg={m} />
              ))}
            </div>
          </Accordion>
        ))}
      </section>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Button onClick={practiceAgain} loading={restarting}>
          Practice again
        </Button>
        <Button
          variant="secondary"
          onClick={() => {
            clearSession()
            navigate('/topics')
          }}
        >
          Choose new topic
        </Button>
        <Button
          variant="ghost"
          onClick={() => {
            clearSession()
            navigate('/')
          }}
        >
          Finish
        </Button>
      </div>
    </div>
  )
}

// "/topics" — pilih topik dan level (PRD 9.3).
// Backend belum punya GET /topics, jadi topik & jumlah soal diturunkan dari GET /problems.
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { DIFFICULTIES, type Difficulty, type Problem } from '../api/types'
import { Button } from '../components/Button'
import { Card, ErrorBanner, Skeleton } from '../components/ui'
import { PROBLEMS_PER_SESSION } from '../lib/config'
import { LEVEL_HELP, groupTopics, pickProblems, type TopicGroup } from '../lib/topics'
import { useSession } from '../state/session'
import { isActive } from '../state/types'

export default function Topics() {
  const { user, session, startSession } = useSession()
  const navigate = useNavigate()
  const [problems, setProblems] = useState<Problem[] | null>(null)
  const [loadError, setLoadError] = useState(false)
  const [reload, setReload] = useState(0)
  const [topic, setTopic] = useState<string | null>(null)
  const [level, setLevel] = useState<Difficulty | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    setProblems(null)
    setLoadError(false)
    api
      .problems(ctrl.signal)
      .then(setProblems)
      .catch((e) => {
        if (!ctrl.signal.aborted) {
          console.error(e)
          setLoadError(true)
        }
      })
    return () => ctrl.abort()
  }, [reload])

  const groups = useMemo(() => (problems ? groupTopics(problems) : []), [problems])
  const selected = groups.find((g) => g.topic === topic) ?? null
  const count = selected && level ? selected.counts[level] : 0
  const sessionSize = Math.min(count, PROBLEMS_PER_SESSION)

  function chooseTopic(g: TopicGroup) {
    setTopic(g.topic)
    // Bila level yang sedang dipilih tidak punya soal di topik ini, pilih level pertama yang ada.
    if (!level || g.counts[level] === 0) setLevel(DIFFICULTIES.find((d) => g.counts[d] > 0) ?? null)
  }

  function start() {
    if (!selected || !level || !problems || count === 0) return
    startSession({
      topic: selected.topic,
      topicName: selected.topicName,
      difficulty: level,
      problems: pickProblems(problems, selected.topic, level),
    })
    navigate('/learn')
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8 pb-32">
      <h1 className="text-h1 font-semibold">Hi, {user?.name}! What do you want to practice?</h1>

      {isActive(session) && (
        <ErrorBanner title="You have a session in progress" tone="warning" retryLabel="Continue" onRetry={() => navigate('/learn')}>
          {session!.topicName} · {session!.difficulty}. Starting a new session will replace it.
        </ErrorBanner>
      )}

      {loadError && (
        <ErrorBanner title="Couldn't load problems." onRetry={() => setReload((n) => n + 1)}>
          The tutor server may be offline. Start the server and try again.
        </ErrorBanner>
      )}

      {/* Topik */}
      <section aria-labelledby="topic-heading">
        <h2 id="topic-heading" className="mb-3 text-h3 font-semibold">
          1. Choose a topic
        </h2>
        {!problems && !loadError ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading topics">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-36" />
            ))}
          </div>
        ) : problems && problems.length === 0 ? (
          <Card className="p-6 text-ink-2">No problems yet. Ask your teacher to add some.</Card>
        ) : (
          <div role="group" aria-label="Topic" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {groups.map((g) => {
              const disabled = g.total === 0
              const checked = topic === g.topic
              return (
                <button
                  key={g.topic}
                  type="button"
                  aria-pressed={checked}
                  disabled={disabled}
                  onClick={() => chooseTopic(g)}
                  className={`flex min-h-36 flex-col items-start gap-1 rounded-xl border p-5 text-left transition-colors duration-150 ${
                    checked ? 'border-primary bg-primary/10' : 'border-line bg-surface hover:border-primary/60'
                  } disabled:cursor-not-allowed disabled:opacity-50`}
                >
                  <span aria-hidden="true" className="text-3xl">
                    {g.icon}
                  </span>
                  <span className="text-h3 font-semibold">{g.topicName}</span>
                  <span className="text-small text-ink-2">{g.description}</span>
                  <span className="mt-auto pt-2 text-small text-ink-2">
                    {disabled ? 'Coming soon' : `${g.total} problems`}
                    {checked && <span className="ml-2 text-primary-hover">✓ Selected</span>}
                  </span>
                </button>
              )
            })}
          </div>
        )}
      </section>

      {/* Level */}
      <section aria-labelledby="level-heading">
        <h2 id="level-heading" className="mb-3 text-h3 font-semibold">
          2. Choose a level
        </h2>
        <div role="group" aria-label="Level" className="grid grid-cols-3 gap-1 rounded-xl border border-line bg-surface p-1">
          {DIFFICULTIES.map((d) => {
            const n = selected?.counts[d] ?? 0
            const disabled = !selected || n === 0
            const checked = level === d && !!selected
            return (
              <button
                key={d}
                type="button"
                aria-pressed={checked}
                disabled={disabled}
                onClick={() => setLevel(d)}
                className={`flex min-h-16 flex-col items-center justify-center rounded-lg px-2 py-2 transition-colors duration-150 ${
                  checked ? 'bg-primary text-on-primary' : 'text-ink hover:bg-elevated'
                } disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent`}
              >
                <span className="font-semibold">{d}</span>
                <span className={`text-small ${checked ? 'text-on-primary' : 'text-ink-2'}`}>
                  {LEVEL_HELP[d]}
                  {selected ? ` · ${n}` : ''}
                </span>
              </button>
            )
          })}
        </div>
        {!selected && <p className="mt-2 text-small text-ink-2">Pick a topic first to see available levels.</p>}
      </section>

      {/* Bar aksi menempel di bawah */}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-col gap-2 mm-safe-bottom px-4 pt-3 sm:flex-row sm:items-center">
          <p className="flex-1 text-small text-ink-2" aria-live="polite">
            {selected && level && count > 0
              ? `${selected.topicName} · ${level} · ${sessionSize} problem${sessionSize === 1 ? '' : 's'}`
              : 'Choose a topic and a level to start.'}
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => navigate('/')} className="flex-1 sm:flex-none">
              Back
            </Button>
            <Button onClick={start} disabled={!selected || !level || count === 0} className="flex-[2] sm:flex-none">
              Start Learning
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}

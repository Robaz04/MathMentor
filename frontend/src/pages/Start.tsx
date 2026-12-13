import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api/client'
import { levels } from '../api/types'
import type { Difficulty, Filters, Problem } from '../api/types'
import { EditName, ErrorBanner, Icon, NameForm } from '../components/ui'
import { useApp } from '../state/app'
import { makeSession, MAX_SESSION_PROBLEMS } from '../state/session'

const steps = [
  ['grid', 'Pick a topic', 'Choose what you want to practice and a level that feels right.'],
  ['chat', 'Chat with your tutor', 'Share your thinking and get a nudge when you need one.'],
  ['chart', 'See your progress', 'Find out what clicked and what to practice next.'],
] as const
export function Home() {
  const { user, session, saveUser, toast, health, checkHealth } = useApp()
  const [editing, setEditing] = useState(false)
  const navigate = useNavigate()
  const canResume = session && session.currentIndex < session.problems.length
  return <main id="main" className="shell page home-page">
    {health === null && <ErrorBanner retry={checkHealth}>The tutor is offline. Start the server and try again.</ErrorBanner>}
    <section className="hero-grid">
      <div className="hero-copy">
        <p className="eyebrow"><Icon name="spark" size={16} /> YOUR MATH PRACTICE SPACE</p>
        <h1>Think it through.<br /><span>Make math click.</span></h1>
        <p className="hero-description">Your math coach helps you think, not just get answers. Tackle word problems at your pace, one good question at a time.</p>
      </div>
      <div className="card welcome-card">
        <div className="tile-icon mb-4"><Icon name={user ? 'check' : 'book'} /></div>
        <h2>{user ? `Welcome back, ${user.name}!` : 'Ready to practice?'}</h2>
        <p className="muted mt-2 mb-5">{user ? 'Pick up where you left off or try something new.' : 'Make this space yours before you start.'}</p>
        {user ? <div className="grid gap-2">
          <Link className="button primary" to={canResume ? '/learn' : '/topics'}>Continue<Icon name="arrow" /></Link>
          <button className="button ghost" onClick={() => setEditing(true)}>Not you? Change name</button>
        </div> : <NameForm action="Start" onSave={value => { saveUser(value); toast('Name saved'); navigate('/topics') }} />}
      </div>
    </section>
    <section className="home-steps" aria-labelledby="steps-title">
      <h2 id="steps-title" className="mb-4">How it works</h2>
      <div className="grid gap-3 md:grid-cols-3">
        {steps.map(([icon, title, text], i) => <article className="card step" key={title}>
          <div className="flex items-center justify-between"><span className="tile-icon"><Icon name={icon} /></span><span className="step-number">0{i + 1}</span></div>
          <h3 className="mt-4">{title}</h3><p className="muted small mt-1">{text}</p>
        </article>)}
      </div>
    </section>
    {editing && <EditName close={() => setEditing(false)} />}
  </main>
}

type Topic = { id: string; name: string; counts: Record<Difficulty, number> }
function group(problems: Problem[]) {
  const topics = new Map<string, Topic>()
  for (const problem of problems) {
    const topic = topics.get(problem.topic) ?? { id: problem.topic, name: problem.topic_name, counts: { Easy: 0, Medium: 0, Hard: 0 } }
    topic.counts[problem.difficulty]++
    topics.set(topic.id, topic)
  }
  return [...topics.values()]
}
const levelSteps = { Easy: '1–3 steps', Medium: '4–5 steps', Hard: '6+ steps' }
const topicDetails = [
  [/money|shop/i, 'coin', 'Practice prices, spending, and savings.'],
  [/time|schedule/i, 'clock', 'Work with clocks, schedules, and durations.'],
  [/fraction|ratio|percent/i, 'fraction', 'Reason about parts, proportions, and wholes.'],
] as const
const problemCount = (count: number) => `${count} ${count === 1 ? 'problem' : 'problems'}`

export async function startSession(filters: Required<Filters>) {
  const result = await api.problems(filters)
  const matches = result.problems.filter(item => item.topic === filters.topic && item.difficulty === filters.difficulty)
  return matches.length ? makeSession(matches) : null
}

export function Topics() {
  const { user, saveSession } = useApp()
  const navigate = useNavigate()
  const [problems, setProblems] = useState<Problem[] | null>(null)
  const [error, setError] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [topicId, setTopicId] = useState('')
  const [level, setLevel] = useState<Difficulty | null>(null)
  const [starting, setStarting] = useState(false)
  const [startError, setStartError] = useState('')
  const leave = useRef(false)
  useEffect(() => {
    leave.current = false
    return () => { leave.current = true }
  }, [])
  useEffect(() => {
    let active = true
    api.problems().then(result => { if (active) setProblems(result.problems) }, () => { if (active) setError(true) })
    return () => { active = false }
  }, [attempt])
  const topics = group(problems ?? [])
  const selected = topics.find(topic => topic.id === topicId)
  const count = selected && level ? selected.counts[level] : 0
  const ready = !!selected && !!level && !!count
  function refresh() { setProblems(null); setError(false); setStartError(''); setAttempt(value => value + 1) }
  async function start() {
    if (!selected || !level || !ready || starting) return
    setStarting(true)
    setStartError('')
    try {
      const session = await startSession({ topic: selected.id, difficulty: level })
      if (leave.current) return
      if (!session) { refresh(); setStartError('No problems match that selection anymore. Pick another topic or level.'); return }
      saveSession(session)
      navigate('/learn')
    } catch (error) {
      if (!leave.current) setStartError(error instanceof ApiError && error.status === 404 ? 'No problems match that selection anymore.' : 'Could not start practice. Check your connection and try again.')
    } finally { if (!leave.current) setStarting(false) }
  }
  return <main id="main" className="shell page">
    <p className="eyebrow"><Icon name="grid" size={16} /> PRACTICE SETUP</p>
    <h1 className="mt-3">Hi, {user?.name}! What do you want to practice?</h1>
    <p className="muted mt-2">Pick a topic and difficulty to build a short practice session.</p>
    {error ? <div className="mt-6"><ErrorBanner retry={refresh}>Could not load problems. Make sure the server is running.</ErrorBanner></div> : !problems ?
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 mt-6" role="status" aria-label="Loading problems">{[0, 1, 2].map(i => <div className="skeleton" key={i} />)}</div> : !topics.length ?
      <div className="card mt-6"><h2>No problems yet</h2><p className="muted mt-1">Check back after problems have been added to the server.</p><button className="button secondary mt-3" onClick={refresh}>Retry</button></div> : <>
      <fieldset className="mt-7" disabled={starting}><legend className="section-label">1. Choose a topic</legend>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {topics.map(topic => {
            const total = Object.values(topic.counts).reduce((a, b) => a + b, 0)
            const match = topicDetails.find(([pattern]) => pattern.test(`${topic.id} ${topic.name}`))
            return <label className="card topic-card selectable" key={topic.id}>
              <input type="radio" name="topic" checked={topicId === topic.id} disabled={!total} onChange={() => { setTopicId(topic.id); setLevel(level && topic.counts[level] ? level : null); setStartError('') }} />
              <span className="flex items-start justify-between gap-2"><span className="tile-icon"><Icon name={match?.[1] ?? 'book'} /></span><span className="chip">{total ? problemCount(total) : 'Coming soon'}</span></span>
              <span className="topic-title">{topic.name}</span><span className="small muted">{match?.[2] ?? `Build your word-problem skills with ${topic.name.toLowerCase()}.`}</span>
            </label>
          })}
        </div>
      </fieldset>
      <fieldset className="mt-6" disabled={starting}><legend className="section-label">2. Choose a difficulty</legend>
        <div className="level-group">{levels.map(option => <label className="selectable level" key={option}>
          <input type="radio" name="level" checked={level === option} disabled={!selected?.counts[option]} onChange={() => { setLevel(option); setStartError('') }} />
          <span className="font-semibold">{option}</span><span className="small muted">{levelSteps[option]}</span>
          {selected && <span className="small muted">{problemCount(selected.counts[option])}</span>}
        </label>)}</div>
      </fieldset>
      <div className="card selection mt-6">
        <div><p className="small muted">YOUR PRACTICE SESSION</p><p className="font-semibold mt-1" aria-live="polite">{ready ? `${selected.name} · ${level} · ${problemCount(Math.min(MAX_SESSION_PROBLEMS, count))}` : 'Choose a topic and difficulty'}</p></div>
        <button className="button primary" disabled={!ready || starting} onClick={start}>{starting ? 'Starting…' : 'Start Learning'}<Icon name="arrow" /></button>
      </div>
      {startError && <div className="mt-4"><ErrorBanner retry={ready ? start : undefined}>{startError}</ErrorBanner></div>}
    </>}
    <Link className="button ghost mt-4" to="/"><Icon name="back" /> Back</Link>
  </main>
}

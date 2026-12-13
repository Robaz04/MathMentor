import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ChatBubble, Confirm, ErrorBanner, Icon } from '../components/ui'
import { useApp } from '../state/app'
import { sessionStats } from '../state/session'
import type { Session } from '../state/session'
import { startSession } from './Start'

const advice = {
  'Got it': 'Try a harder level or explain one of your strategies to someone else.',
  'Almost there': 'Try another set and write down what each number in the problem means.',
  'Needs practice': 'Start with an easier set and use a hint when you get stuck.',
}
const timeLabel = (seconds: number) => {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor(seconds % 3600 / 60)
  return h ? `${h}h ${m}m` : m ? `${m}m ${seconds % 60}s` : `${seconds}s`
}

export function Summary() {
  const { session } = useApp()
  return session?.problems.some(round => round.score !== null) ? <SessionResults key={session.id} session={session} /> : <Navigate to="/topics" replace />
}

function SessionResults({ session }: { session: Session }) {
  const { user, saveSession } = useApp()
  const navigate = useNavigate()
  const [query] = useSearchParams()
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const mounted = useRef(false)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  const { score, solved, skipped, hints, label, seconds } = sessionStats(session)
  const complete = solved + skipped === session.problems.length
  const stats = [
    ['check', 'Solved', `${solved}/${session.problems.length}`], ['light', 'Hints used', hints],
    ['arrow', 'Skipped', skipped], ['clock', 'Total time', timeLabel(seconds)],
  ] as const
  async function again() {
    if (starting) return
    setStarting(true)
    setError('')
    try {
      const next = await startSession({ topic: session.topic, difficulty: session.difficulty })
      if (!mounted.current) return
      if (!next) { setError('No problems are available for this topic and level now.'); return }
      saveSession(next)
      navigate('/learn')
    } catch { if (mounted.current) setError('Could not start a new session. Try again.') }
    finally { if (mounted.current) setStarting(false) }
  }
  return <main id="main" className="shell page results-page">
    <p className="eyebrow"><Icon name="chart" size={16} /> PRACTICE RESULTS</p>
    <h1 className="mt-3">{complete ? 'Session complete!' : 'Session so far'}</h1>
    <p className="muted mt-2">{user?.name ? `${user.name}, here’s how practice went.` : 'Here’s how practice went.'} {session.topicName} · {session.difficulty}</p>
    <section className="card score-card mt-6" aria-label="Session score">
      <div className="score-ring" aria-label={`Score: ${score} out of 100`} role="img">
        <svg viewBox="0 0 120 120" aria-hidden="true"><circle className="ring-track" cx="60" cy="60" r="52" /><circle className="ring-value" cx="60" cy="60" r="52" pathLength="100" strokeDasharray={`${score} 100`} /></svg>
        <span aria-hidden="true"><strong>{score}</strong><span className="small muted"> / 100</span></span>
      </div>
      <div><span className="chip label-chip">{label}</span><h2 className="mt-3">Your session score</h2><p className="muted mt-1">{advice[label]}</p></div>
    </section>
    <div className="stat-grid mt-4">{stats.map(([icon, title, value]) => <div className="card stat" key={title}><Icon name={icon} /><p className="muted small mt-2">{title}</p><p className="stat-value">{value}</p></div>)}</div>
    <section className="mt-7" aria-labelledby="review-title">
      <h2 id="review-title">Review your problems</h2>
      <div className="grid gap-2 mt-3">{session.problems.map((round, i) => <details className="card accordion" key={round.id}>
        <summary><span><strong>Problem {i + 1}</strong><span className="small muted block">{round.status === 'active' ? 'In progress' : round.status === 'pending' ? 'Not started' : round.status === 'solved' ? 'Solved' : 'Skipped'} · {round.hintsUsed} {round.hintsUsed === 1 ? 'hint' : 'hints'}</span></span>
          <span className="flex items-center gap-3"><span className="small">{round.score === null ? 'Not scored' : `${round.score}/100`}</span><Icon name="chevron" size={16} /></span></summary>
        <div className="accordion-body"><p>{round.problem.problem}</p>
          {round.messages.length > 0 && <details className="transcript mt-3"><summary>Chat transcript<Icon name="chevron" size={16} /></summary><div className="grid gap-3 mt-2">{round.messages.map((message, index) => <ChatBubble message={message} avatar={user?.avatar} debug={query.get('debug') === '1'} key={index} />)}</div></details>}
        </div>
      </details>)}</div>
    </section>
    <div className="flex flex-wrap gap-2 mt-6">
      <button className="button primary" disabled={starting} onClick={again}>{starting ? 'Starting…' : 'Practice again'}<Icon name="arrow" /></button>
      <Link className="button secondary" to="/topics">Choose new topic</Link>
      <button className="button ghost" onClick={() => { navigate('/', { flushSync: true }); saveSession(null) }}>Finish</button>
    </div>
    {error && <div className="mt-4"><ErrorBanner retry={again}>{error}</ErrorBanner></div>}
  </main>
}

export function About() {
  const { health, checking, checkHealth, reset, toast } = useApp()
  const [confirming, setConfirming] = useState(false)
  const navigate = useNavigate()
  return <main id="main" className="shell page about-page">
    <p className="eyebrow"><Icon name="book" size={16} /> PRACTICE GUIDE</p>
    <h1 className="mt-3">How MathMentor works</h1>
    <p className="muted mt-2">A math practice space that helps you find your own answers.</p>
    <div className="notice about-note mt-6"><Icon name="info" /><p>The tutor is an AI and can make mistakes. If something looks wrong, ask your teacher.</p></div>
    <div className="grid gap-3 md:grid-cols-2 mt-5">
      <section className="card"><h2>Get started</h2><ol className="list-decimal pl-5 grid gap-2 mt-3 muted"><li>Pick a topic and difficulty.</li><li>Read the problem and share your thinking with the tutor.</li><li>Ask for a hint if you get stuck.</li><li>Review your score and conversation when you finish.</li></ol><p className="mt-4">Tip: Write your steps, not just the answer.</p></section>
      <section className="card"><h2>Scores and hints</h2><p className="muted mt-3">A solved problem starts at 100 points. Each hint costs 15 points, and each student message after the third costs 5 points. A skipped problem earns 0. Your session score is the average of solved and skipped problems.</p><p className="muted mt-3">You have up to three hints per problem. The first gives a gentle nudge, the second points to useful information, and the third helps you plan your next step.</p></section>
    </div>
    <section className="mt-6"><h2 className="mb-3">Common questions</h2>
      <details className="card accordion"><summary><strong>Why doesn't the tutor just give me the answer?</strong><Icon name="chevron" size={16} /></summary><div className="accordion-body muted">Working it out helps you build a skill you can use on the next problem. The tutor asks questions and gives hints. Once your answer attempt is checked, choose View solution to see the worked steps. Viewing them doesn’t change your score or end the problem.</div></details>
      <details className="card accordion mt-2"><summary><strong>Where is my progress stored?</strong><Icon name="chevron" size={16} /></summary><div className="accordion-body muted">Your name and session are saved in this browser. The tutor server receives the conversation when you send a message or ask for a hint.</div></details>
    </section>
    <section className="card mt-6"><h2>Server status</h2>
      <div role="status" className="mt-3"><p className="flex items-center gap-2"><span className={`status-dot ${health?.loaded ? 'connected' : health ? 'checking' : health === null ? 'offline' : 'checking'}`} />{health === undefined ? 'Checking…' : health === null ? 'Not connected' : health.loaded ? 'Connected' : 'Server is up but the model is not loaded'}</p>
        {health?.loaded && <p className="small muted mt-1">{health.model ?? 'Model name unavailable'} · {health.problems} problems</p>}
        {health && !health.loaded && health.error && <p className="small muted mt-1 break-words">{health.error.split('\n')[0].slice(0, 180)}</p>}
      </div>
      <button className="button secondary mt-3" disabled={checking} onClick={checkHealth}>{checking ? 'Checking…' : 'Check again'}</button>
    </section>
    <section className="card mt-4"><h2>Your local data</h2><p className="muted mt-2">You can remove your name and saved practice from this browser.</p><button className="button danger mt-3" onClick={() => setConfirming(true)}>Reset my name &amp; progress</button></section>
    {confirming && <Confirm title="Reset your name and progress?" text="This permanently removes your name and saved practice from this browser. You cannot undo this." action="Reset data" close={() => setConfirming(false)} confirm={() => { if (reset()) { setConfirming(false); toast('Name and progress reset'); navigate('/') } else { setConfirming(false); toast('Could not reset browser data') } }} />}
  </main>
}

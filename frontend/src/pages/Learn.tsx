import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useBlocker, useNavigate, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../api/client'
import type { ChatReply, Solution } from '../api/types'
import { ChatBubble, Confirm, ErrorBanner, Icon, Modal } from '../components/ui'
import { useApp } from '../state/app'
import { applyReply, nextRound, queueTurn, requestFor, skipRound } from '../state/session'
import type { Round, Session } from '../state/session'

const suggestions = ['I think the answer is…', 'Can you explain that?', "I'm not sure how to start"]
const turns = new WeakMap<Round, Promise<ChatReply>>()
function runTurn(round: Round) {
  const running = turns.get(round)
  if (running) return running
  const request = api.chat(requestFor(round)).finally(() => turns.delete(round))
  turns.set(round, request)
  return request
}

export function Learn() {
  const { session, user } = useApp()
  if (!user || !session) return <Navigate to="/topics" replace />
  const round = session.problems[session.currentIndex]
  if (!round) return <Navigate to="/summary" replace />
  return <LearnRound key={`${session.id}:${round.id}`} session={session} round={round} />
}

function WorkedSolution({ id, ticket, active, close }: { id: string; ticket: string; active: boolean; close: () => void }) {
  // ponytail: keep only the ticket across refresh; fetch the worked solution on demand.
  const [result, setResult] = useState<Solution | 'expired' | 'missing' | 'failed' | null>(null)
  async function load() {
    setResult(null)
    try { setResult(await api.solution(id, ticket)) }
    catch (cause) {
      const status = cause instanceof ApiError ? cause.status : 0
      setResult(status === 403 || status === 410 ? 'expired' : status === 404 ? 'missing' : 'failed')
    }
  }
  useEffect(() => { void load() }, [id, ticket])
  return <Modal title="Worked solution" close={close}>
    <div className="mt-3 wrap-anywhere">
      {!result ? <p role="status">Loading solution…</p> : result === 'expired' ?
        <ErrorBanner>{active ? 'Solution access expired. Submit another answer to unlock it again.' : 'Solution access expired. You can still continue.'}</ErrorBanner> :
        result === 'missing' ? <ErrorBanner>This solution is no longer available.</ErrorBanner> :
        result === 'failed' ? <ErrorBanner retry={() => void load()}>Could not load the solution. Try again.</ErrorBanner> :
        <><ol className="list-decimal space-y-2 pl-6">{result.steps.map((step, index) =>
          index === result.steps.length - 1 && step.trim() === result.answer.trim() ? null : <li key={index}>{step}</li>)}</ol>
          <p className="mt-3"><strong>Answer:</strong> {result.answer}</p></>}
    </div>
  </Modal>
}

function LearnRound({ session, round }: { session: Session; round: Round }) {
  const { user, saveSession, toast } = useApp()
  const navigate = useNavigate()
  const [query] = useSearchParams()
  const [text, setText] = useState('')
  const [waiting, setWaiting] = useState(false)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState('')
  const [modal, setModal] = useState<'exit' | 'skip' | 'solution' | null>(null)
  const [problemOpen, setProblemOpen] = useState(true)
  const [atLatest, setAtLatest] = useState(true)
  const log = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const bottom = useRef(true)
  const inFlight = useRef(false)
  const mounted = useRef(false)
  const finished = round.status === 'solved' || round.status === 'skipped'
  const last = session.currentIndex === session.problems.length - 1
  const hintsLeft = 3 - round.hintsUsed
  const disabled = finished || waiting || !!round.pending
  const blocker = useBlocker(({ historyAction, nextLocation }) => historyAction === 'POP' && nextLocation.pathname !== '/learn')
  useEffect(() => { if (blocker.state === 'blocked') blocker.reset() }, [blocker])
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (!waiting) return
    const id = window.setTimeout(() => setSlow(true), 8000)
    return () => window.clearTimeout(id)
  }, [waiting])
  useLayoutEffect(() => {
    if (bottom.current && log.current) log.current.scrollTop = log.current.scrollHeight
  }, [round.messages, round.pending, waiting, slow, error])
  useLayoutEffect(() => {
    if (!input.current) return
    input.current.style.height = 'auto'
    input.current.style.height = `${input.current.scrollHeight + 2}px`
  }, [text, finished])

  function update(before: Round, next: Round) {
    saveSession(current => current?.id !== session.id || current.problems[session.currentIndex] !== before ? current : {
      ...current, problems: current.problems.map((item, index) => index === session.currentIndex ? next : item),
    })
  }
  function jump() {
    bottom.current = true
    setAtLatest(true)
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  }
  function onScroll() {
    if (!log.current) return
    const node = log.current
    bottom.current = node.scrollHeight - node.scrollTop - node.clientHeight <= 40
    setAtLatest(bottom.current)
  }
  async function send(pending: Round) {
    if (inFlight.current) return
    inFlight.current = true
    setWaiting(true)
    setSlow(false)
    setError('')
    try {
      update(pending, applyReply(pending, await runTurn(pending)))
    } catch (cause) {
      if (!mounted.current) return
      if (cause instanceof ApiError && cause.status === 404) {
        saveSession(current => current?.id === session.id ? null : current)
        toast('That problem is no longer available. Pick another topic.')
        navigate('/topics', { replace: true })
      } else if (cause instanceof ApiError && cause.status === 422) {
        console.error('The tutor rejected the chat request (422).', cause)
        setError('Could not send your message. Try again.')
      } else if (cause instanceof ApiError && cause.status === 503) {
        setError('The tutor is not ready yet')
      } else {
        setError(cause instanceof Error && cause.name === 'AbortError' ? 'The tutor took too long to reply.' : 'Could not reach the tutor. Check your connection and try again.')
      }
    } finally {
      inFlight.current = false
      if (mounted.current) setWaiting(false)
    }
  }
  function queue(kind: 'student' | 'hint') {
    if (inFlight.current) return
    const next = queueTurn(round, kind, text)
    if (next === round) return
    update(round, next)
    if (kind === 'student') setText('')
    void send(next)
  }
  function submit(event: FormEvent) { event.preventDefault(); queue('student') }
  function advance() {
    saveSession(current => current?.id === session.id ? nextRound(current) : current)
  }
  function exit() {
    setModal(null)
    navigate(session.problems.some(item => item.score !== null) ? '/summary' : '/topics', { replace: true })
  }
  return <main id="main" className="shell learn-page">
    <div className="learn-top">
      <button className="button ghost exit-button" onClick={() => setModal('exit')}><Icon name="back" /> Exit</button>
      <div className="round-indicator"><h1>Problem {session.currentIndex + 1} of {session.problems.length}</h1>
        <div className="flex items-center gap-1.5 justify-center" aria-hidden="true">{session.problems.map((item, i) => <span key={item.id} className={`round-dot ${i === session.currentIndex ? 'current' : item.status}`} />)}</div>
      </div>
      <span className="chip level-chip">{session.difficulty}</span>
    </div>
    <div className="learn-grid">
      <section className="card problem-panel" aria-labelledby="problem-title">
        <div className="flex items-center justify-between gap-2"><p className="eyebrow"><Icon name="book" size={16} /> {session.topicName}</p>
          <button className="button ghost problem-toggle" aria-expanded={problemOpen} aria-controls="problem-content" onClick={() => setProblemOpen(value => !value)}>{problemOpen ? 'Hide' : 'Show'} problem<Icon name="chevron" size={16} /></button></div>
        <div id="problem-content" className={problemOpen ? '' : 'problem-collapsed'}>
          <h2 id="problem-title" className="mt-3">Your problem</h2>
          <p className="problem-text mt-2">{round.problem.problem}</p>
        </div>
        <div className="problem-tools">
          <div className="flex items-center justify-between gap-2"><label className="field-label mb-0" htmlFor="progress">Progress</label><span className="small muted">Hints left: {hintsLeft}</span></div>
          <progress id="progress" className="progress mt-2" max={1} value={round.progress} />
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-3">
            <button className="button secondary hint-button" disabled={!hintsLeft || disabled} onClick={() => queue('hint')}><Icon name="light" /> Get a hint</button>
            <button className="button ghost" disabled={finished || waiting} onClick={() => setModal('skip')}>Skip problem</button>
            {round.solutionTicket && <button className="button secondary" aria-haspopup="dialog" disabled={waiting} onClick={() => setModal('solution')}>View solution</button>}
          </div>
          {!hintsLeft && <p className="small muted mt-2">No hints left. Keep trying or skip.</p>}
        </div>
      </section>
      <section className="card chat-panel" aria-labelledby="chat-title">
        <div className="chat-head"><span className="tile-icon"><Icon name="spark" /></span><div><h2 id="chat-title">Your tutor</h2><p className="small muted">Work through one step at a time.</p></div></div>
        <div className="chat-stream" ref={log} onScroll={onScroll} tabIndex={0} role="log" aria-live="polite" aria-label="Tutor conversation">
          {round.messages.map((message, index) => <ChatBubble key={index} message={message} name="You" avatar={user?.avatar} debug={query.get('debug') === '1'} />)}
          {waiting && <div className="chat-feedback muted" role="status"><span className="thinking" aria-hidden="true">•••</span> {slow ? 'This is taking a bit longer…' : 'Tutor is thinking…'}</div>}
          {!waiting && round.pending && <ErrorBanner retry={() => void send(round)}>{error || 'This turn did not finish. Retry to keep going.'}</ErrorBanner>}
        </div>
        {!atLatest && <div className="jump"><button type="button" className="button secondary" onClick={jump}>Jump to latest<Icon name="chevron" size={16} /></button></div>}
        {finished ? <div className={`notice outcome ${round.status}`} role="status">
          <div><h3>{round.status === 'solved' ? 'Nice work!' : 'Problem skipped'}</h3><p className="small">Score: {round.score}/100 · Hints used: {round.hintsUsed}</p></div>
          <button className="button primary" onClick={advance}>{last ? 'See summary' : 'Next problem'}<Icon name="arrow" /></button>
        </div> : <form className="composer" onSubmit={submit}>
          <div className="quick-chips" aria-label="Message starters">{suggestions.map(value => <button key={value} className="button secondary" disabled={disabled} type="button" onClick={() => { setText(value); input.current?.focus() }}>{value}</button>)}</div>
          <div className="composer-input">
            <label htmlFor="student-message" className="sr-only">Your message</label>
            <textarea className="field" id="student-message" ref={input} rows={1} maxLength={500} value={text} disabled={disabled} placeholder="Share what you're thinking…" onChange={event => setText(event.target.value)} onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit() }
            }} />
            <button className="button primary" type="submit" aria-label="Send" disabled={disabled || !text.trim()}><span>Send</span><Icon name="send" size={17} /></button>
          </div>
          <div className="composer-note small muted"><span>AI tutor can make mistakes.</span>{text.length >= 400 && <span>{text.length}/500</span>}</div>
        </form>}
      </section>
    </div>
    {modal === 'solution' && round.solutionTicket && <WorkedSolution key={round.solutionTicket} id={round.id} ticket={round.solutionTicket} active={!finished} close={() => setModal(null)} />}
    {modal === 'exit' && <Confirm title="Exit practice?" text="Your conversation and progress stay on this device. You can continue later from the home page." action="Exit practice" close={() => setModal(null)} confirm={exit} />}
    {modal === 'skip' && <Confirm title="Skip this problem?" text="This problem will receive a score of 0 and count in your session results." action="Skip problem" close={() => setModal(null)} confirm={() => { update(round, skipRound(round)); setModal(null) }} />}
  </main>
}

/*
 * Store sesi + user (React Context + useReducer), disimpan otomatis ke localStorage:
 *   mm_user    → { name, avatar }
 *   mm_session → sesi aktif (lihat state/types.ts)
 * Refresh halaman memulihkan state dari sini (PRD 7 "Pemulihan").
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, type ReactNode } from 'react'
import type { Difficulty, Problem } from '../api/types'
import { nowIso, uuid } from '../lib/format'
import { problemScore } from '../lib/score'
import { clearAll, readJSON, writeJSON } from '../lib/storage'
import { isSession, isUser, type ChatMsg, type Session, type SessionProblem, type User } from './types'

interface State {
  user: User | null
  session: Session | null
}

type Action =
  | { type: 'setUser'; user: User }
  | { type: 'resetAll' }
  | { type: 'startSession'; session: Session }
  | { type: 'addStudentMessage'; index: number; msg: ChatMsg }
  | {
      type: 'applyReply'
      index: number
      msg: ChatMsg
      hintsUsed: number
      progress: number | null
      isCorrect: boolean
    }
  | { type: 'skip'; index: number }
  | { type: 'next' }
  | { type: 'endSession' }
  | { type: 'clearSession' }

function updateProblem(s: Session, index: number, fn: (p: SessionProblem) => SessionProblem): Session {
  return { ...s, problems: s.problems.map((p, i) => (i === index ? fn(p) : p)) }
}

function finish(p: SessionProblem, status: 'solved' | 'skipped'): SessionProblem {
  const done = { ...p, status, finishedAt: nowIso(), progress: status === 'solved' ? 1 : p.progress }
  return { ...done, score: problemScore(done) }
}

function reducer(state: State, a: Action): State {
  switch (a.type) {
    case 'setUser':
      return { ...state, user: a.user }
    case 'resetAll':
      return { user: null, session: null }
    case 'startSession':
      return { ...state, session: a.session }
    case 'clearSession':
      return { ...state, session: null }
  }

  const s = state.session
  if (!s) return state

  switch (a.type) {
    case 'addStudentMessage':
      return {
        ...state,
        session: updateProblem(s, a.index, (p) =>
          p.status !== 'active'
            ? p
            : { ...p, messages: [...p.messages, a.msg], studentMessages: p.studentMessages + 1 },
        ),
      }
    case 'applyReply':
      return {
        ...state,
        session: updateProblem(s, a.index, (p) => {
          if (p.status !== 'active') return p
          const next: SessionProblem = {
            ...p,
            messages: [...p.messages, a.msg],
            hintsUsed: a.hintsUsed,
            progress: a.progress ?? p.progress,
          }
          return a.isCorrect ? finish(next, 'solved') : next
        }),
      }
    case 'skip':
      return { ...state, session: updateProblem(s, a.index, (p) => (p.status === 'active' ? finish(p, 'skipped') : p)) }
    case 'next': {
      const nextIndex = s.currentIndex + 1
      if (nextIndex >= s.problems.length) return state
      const moved = updateProblem(s, nextIndex, (p) =>
        p.status === 'pending' ? { ...p, status: 'active', startedAt: nowIso() } : p,
      )
      return { ...state, session: { ...moved, currentIndex: nextIndex } }
    }
    case 'endSession':
      return { ...state, session: s.endedAt ? s : { ...s, endedAt: nowIso() } }
  }
  return state
}

function init(): State {
  return {
    user: readJSON('user', isUser),
    session: readJSON('session', isSession),
  }
}

/* ---------- Context ---------- */

interface SessionApi extends State {
  saveUser(user: User): void
  resetAll(): void
  startSession(opts: { topic: string; topicName: string; difficulty: Difficulty; problems: Problem[] }): void
  addStudentMessage(index: number, msg: ChatMsg): void
  applyReply(index: number, r: { msg: ChatMsg; hintsUsed: number; progress: number | null; isCorrect: boolean }): void
  skipProblem(index: number): void
  nextProblem(): void
  endSession(): void
  clearSession(): void
}

const Ctx = createContext<SessionApi | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, undefined, init)

  // Simpan otomatis setiap ada perubahan.
  useEffect(() => writeJSON('user', state.user), [state.user])
  useEffect(() => writeJSON('session', state.session), [state.session])

  const resetAll = useCallback(() => {
    clearAll()
    dispatch({ type: 'resetAll' })
  }, [])

  const startSession = useCallback<SessionApi['startSession']>(({ topic, topicName, difficulty, problems }) => {
    const now = nowIso()
    const session: Session = {
      version: 1,
      id: uuid(),
      topic,
      topicName,
      difficulty,
      startedAt: now,
      endedAt: null,
      currentIndex: 0,
      problems: problems.map((p, i) => ({
        id: p.id,
        text: p.problem,
        nSteps: p.nSteps,
        status: i === 0 ? 'active' : 'pending',
        hintsUsed: 0,
        progress: 0,
        studentMessages: 0,
        // Pesan pertama selalu opener, ditambahkan di sisi klien (PRD 9.4).
        messages: [{ role: 'tutor', content: p.opener, ts: now }],
        score: null,
        startedAt: i === 0 ? now : null,
        finishedAt: null,
      })),
    }
    dispatch({ type: 'startSession', session })
  }, [])

  const value = useMemo<SessionApi>(
    () => ({
      ...state,
      saveUser: (user) => dispatch({ type: 'setUser', user }),
      resetAll,
      startSession,
      addStudentMessage: (index, msg) => dispatch({ type: 'addStudentMessage', index, msg }),
      applyReply: (index, r) => dispatch({ type: 'applyReply', index, ...r }),
      skipProblem: (index) => dispatch({ type: 'skip', index }),
      nextProblem: () => dispatch({ type: 'next' }),
      endSession: () => dispatch({ type: 'endSession' }),
      clearSession: () => dispatch({ type: 'clearSession' }),
    }),
    [state, resetAll, startSession],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useSession(): SessionApi {
  const v = useContext(Ctx)
  if (!v) throw new Error('useSession must be used inside <SessionProvider>')
  return v
}

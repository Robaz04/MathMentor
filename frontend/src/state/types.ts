// Bentuk data yang disimpan di localStorage (PRD_Frontend bagian 7).
import type { Difficulty, Role } from '../api/types'

export interface User {
  name: string
  avatar: string
}

export type ProblemStatus = 'pending' | 'active' | 'solved' | 'skipped'

export interface ChatMsg {
  role: Role
  content: string
  ts: string
  /** 'hint' = balasan tutor atas tombol Get a hint (ditampilkan dengan lencana) */
  kind?: 'hint'
  hintNo?: number
  /** hanya untuk ?debug=1 */
  source?: string
  flags?: string[]
}

export interface SessionProblem {
  id: string
  text: string
  nSteps: number
  status: ProblemStatus
  hintsUsed: number
  progress: number
  studentMessages: number
  messages: ChatMsg[]
  score: number | null
  startedAt: string | null
  finishedAt: string | null
}

export interface Session {
  version: 1
  id: string
  topic: string
  topicName: string
  difficulty: Difficulty
  startedAt: string
  endedAt: string | null
  currentIndex: number
  problems: SessionProblem[]
}

export function isUser(v: unknown): v is User {
  const u = v as User
  return !!u && typeof u.name === 'string' && u.name.trim().length > 0 && typeof u.avatar === 'string'
}

export function isSession(v: unknown): v is Session {
  const s = v as Session
  return (
    !!s &&
    s.version === 1 &&
    typeof s.id === 'string' &&
    Array.isArray(s.problems) &&
    s.problems.length > 0 &&
    typeof s.currentIndex === 'number' &&
    s.currentIndex >= 0 &&
    s.currentIndex < s.problems.length &&
    s.problems.every((p) => p && typeof p.id === 'string' && Array.isArray(p.messages))
  )
}

export const hasResult = (s: Session | null) =>
  !!s && s.problems.some((p) => p.status === 'solved' || p.status === 'skipped')

export const isActive = (s: Session | null) => !!s && !s.endedAt

import { isCount, isFlags, isMessage, isProblem, isProgress, isRecord, isSolutionTicket, isSource, levels } from '../api/types.ts'
import type { ChatReply, ChatRequest, Message, Problem } from '../api/types.ts'

export const MAX_SESSION_PROBLEMS = 3
export const avatars = { fox: '🦊', owl: '🦉', cat: '🐈', frog: '🐸', panda: '🐼', robot: '🤖' }
export type Avatar = keyof typeof avatars
export type User = { name: string; avatar: Avatar }
export type ChatMessage = Message & { ts: string; hint?: number; source?: ChatReply['source']; flags?: string[] }
export type Round = {
  id: string; problem: Problem; status: 'pending' | 'active' | 'solved' | 'skipped'; hintsUsed: number;
  progress: number; studentMessages: number; messages: ChatMessage[]; score: number | null;
  startedAt: string | null; finishedAt: string | null; pending?: 'student' | 'hint'; solutionTicket?: string
}
export type Session = {
  id: string; topic: string; topicName: string; difficulty: Problem['difficulty']; startedAt: string;
  currentIndex: number; problems: Round[];
}
export const isUser = (v: unknown): v is User => isRecord(v) && typeof v.name === 'string' && v.name === v.name.trim() &&
  v.name.length >= 1 && v.name.length <= 20 && typeof v.avatar === 'string' && Object.hasOwn(avatars, v.avatar)
const isDate = (v: unknown): v is string => typeof v === 'string' && Number.isFinite(Date.parse(v))
const isChatMessage = (v: unknown): v is ChatMessage => isRecord(v) && isDate(v.ts) &&
  (v.hint === undefined || (v.role === 'tutor' && isCount(v.hint) && v.hint >= 1 && v.hint <= 3)) &&
  (v.source === undefined || isSource(v.source)) && (v.flags === undefined || isFlags(v.flags)) && isMessage(v)
function isRound(v: unknown): v is Round {
  if (!isRecord(v) || !isProblem(v.problem) || v.id !== v.problem.id || !isCount(v.hintsUsed) || v.hintsUsed > 3 ||
    !isProgress(v.progress) || !isCount(v.studentMessages) || !Array.isArray(v.messages) || !v.messages.every(isChatMessage) ||
    v.studentMessages !== v.messages.filter(message => message.role === 'student').length ||
    (v.solutionTicket !== undefined && !isSolutionTicket(v.solutionTicket))) return false
  if (v.status === 'pending') return v.startedAt === null && v.finishedAt === null && v.score === null && !v.messages.length && v.pending === undefined
  if (!isDate(v.startedAt) || v.messages[0]?.role !== 'tutor') return false
  if (v.status === 'active') return v.finishedAt === null && v.score === null &&
    (v.pending === undefined || v.pending === 'hint' || (v.pending === 'student' && v.messages.at(-1)?.role === 'student'))
  return (v.status === 'solved' || v.status === 'skipped') && v.pending === undefined && isDate(v.finishedAt) && isCount(v.score) && v.score <= 100
}
export function isSession(v: unknown): v is Session {
  if (!isRecord(v) || typeof v.id !== 'string' || typeof v.topic !== 'string' || typeof v.topicName !== 'string' ||
    !levels.some(level => level === v.difficulty) || !isDate(v.startedAt) || !Array.isArray(v.problems) ||
    !v.problems.length || v.problems.length > MAX_SESSION_PROBLEMS || !isCount(v.currentIndex) || v.currentIndex > v.problems.length || !v.problems.every(isRound)) return false
  const index = v.currentIndex
  return new Set(v.problems.map(round => round.id)).size === v.problems.length && v.problems.every((round, i) =>
    round.problem.topic === v.topic && round.problem.difficulty === v.difficulty &&
    (i < index ? round.score !== null : i === index ? round.status !== 'pending' : round.status === 'pending'))
}

const now = () => new Date().toISOString()
function activate(round: Round, ts: string): Round {
  return { ...round, status: 'active', startedAt: ts, messages: [{ role: 'tutor', content: round.problem.opener, ts }] }
}
export function makeSession(problems: Problem[]): Session {
  const pool = [...new Map(problems.map(problem => [problem.id, problem])).values()]
  if (!pool.length) throw new Error('No matching problems')
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[pool[i], pool[j]] = [pool[j], pool[i]]
  }
  const startedAt = now()
  const { topic, topic_name: topicName, difficulty } = pool[0]
  return { id: globalThis.crypto?.randomUUID?.() ?? `${startedAt}-${Math.random()}`, topic, topicName, difficulty, startedAt, currentIndex: 0,
    problems: pool.slice(0, MAX_SESSION_PROBLEMS).map((problem, i) => {
      const round: Round = { id: problem.id, problem, status: 'pending', hintsUsed: 0, progress: 0, studentMessages: 0, messages: [], score: null, startedAt: null, finishedAt: null }
      return i === 0 ? activate(round, startedAt) : round
    }) }
}
export function nextRound(session: Session): Session {
  if (session.problems[session.currentIndex]?.score == null) return session
  const currentIndex = session.currentIndex + 1
  const ts = now()
  return { ...session, currentIndex, problems: session.problems.map((round, i) => i === currentIndex ? activate(round, ts) : round) }
}
export const roundScore = (hints: number, studentMessages: number) => Math.max(0, 100 - 15 * hints - 5 * Math.max(0, studentMessages - 3))
export const skipRound = (round: Round): Round => ({ ...round, pending: undefined, status: 'skipped', score: 0, finishedAt: now() })
export function queueTurn(round: Round, kind: 'student' | 'hint', text = ''): Round {
  if (round.status !== 'active' || round.pending) return round
  if (kind === 'hint') return round.hintsUsed < 3 ? { ...round, pending: 'hint' } : round
  const content = text.trim()
  if (!content || content.length > 500) return round
  return { ...round, pending: 'student', studentMessages: round.studentMessages + 1,
    messages: [...round.messages, { role: 'student', content, ts: now() }] }
}
export function requestFor(round: Round): ChatRequest {
  // ponytail: backend accepts 64 messages; retain full local transcript, send opener plus latest 63.
  const messages = round.messages.length > 64 ? [round.messages[0], ...round.messages.slice(-63)] : round.messages
  return { problem_id: round.id, messages: messages.map(({ role, content }) => ({ role, content })),
    hints_used: round.hintsUsed, hint_requested: round.pending === 'hint' }
}
export function applyReply(round: Round, reply: ChatReply): Round {
  const ts = now()
  return { ...round, pending: undefined, hintsUsed: reply.hints_used, progress: reply.progress,
    ...(isSolutionTicket(reply.solution_ticket) && { solutionTicket: reply.solution_ticket }),
    messages: [...round.messages, { role: 'tutor', content: reply.reply, ts, source: reply.source, flags: reply.flags,
      hint: round.pending === 'hint' && reply.hints_used > round.hintsUsed ? reply.hints_used : undefined }],
    ...(reply.is_correct && { status: 'solved', score: roundScore(reply.hints_used, round.studentMessages), finishedAt: ts }) }
}
export function sessionStats(session: Session) {
  const results = session.problems.filter(round => round.score !== null)
  const elapsed = session.problems.reduce((sum, round) => sum + (round.startedAt
    ? Math.max(0, (round.finishedAt ? Date.parse(round.finishedAt) : Date.now()) - Date.parse(round.startedAt)) : 0), 0)
  const average = results.length ? results.reduce((sum, round) => sum + (round.score ?? 0), 0) / results.length : 0
  return { score: Math.round(average), solved: results.filter(round => round.status === 'solved').length,
    skipped: results.filter(round => round.status === 'skipped').length, hints: session.problems.reduce((sum, round) => sum + round.hintsUsed, 0),
    label: average >= 80 ? 'Got it' as const : average >= 50 ? 'Almost there' as const : 'Needs practice' as const, seconds: Math.floor(elapsed / 1000) }
}

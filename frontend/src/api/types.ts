export const levels = ['Easy', 'Medium', 'Hard'] as const
export type Difficulty = typeof levels[number]
export type Problem = { id: string; topic: string; topic_name: string; difficulty: Difficulty; n_steps: number; problem: string; opener: string }
export type Health = { status: string; model_mode: string; model: string | null; loaded: boolean; error: string | null; problems: number }
export type Message = { role: 'student' | 'tutor'; content: string }
export type ChatRequest = { problem_id: string; messages: Message[]; hints_used: number; hint_requested: boolean }
const attemptStatuses = ['correct', 'incorrect', 'intermediate', 'clarify', 'none'] as const
export type ChatReply = {
  reply: string; is_correct: boolean; progress: number; hints_used: number; source: 'model' | 'template'; flags: string[];
  attempt_status?: typeof attemptStatuses[number]; solution_ticket?: string | null;
}
export type Solution = { answer: string; steps: string[] }
export const isAttemptStatus = (value: unknown): value is typeof attemptStatuses[number] => attemptStatuses.some(status => status === value)
export const isSolutionTicket = (value: unknown): value is string => typeof value === 'string' && !!value.trim()
export type Filters = { topic?: string; difficulty?: Difficulty }
export const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null
export const isCount = (value: unknown): value is number => typeof value === 'number' && Number.isInteger(value) && value >= 0
export const isProgress = (value: unknown): value is number => typeof value === 'number' && value >= 0 && value <= 1
export const isProblem = (value: unknown): value is Problem => isRecord(value) &&
  ['id', 'topic', 'topic_name', 'problem', 'opener'].every(key => typeof value[key] === 'string' && value[key].trim()) &&
  levels.some(level => level === value.difficulty) && isCount(value.n_steps)
export const isMessage = (value: unknown): value is Message => isRecord(value) &&
  (value.role === 'student' || value.role === 'tutor') && typeof value.content === 'string' && !!value.content.trim()
export const isSource = (value: unknown): value is ChatReply['source'] => value === 'model' || value === 'template'
export const isFlags = (value: unknown): value is string[] => Array.isArray(value) && value.every(flag => typeof flag === 'string')

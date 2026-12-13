import { isAttemptStatus, isCount, isFlags, isProblem, isProgress, isRecord, isSolutionTicket, isSource } from './types'
import type { ChatReply, ChatRequest, Filters, Health, Problem, Solution } from './types'

const base = (import.meta.env.VITE_API_URL?.trim() || 'http://localhost:8000').replace(/\/+$/, '')
const mock = import.meta.env.VITE_USE_MOCK === 'true' ? () => import('./mock') : null

export class ApiError extends Error {
  constructor(public status: number) { super(`API request failed (${status})`) }
}

async function request(path: string, body?: ChatRequest | { ticket: string }, timeout = 10_000): Promise<unknown> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeout)
  try {
    const result = await fetch(`${base}${path}`, {
      signal: controller.signal,
      ...(body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    })
    if (!result.ok) throw new ApiError(result.status)
    return await result.json()
  } finally {
    window.clearTimeout(timer)
  }
}

function problemFields({ id, topic, topic_name, difficulty, n_steps, problem, opener }: Problem): Problem {
  return { id, topic, topic_name, difficulty, n_steps, problem, opener }
}

export const api = {
  async health(): Promise<Health> {
    if (mock) return (await mock()).health()
    const data = await request('/health')
    if (!isRecord(data)) throw new Error('Invalid health response')
    const { status, model_mode, model, loaded, error, problems } = data
    if (typeof status !== 'string' || typeof model_mode !== 'string' || (model !== null && typeof model !== 'string') ||
      typeof loaded !== 'boolean' || (error !== null && typeof error !== 'string') || !isCount(problems)) throw new Error('Invalid health response')
    return { status, model_mode, model, loaded, error, problems }
  },
  async problems({ topic, difficulty }: Filters = {}): Promise<{ problems: Problem[]; count: number }> {
    if (mock) return (await mock()).problems({ topic, difficulty })
    const query = new URLSearchParams()
    if (topic) query.set('topic', topic)
    if (difficulty) query.set('difficulty', difficulty)
    const data = await request(query.size ? `/problems?${query}` : '/problems')
    if (!isRecord(data) || !Array.isArray(data.problems) || !data.problems.every(isProblem) || !isCount(data.count)) throw new Error('Invalid problem list')
    return { problems: data.problems.map(problemFields), count: data.count }
  },
  async problem(id: string): Promise<Problem> {
    if (mock) return (await mock()).problem(id)
    const data = await request(`/problems/${encodeURIComponent(id)}`)
    if (!isProblem(data) || data.id !== id) throw new Error('Invalid problem')
    return problemFields(data)
  },
  async chat(input: ChatRequest): Promise<ChatReply> {
    if (mock) return (await mock()).chat(input)
    const data = await request('/chat', input, 60_000)
    if (!isRecord(data)) throw new Error('Invalid tutor response')
    const { reply, is_correct, progress, hints_used, source, flags, attempt_status, solution_ticket } = data
    if (typeof reply !== 'string' || !reply.trim() || typeof is_correct !== 'boolean' || !isProgress(progress) ||
      !isCount(hints_used) || hints_used > 3 || !isSource(source) || !isFlags(flags)) throw new Error('Invalid tutor response')
    return { reply, is_correct, progress, hints_used, source, flags,
      attempt_status: isAttemptStatus(attempt_status) ? attempt_status : undefined,
      solution_ticket: isSolutionTicket(solution_ticket) ? solution_ticket : null }
  },
  async solution(id: string, ticket: string): Promise<Solution> {
    if (mock) return (await mock()).solution(id, ticket)
    const data = await request(`/problems/${encodeURIComponent(id)}/solution`, { ticket })
    if (!isRecord(data) || typeof data.answer !== 'string' || !data.answer.trim() || !Array.isArray(data.steps) ||
      !data.steps.every(step => typeof step === 'string' && !!step.trim())) throw new Error('Invalid solution response')
    return { answer: data.answer, steps: data.steps }
  },
}

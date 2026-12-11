/*
 * API client.
 *
 * Tugas file ini:
 * 1. Memanggil backend (fetch + timeout).
 * 2. MENORMALKAN respons. Kontrak di PRD_Frontend dan kode backend saat ini
 *    berbeda (nama field, bentuk progress, nama role). Semua perbedaan itu
 *    diselesaikan di sini supaya halaman cukup memakai tipe di types.ts.
 * 3. Memilih mock atau backend asli lewat VITE_USE_MOCK.
 */
import { CHAT_TIMEOUT_MS, DEFAULT_OPENER } from '../lib/config'
import { TOPIC_META } from '../lib/topics'
import { mockApi } from './mock'
import {
  ApiError,
  type Api,
  type ChatRequest,
  type ChatResult,
  type Difficulty,
  type Health,
  type Problem,
} from './types'

const BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const ROLE_STYLE: 'backend' | 'prd' = import.meta.env.VITE_ROLE_STYLE === 'prd' ? 'prd' : 'backend'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Json = Record<string, any>

async function request(
  path: string,
  opts: { method?: string; body?: unknown; signal?: AbortSignal; timeoutMs?: number } = {},
): Promise<unknown> {
  const ctrl = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    ctrl.abort()
  }, opts.timeoutMs ?? 15_000)
  const onOuterAbort = () => ctrl.abort()
  opts.signal?.addEventListener('abort', onOuterAbort)

  try {
    const res = await fetch(BASE_URL + path, {
      method: opts.method ?? 'GET',
      headers: opts.body ? { 'Content-Type': 'application/json' } : undefined,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      signal: ctrl.signal,
    })
    if (!res.ok) {
      let detail = res.statusText
      try {
        const data = (await res.json()) as Json
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail ?? data)
      } catch {
        /* body bukan JSON */
      }
      throw new ApiError('http', res.status, detail || `HTTP ${res.status}`)
    }
    return await res.json()
  } catch (err) {
    if (err instanceof ApiError) throw err
    if (timedOut) throw new ApiError('timeout', 0, 'Request timed out')
    if (opts.signal?.aborted) throw new ApiError('aborted', 0, 'Request aborted')
    throw new ApiError('network', 0, 'Network error')
  } finally {
    clearTimeout(timer)
    opts.signal?.removeEventListener('abort', onOuterAbort)
  }
}

/* ---------- Normalisasi ---------- */

function slugify(s: string): string {
  return s.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '')
}

function topicIdFromName(name: string): string {
  const known = Object.entries(TOPIC_META).find(([, m]) => m.name.toLowerCase() === name.toLowerCase())
  return known ? known[0] : slugify(name)
}

function toDifficulty(v: unknown): Difficulty {
  const s = String(v ?? '').toLowerCase()
  if (s === 'medium') return 'Medium'
  if (s === 'hard') return 'Hard'
  return 'Easy'
}

export function normalizeHealth(d: Json): Health {
  // PRD: { status, model_mode, model, loaded, error, problems }
  // Backend saat ini: { status: "healthy", model_name, inference_mode, adapter_loaded }
  const mode = String(d.model_mode ?? d.inference_mode ?? 'unknown')
  const loaded =
    typeof d.loaded === 'boolean'
      ? d.loaded
      : !['template-fallback', 'uninitialized', 'unknown'].includes(mode)
  return {
    ok: true,
    loaded,
    mode,
    model: String(d.model ?? d.model_name ?? 'Unknown model'),
    error: d.error ? String(d.error) : null,
    problems: typeof d.problems === 'number' ? d.problems : null,
  }
}

export function normalizeProblem(d: Json): Problem {
  const topicName = String(d.topic_name ?? d.topicName ?? 'Word Problems')
  return {
    id: String(d.id),
    // Backend saat ini tidak mengirim `topic`; cocokkan nama ke id yang dikenal (everyday, money, ...).
    topic: String(d.topic ?? topicIdFromName(topicName)),
    topicName,
    difficulty: toDifficulty(d.difficulty),
    nSteps: Number(d.n_steps ?? d.nSteps ?? 0),
    problem: String(d.problem ?? ''),
    // Backend belum mengirim opener → pakai kalimat pembuka standar.
    opener: String(d.opener ?? DEFAULT_OPENER),
  }
}

export function normalizeChat(d: Json, req: ChatRequest): ChatResult {
  // PRD: progress angka 0–1. Backend saat ini: "in_progress" | "correct" | "incorrect".
  let progress: number | null = null
  if (typeof d.progress === 'number') progress = Math.max(0, Math.min(1, d.progress))
  else if (d.progress === 'correct') progress = 1

  const isCorrect = d.is_correct === true || d.progress === 'correct'
  const hintsUsed = typeof d.hints_used === 'number' ? d.hints_used : req.hintsUsed

  return {
    reply: String(d.reply ?? ''),
    isCorrect,
    progress: isCorrect ? 1 : progress,
    hintsUsed,
    source: typeof d.source === 'string' ? d.source : undefined,
    flags: Array.isArray(d.flags) ? d.flags.map(String) : undefined,
  }
}

function toWireMessages(req: ChatRequest) {
  if (ROLE_STYLE === 'prd') return req.messages
  // Backend saat ini memakai role "user" (siswa) dan "assistant" (tutor).
  return req.messages.map((m) => ({
    role: m.role === 'student' ? 'user' : 'assistant',
    content: m.content,
  }))
}

/* ---------- API asli ---------- */

const realApi: Api = {
  async health(signal) {
    const d = (await request('/health', { signal, timeoutMs: 8_000 })) as Json
    return normalizeHealth(d)
  },
  async problems(signal) {
    const d = (await request('/problems', { signal })) as Json | Json[]
    const list = Array.isArray(d) ? d : ((d.problems as Json[]) ?? [])
    return list.map(normalizeProblem)
  },
  async problem(id, signal) {
    const d = (await request(`/problems/${encodeURIComponent(id)}`, { signal })) as Json
    return normalizeProblem(d)
  },
  async chat(req, signal) {
    const d = (await request('/chat', {
      method: 'POST',
      signal,
      timeoutMs: CHAT_TIMEOUT_MS,
      body: {
        problem_id: req.problemId,
        messages: toWireMessages(req),
        hints_used: req.hintsUsed,
        hint_requested: req.hintRequested,
      },
    })) as Json
    return normalizeChat(d, req)
  },
}

export const api: Api = USE_MOCK ? mockApi : realApi

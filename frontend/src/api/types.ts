// Tipe data yang dipakai UI. Semua respons backend diubah ke bentuk ini
// di client.ts, jadi halaman tidak perlu tahu bentuk JSON aslinya.

export type Difficulty = 'Easy' | 'Medium' | 'Hard'
export const DIFFICULTIES: Difficulty[] = ['Easy', 'Medium', 'Hard']

export interface Health {
  /** Server merespons /health */
  ok: boolean
  /** Model AI siap dipakai untuk /chat */
  loaded: boolean
  /** fine-tuned | base | template-fallback | hf | ... */
  mode: string
  model: string
  error: string | null
  problems: number | null
}

export interface Problem {
  id: string
  topic: string
  topicName: string
  difficulty: Difficulty
  nSteps: number
  problem: string
  opener: string
}

export type Role = 'tutor' | 'student'

export interface ApiMessage {
  role: Role
  content: string
}

export interface ChatRequest {
  problemId: string
  messages: ApiMessage[]
  hintsUsed: number
  hintRequested: boolean
}

export interface ChatResult {
  reply: string
  isCorrect: boolean
  /** 0–1, atau null bila backend tidak memberi angka (pertahankan nilai lama) */
  progress: number | null
  hintsUsed: number
  source?: string
  flags?: string[]
}

export type ApiErrorKind = 'http' | 'network' | 'timeout' | 'aborted'

export class ApiError extends Error {
  status: number
  kind: ApiErrorKind
  constructor(kind: ApiErrorKind, status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

export interface Api {
  health(signal?: AbortSignal): Promise<Health>
  problems(signal?: AbortSignal): Promise<Problem[]>
  problem(id: string, signal?: AbortSignal): Promise<Problem>
  chat(req: ChatRequest, signal?: AbortSignal): Promise<ChatResult>
}

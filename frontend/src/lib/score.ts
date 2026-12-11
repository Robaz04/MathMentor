// Skor dan label (PRD_Frontend bagian 7).
// Catatan: PRD.md memakai rumus & label berbeda. Kalau tim memilih versi PRD.md,
// cukup ubah dua fungsi di bawah.
import type { SessionProblem } from '../state/types'

/** solved → max(0, 100 − 15×hint − 5×max(0, pesanSiswa − 3)); skipped → 0; lainnya → null */
export function problemScore(p: Pick<SessionProblem, 'status' | 'hintsUsed' | 'studentMessages'>): number | null {
  if (p.status === 'skipped') return 0
  if (p.status !== 'solved') return null
  return Math.max(0, 100 - 15 * p.hintsUsed - 5 * Math.max(0, p.studentMessages - 3))
}

/** Rata-rata skor soal yang sudah selesai (solved/skipped). null bila belum ada. */
export function sessionScore(problems: SessionProblem[]): number | null {
  const scores = problems.map((p) => p.score).filter((s): s is number => typeof s === 'number')
  if (scores.length === 0) return null
  return Math.round(scores.reduce((a, b) => a + b, 0) / scores.length)
}

export interface ScoreLabel {
  label: string
  tip: string
  tone: 'success' | 'warning' | 'danger'
}

export function scoreLabel(score: number): ScoreLabel {
  if (score >= 80)
    return { label: 'Got it', tone: 'success', tip: 'Great reasoning! Try a harder level to stretch yourself.' }
  if (score >= 50)
    return { label: 'Almost there', tone: 'warning', tip: 'You are close. Try writing each step before giving the answer.' }
  return { label: 'Needs practice', tone: 'danger', tip: 'Take it slowly — read the problem twice and use hints one at a time.' }
}

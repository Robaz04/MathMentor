import type { Difficulty, Problem } from '../api/types'
import { PROBLEMS_PER_SESSION } from './config'
import { shuffle } from './format'

// Info tampilan per topik. Topik dari backend yang tidak ada di sini tetap tampil
// dengan ikon & deskripsi default. Topik di sini yang tidak punya soal tampil "Coming soon".
export const TOPIC_META: Record<string, { icon: string; description: string; name: string }> = {
  everyday: { icon: '🧮', name: 'Everyday Math', description: 'Time, distance, and everyday situations.' },
  money: { icon: '💰', name: 'Money & Shopping', description: 'Prices, earnings, and making change.' },
  fractions: { icon: '➗', name: 'Fractions & Percents', description: 'Parts of a whole, discounts, and percentages.' },
}

export const LEVEL_HELP: Record<string, string> = {
  Easy: '1–3 steps',
  Medium: '4–5 steps',
  Hard: '6+ steps',
}

export interface TopicGroup {
  topic: string
  topicName: string
  icon: string
  description: string
  counts: Record<Difficulty, number>
  total: number
}

export function groupTopics(problems: Problem[]): TopicGroup[] {
  const map = new Map<string, TopicGroup>()
  const ensure = (topic: string, name?: string) => {
    let g = map.get(topic)
    if (!g) {
      const meta = TOPIC_META[topic]
      g = {
        topic,
        topicName: name ?? meta?.name ?? topic,
        icon: meta?.icon ?? '📘',
        description: meta?.description ?? 'Arithmetic word problems.',
        counts: { Easy: 0, Medium: 0, Hard: 0 },
        total: 0,
      }
      map.set(topic, g)
    }
    return g
  }
  Object.keys(TOPIC_META).forEach((t) => ensure(t))
  for (const p of problems) {
    const g = ensure(p.topic, p.topicName)
    g.topicName = p.topicName
    g.counts[p.difficulty]++
    g.total++
  }
  return [...map.values()].sort((a, b) => Number(b.total > 0) - Number(a.total > 0))
}

/** Ambil soal cocok, acak, maksimal PROBLEMS_PER_SESSION (PRD 7 "Pembuatan sesi"). */
export function pickProblems(all: Problem[], topic: string, difficulty: Difficulty): Problem[] {
  return shuffle(all.filter((p) => p.topic === topic && p.difficulty === difficulty)).slice(0, PROBLEMS_PER_SESSION)
}


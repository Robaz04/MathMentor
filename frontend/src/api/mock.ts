import { ApiError } from './client'
import type { ChatReply, ChatRequest, Difficulty, Filters, Health, Problem, Solution } from './types'

const opener = 'Read the problem, then tell me how you would start. What do you notice?'
const fixtures = [
  ['money', 'Money & Shopping', 'Easy', 2, 'Mia has $30. She buys three notebooks at $4 each. How much money is left?', 18, ['The notebooks cost 3 × $4 = $12.', 'Subtract the cost: $30 − $12 = $18.']],
  ['money', 'Money & Shopping', 'Medium', 4, 'Leo earns $9 an hour. He works four hours on Saturday and three on Sunday, then spends $12 and $8. How much does he have left?', 43, ['Leo works 4 + 3 = 7 hours.', 'He earns 7 × $9 = $63.', 'He spends $12 + $8 = $20.', 'Subtract spending: $63 − $20 = $43.']],
  ['money', 'Money & Shopping', 'Hard', 6, 'A club earns $8 on each of 20 tickets and $5 on each of 10 tickets. It spends $38 on supplies and $16 on posters, saves half the remaining money, then splits the rest among four teams. How many dollars does each team get?', 19.5, ['The first tickets earn 20 × $8 = $160.', 'The other tickets earn 10 × $5 = $50.', 'Total earnings are $160 + $50 = $210.', 'Subtract both expenses: $210 − $38 − $16 = $156.', 'After saving half, $156 ÷ 2 = $78 remains to split.', 'Each team gets $78 ÷ 4 = $19.50.']],
  ['time', 'Time & Schedules', 'Easy', 2, 'A movie begins at 2:15 p.m. and takes 80 minutes. How many minutes after 3 p.m. does it end?', 35, ['From 2:15 p.m. to 3 p.m. is 45 minutes.', 'The movie ends 80 − 45 = 35 minutes after 3 p.m.']],
  ['time', 'Time & Schedules', 'Medium', 4, 'A class has a 90-minute block. It uses 12 minutes for announcements, two 8-minute breaks, and half of the remaining time for quiet reading. How many minutes are left?', 31, ['The breaks use 2 × 8 = 16 minutes.', 'After announcements and breaks, 90 − 12 − 16 = 62 minutes remain.', 'Reading uses 62 ÷ 2 = 31 minutes.', 'That leaves 62 − 31 = 31 minutes.']],
  ['fractions', 'Fractions', 'Easy', 2, 'There are 32 oranges. Maya gives away one quarter, then eats three. How many oranges are left?', 21, ['One quarter of 32 is 32 ÷ 4 = 8 oranges.', 'After giving away 8 and eating 3, 32 − 8 − 3 = 21 remain.']],
  ['money', 'Money & Shopping', 'Easy', 3, 'Noah earns $6 on each of four chores, adds $10 in savings, then buys a $7 game. How much money is left?', 27, ['Noah earns 4 × $6 = $24.', 'With savings, he has $24 + $10 = $34.', 'After buying the game, $34 − $7 = $27 remains.']],
] satisfies [string, string, Difficulty, number, string, number, string[]][]
const catalog = fixtures.map(([topic, topic_name, difficulty, n_steps, problem], index): Problem =>
  ({ id: `mock-practice-${index + 1}`, topic, topic_name, difficulty, n_steps, problem, opener }))
const prompts = ['What quantity are you trying to find?', 'How do the numbers you picked relate to each other?', 'Can you explain your reasoning and check that it fits the question?']
const hints = ['Look at what the last sentence asks you to find.', 'List the quantities you know. Which ones change the total?', 'Work out one part at a time, then check whether your result makes sense.']

async function delay(ms: number, chaos = true) {
  await new Promise(resolve => window.setTimeout(resolve, ms))
  if (chaos && new URLSearchParams(window.location.search).get('chaos') === '1' && Math.random() < 0.2) throw new ApiError(503)
}

export async function health(): Promise<Health> {
  return { status: 'ok', model_mode: 'mock', model: 'Practice simulator', loaded: true, error: null, problems: catalog.length }
}

export async function problems({ topic, difficulty }: Filters) {
  await delay(300)
  const problems = catalog.filter(item => (!topic || item.topic === topic) && (!difficulty || item.difficulty === difficulty))
  return { problems, count: problems.length }
}

export async function problem(id: string) {
  const item = catalog.find(item => item.id === id)
  if (!item) throw new ApiError(404)
  return item
}

// ponytail: deterministic mock-only ticket survives refresh; real access is checked by the API.
const ticketFor = (id: string) => `mock-solution:${id}`

export async function solution(id: string, ticket: string): Promise<Solution> {
  if (ticket !== ticketFor(id)) throw new ApiError(403)
  await delay(300)
  const [, , , , , answer, steps] = fixtures[catalog.indexOf(await problem(id))]
  return { answer: String(answer), steps }
}

export async function chat(input: ChatRequest): Promise<ChatReply> {
  await delay(800 + Math.random() * 700)
  const item = await problem(input.problem_id)
  const students = input.messages.filter(message => message.role === 'student')
  const latest = input.messages.at(-1)
  const text = !input.hint_requested && latest?.role === 'student' ? latest.content.trim() : ''
  const candidate = /^(?:i think\s+)?(?:(?:my |the )?answer is\s+)?\$?(-?\d+(?:\.\d+)?)\s*(?:dollars?|minutes?|oranges?)?[.!]?$/i.exec(text)
  const correct = candidate !== null && Number(candidate[1]) === fixtures[catalog.indexOf(item)][5]
  const hint = input.hint_requested && input.hints_used < 3
  return {
    reply: correct ? 'Nice work! Your answer fits the problem.' : candidate ? 'That answer does not fit yet. What would you check?' : hint ? hints[input.hints_used] : prompts[Math.max(0, students.length - 1) % prompts.length],
    is_correct: correct,
    progress: correct ? 1 : Math.min(0.85, students.length / 6),
    hints_used: input.hints_used + Number(hint),
    source: 'template', flags: [],
    attempt_status: correct ? 'correct' : candidate ? 'incorrect' : text.includes('?') ? 'clarify' : /\d/.test(text) ? 'intermediate' : 'none',
    solution_ticket: candidate ? ticketFor(item.id) : null,
  }
}

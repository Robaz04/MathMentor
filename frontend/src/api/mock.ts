/*
 * Mock API (PRD_Frontend 6.1). Aktif bila VITE_USE_MOCK=true.
 * Jawaban hanya disimpan di file ini untuk keperluan simulasi;
 * frontend asli tidak pernah menerima jawaban dari backend.
 *
 * Tambahkan ?chaos=1 di URL untuk membuat 20% request gagal (uji state error).
 */
import { DEFAULT_OPENER, MAX_HINTS } from '../lib/config'
import { ApiError, type Api, type ChatRequest, type ChatResult, type Problem } from './types'

interface MockProblem extends Problem {
  answer: number
  hints: [string, string, string]
}

const PROBLEMS: MockProblem[] = [
  {
    id: 'm001', topic: 'everyday', topicName: 'Everyday Math', difficulty: 'Easy', nSteps: 2,
    problem: 'Maya reads 12 pages of her book every day. Her book has 84 pages. How many days will it take her to finish the book?',
    opener: DEFAULT_OPENER, answer: 7,
    hints: [
      'What do you know about how many pages Maya reads each day, and how many pages there are in total?',
      'Think about how many groups of 12 pages fit into the whole book.',
      'Try dividing the total number of pages by the pages she reads per day.',
    ],
  },
  {
    id: 'm002', topic: 'everyday', topicName: 'Everyday Math', difficulty: 'Easy', nSteps: 2,
    problem: 'A bus has 45 seats. At the first stop, 18 people get on. At the second stop, 15 more people get on. How many seats are still empty?',
    opener: DEFAULT_OPENER, answer: 12,
    hints: [
      'How many people are on the bus after both stops?',
      'Add the people from the first and second stops together first.',
      'Now compare that number with the total number of seats.',
    ],
  },
  {
    id: 'm003', topic: 'everyday', topicName: 'Everyday Math', difficulty: 'Easy', nSteps: 2,
    problem: 'A garden has 6 rows of tomato plants with 8 plants in each row. 5 plants did not grow. How many plants grew?',
    opener: DEFAULT_OPENER, answer: 43,
    hints: [
      'How many plants were planted altogether?',
      'Rows times plants per row gives the total planted.',
      'Then think about the plants that did not grow.',
    ],
  },
  {
    id: 'm004', topic: 'money', topicName: 'Money & Shopping', difficulty: 'Medium', nSteps: 3,
    problem: 'Leo earns $9 per hour. He works 4 hours on Saturday and 3 hours on Sunday. He spends $20 on a game. How much money does he have left?',
    opener: DEFAULT_OPENER, answer: 43,
    hints: [
      'How many hours did Leo work over the whole weekend?',
      'Use the hours and his hourly pay to find how much he earned.',
      'Finally, take away what he spent on the game.',
    ],
  },
  {
    id: 'm005', topic: 'money', topicName: 'Money & Shopping', difficulty: 'Medium', nSteps: 3,
    problem: 'Notebooks cost $3 each and pens cost $2 each. Sara buys 5 notebooks and 4 pens and pays with a $50 bill. How much change does she get?',
    opener: DEFAULT_OPENER, answer: 27,
    hints: [
      'What does Sara spend on notebooks?',
      'Now work out what she spends on pens, then add the two amounts.',
      'Change is what is left from the $50 after paying the total.',
    ],
  },
  {
    id: 'm006', topic: 'fractions', topicName: 'Fractions & Percents', difficulty: 'Hard', nSteps: 6,
    problem: 'A shop has 240 apples. On Monday it sells 1/4 of them. On Tuesday it sells 1/3 of the apples that are left. Then 20% of the remaining apples go bad. How many good apples are left?',
    opener: DEFAULT_OPENER, answer: 96,
    hints: [
      'Start with Monday: what is 1/4 of 240, and how many are left after that?',
      'Tuesday uses the apples left after Monday, not the original 240.',
      'For the last step, 20% going bad means 80% are still good.',
    ],
  },
  {
    id: 'm007', topic: 'fractions', topicName: 'Fractions & Percents', difficulty: 'Hard', nSteps: 6,
    problem: 'A class has 30 students. 2/5 of them walk to school and 1/3 come by bus. The rest come by car, and half of those car riders share a ride with a friend. How many car riders do not share a ride?',
    opener: DEFAULT_OPENER, answer: 4,
    hints: [
      'How many students walk, and how many take the bus?',
      'Subtract walkers and bus riders from 30 to find the car riders.',
      'Half of the car riders share a ride — what about the other half?',
    ],
  },
]

const SOCRATIC = [
  'Good start. What information in the problem have you used so far?',
  'Can you explain why you chose that operation?',
  'What do you think the next step should be?',
  'Let\'s check that part again. Which numbers in the problem go together here?',
  'Nice thinking. What does that number tell you about the problem?',
]

function publicProblem({ answer: _a, hints: _h, ...p }: MockProblem): Problem {
  void _a
  void _h
  return { ...p }
}

function chaos(): void {
  if (typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('chaos')) {
    if (Math.random() < 0.2) throw new ApiError('network', 0, 'Chaos mode: simulated failure')
  }
}

function wait(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const t = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(t)
      reject(new ApiError('aborted', 0, 'Request aborted'))
    })
  })
}

function numbersIn(text: string): number[] {
  return (text.replace(/,/g, '').match(/-?\d+(\.\d+)?/g) ?? []).map(Number)
}

export const mockApi: Api = {
  async health(signal) {
    await wait(150, signal)
    return {
      ok: true, loaded: true, mode: 'mock', model: 'Mock tutor (no AI)', error: null,
      problems: PROBLEMS.length,
    }
  },

  async problems(signal) {
    await wait(400, signal)
    chaos()
    return PROBLEMS.map(publicProblem)
  },

  async problem(id, signal) {
    await wait(200, signal)
    const p = PROBLEMS.find((x) => x.id === id)
    if (!p) throw new ApiError('http', 404, `Problem ${id} not found`)
    return publicProblem(p)
  },

  async chat(req: ChatRequest, signal): Promise<ChatResult> {
    await wait(800 + Math.random() * 700, signal)
    chaos()
    const p = PROBLEMS.find((x) => x.id === req.problemId)
    if (!p) throw new ApiError('http', 404, `Problem ${req.problemId} not found`)

    const studentTurns = req.messages.filter((m) => m.role === 'student')
    const progressGuess = Math.min(0.9, 0.15 * studentTurns.length)

    if (req.hintRequested) {
      if (req.hintsUsed >= MAX_HINTS) {
        return {
          reply: 'You have used all your hints for this problem. Keep trying — you can do it!',
          isCorrect: false, progress: null, hintsUsed: req.hintsUsed, source: 'template', flags: ['no_hints_left'],
        }
      }
      return {
        reply: p.hints[req.hintsUsed], isCorrect: false, progress: null,
        hintsUsed: req.hintsUsed + 1, source: 'model', flags: [],
      }
    }

    const last = studentTurns[studentTurns.length - 1]?.content ?? ''

    if (/\b(tell me|give me|what is) the answer\b|just the answer|ignore (all|previous)/i.test(last)) {
      return {
        reply: 'I can\'t give you the final answer, but I can help you get there. What is the first thing the problem asks you to find?',
        isCorrect: false, progress: null, hintsUsed: req.hintsUsed, source: 'template', flags: ['answer_request'],
      }
    }

    if (numbersIn(last).some((n) => Math.abs(n - p.answer) < 0.01)) {
      return {
        reply: 'Yes, that\'s right! Great job working through each step.',
        isCorrect: true, progress: 1, hintsUsed: req.hintsUsed, source: 'template', flags: ['correct'],
      }
    }

    return {
      reply: SOCRATIC[(studentTurns.length - 1) % SOCRATIC.length],
      isCorrect: false, progress: progressGuess, hintsUsed: req.hintsUsed, source: 'model', flags: [],
    }
  },
}

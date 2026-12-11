// Panel soal: teks soal, bar progress, tombol hint, tombol skip (PRD 9.4).
import { MAX_HINTS } from '../../lib/config'
import type { SessionProblem } from '../../state/types'
import { Button } from '../Button'
import { ProgressBar } from '../ui'

interface Props {
  problem: SessionProblem
  topicName: string
  busy: boolean
  hintLoading: boolean
  onHint: () => void
  onSkip: () => void
}

export function ProblemPanel({ problem, topicName, busy, hintLoading, onHint, onSkip }: Props) {
  const hintsLeft = Math.max(0, MAX_HINTS - problem.hintsUsed)
  const finished = problem.status !== 'active'

  return (
    <div className="flex flex-col gap-5">
      <section aria-labelledby="problem-heading">
        <p className="text-small text-ink-2">{topicName}</p>
        <h2 id="problem-heading" className="sr-only">
          Problem
        </h2>
        <p className="mt-2 text-body leading-7 tabular-nums">{problem.text}</p>
      </section>

      <div>
        <div className="mb-2 flex items-center justify-between text-small">
          <span className="font-medium">Progress</span>
          {problem.status === 'solved' && <span className="text-success">Solved ✓</span>}
          {problem.status === 'skipped' && <span className="text-ink-2">Skipped</span>}
        </div>
        <ProgressBar value={problem.progress} />
      </div>

      {!finished && (
        <div className="flex flex-col gap-2">
          <Button
            variant="secondary"
            onClick={onHint}
            disabled={busy || hintsLeft === 0}
            loading={hintLoading}
            icon={<span aria-hidden="true" className="text-accent">💡</span>}
            className="w-full justify-between"
          >
            <span className="flex-1 text-left">Get a hint</span>
            <span className="text-small text-ink-2">Hints left: {hintsLeft}</span>
          </Button>
          {hintsLeft === 0 && <p className="text-small text-ink-2">No hints left. Keep trying or skip.</p>}
          <button
            type="button"
            onClick={onSkip}
            disabled={busy}
            className="min-h-11 self-start rounded-lg px-1 text-small text-ink-2 underline underline-offset-4 hover:text-ink disabled:opacity-50"
          >
            Skip problem
          </button>
        </div>
      )}
    </div>
  )
}

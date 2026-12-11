// "/about" — panduan, FAQ, status server, reset data (PRD 9.6)
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '../components/Button'
import { ConfirmModal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { Accordion, Card } from '../components/ui'
import { useHealth } from '../state/health'
import { useSession } from '../state/session'

const HOW = [
  'Pick a topic and a level.',
  'Read the problem, then tell the tutor how you would start.',
  'Answer the tutor’s questions. Use “Get a hint” if you are stuck (3 per problem).',
  'When you give the right answer, move on to the next problem and see your summary at the end.',
]

const FAQ = [
  {
    q: 'Why doesn’t the tutor just give me the answer?',
    a: 'Because you learn more by working it out. The tutor asks questions that point you to the next step, so the thinking — and the answer — are yours.',
  },
  {
    q: 'How is my score calculated?',
    a: 'Each solved problem starts at 100. Each hint takes off 15 points, and each message after your third one takes off 5. Skipped problems score 0. Your session score is the average.',
  },
  {
    q: 'What do the three hints do?',
    a: 'Hint 1 helps you understand what the problem is asking. Hint 2 points to the next step. Hint 3 gets more specific — but it never tells you the final answer.',
  },
  {
    q: 'Is my data saved somewhere?',
    a: 'Only on this device, in your browser. There are no accounts. Use the reset button below to remove everything.',
  },
]

function StatusPanel() {
  const { status, health, refresh } = useHealth()
  const [checking, setChecking] = useState(false)

  const view = {
    checking: { dot: 'bg-muted', title: 'Checking…', text: 'Contacting the tutor server.' },
    online: { dot: 'bg-success', title: 'Connected', text: `Model: ${health?.model ?? '—'} (${health?.mode ?? '—'})` },
    'not-loaded': {
      dot: 'bg-warning',
      title: 'Server is up but the model is not loaded',
      text: health?.error ? health.error.slice(0, 160) : `Mode: ${health?.mode ?? 'unknown'}`,
    },
    offline: { dot: 'bg-danger', title: 'Not connected', text: 'Start the backend server, then check again.' },
  }[status]

  return (
    <Card className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
      <div className="flex flex-1 items-start gap-3">
        <span className={`mt-2 h-3 w-3 shrink-0 rounded-full ${view.dot}`} aria-hidden="true" />
        <div>
          <p className="font-semibold">{view.title}</p>
          <p className="text-small break-words text-ink-2">{view.text}</p>
        </div>
      </div>
      <Button
        variant="secondary"
        loading={checking}
        onClick={async () => {
          setChecking(true)
          await refresh()
          setChecking(false)
        }}
      >
        Check again
      </Button>
    </Card>
  )
}

export default function About() {
  const { resetAll } = useSession()
  const navigate = useNavigate()
  const toast = useToast()
  const [confirmReset, setConfirmReset] = useState(false)

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8 px-4 py-8">
      <header>
        <h1 className="text-h1 font-semibold">How MathMentor works</h1>
        <p className="mt-2 text-ink-2">
          MathMentor is a Socratic tutor: instead of giving answers, it asks questions that help you find the next step yourself.
        </p>
      </header>

      <section aria-labelledby="how">
        <h2 id="how" className="text-h2 font-semibold">
          How to use it
        </h2>
        <ol className="mt-3 flex flex-col gap-2">
          {HOW.map((step, i) => (
            <li key={step} className="flex gap-3">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-elevated text-small font-semibold text-accent">
                {i + 1}
              </span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
        <p className="mt-4 rounded-xl border border-line bg-surface p-4">
          💡 <strong>Tip:</strong> Write your steps, not just the answer. The tutor can help more when it sees your thinking.
        </p>
      </section>

      <section aria-labelledby="faq" className="flex flex-col gap-3">
        <h2 id="faq" className="text-h2 font-semibold">
          Questions
        </h2>
        {FAQ.map((f) => (
          <Accordion key={f.q} header={<span className="font-medium">{f.q}</span>}>
            <p className="text-ink-2">{f.a}</p>
          </Accordion>
        ))}
      </section>

      <section aria-labelledby="status" className="flex flex-col gap-3">
        <h2 id="status" className="text-h2 font-semibold">
          Server status
        </h2>
        <StatusPanel />
        <p className="text-small text-ink-2">
          ⚠️ The tutor is an AI and can make mistakes. If something looks wrong, ask your teacher.
        </p>
      </section>

      <section aria-labelledby="data" className="flex flex-col gap-3">
        <h2 id="data" className="text-h2 font-semibold">
          Your data
        </h2>
        <p className="text-ink-2">Your name and progress are stored only in this browser.</p>
        <div>
          <Button variant="danger" onClick={() => setConfirmReset(true)}>
            Reset my name &amp; progress
          </Button>
        </div>
      </section>

      <ConfirmModal
        open={confirmReset}
        title="Reset everything?"
        message="This removes your name and any session in progress from this device. This can't be undone."
        confirmLabel="Reset"
        danger
        onCancel={() => setConfirmReset(false)}
        onConfirm={() => {
          setConfirmReset(false)
          resetAll()
          toast('Your data was reset')
          navigate('/')
        }}
      />
    </div>
  )
}

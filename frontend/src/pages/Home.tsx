// "/" — Landing + nama (PRD 9.2)
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '../components/Button'
import { NicknameForm } from '../components/NicknameForm'
import { useToast } from '../components/Toast'
import { Card, ErrorBanner } from '../components/ui'
import { avatarEmoji } from '../lib/avatars'
import { useHealth } from '../state/health'
import { useSession } from '../state/session'
import { isActive } from '../state/types'

const STEPS = [
  { icon: '📚', title: 'Pick a topic', text: 'Choose what to practice and how hard it should be.' },
  { icon: '💬', title: 'Chat with your tutor', text: 'Explain your thinking. Your tutor asks questions and gives hints.' },
  { icon: '📈', title: 'See your progress', text: 'Get a summary of how the session went.' },
]

export default function Home() {
  const { user, session, saveUser } = useSession()
  const { status, refresh } = useHealth()
  const navigate = useNavigate()
  const toast = useToast()
  const [changing, setChanging] = useState(false)

  const showForm = !user || changing

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-10 px-4 py-8 sm:py-12">
      {status === 'offline' && (
        <ErrorBanner title="The tutor is offline." onRetry={() => void refresh()} retryLabel="Check again">
          Start the server and try again.
        </ErrorBanner>
      )}

      <div className="grid items-start gap-8 lg:grid-cols-[1.1fr_1fr]">
        <section>
          <h1 className="text-h1 font-semibold sm:text-[36px] sm:leading-[44px]">
            Your math coach that helps you <span className="text-accent">think</span>, not just gives answers.
          </h1>
          <p className="mt-4 text-ink-2">
            Solve word problems step by step. MathMentor asks you questions and gives hints — the answer is yours to find.
          </p>
        </section>

        <Card className="p-5 sm:p-6">
          {showForm ? (
            <>
              <NicknameForm
                initial={changing ? user : null}
                submitLabel={changing ? 'Save' : 'Start'}
                onCancel={changing ? () => setChanging(false) : undefined}
                onSubmit={(u) => {
                  saveUser(u)
                  setChanging(false)
                  toast('Name saved')
                  if (!changing) navigate('/topics')
                }}
              />
              <p className="mt-4 text-small text-ink-2">🔒 Your name stays on this device.</p>
            </>
          ) : (
            <div className="flex flex-col gap-5">
              <div className="flex items-center gap-3">
                <span aria-hidden="true" className="flex h-12 w-12 items-center justify-center rounded-full bg-elevated text-2xl">
                  {avatarEmoji(user!.avatar)}
                </span>
                <h2 className="text-h2 font-semibold">Welcome back, {user!.name}!</h2>
              </div>
              {isActive(session) && (
                <p className="text-ink-2">
                  You have a session in progress: {session!.topicName} · {session!.difficulty}.
                </p>
              )}
              <Button onClick={() => navigate(isActive(session) ? '/learn' : '/topics')}>Continue</Button>
              <button
                type="button"
                onClick={() => setChanging(true)}
                className="min-h-11 self-start rounded-lg text-small text-ink-2 underline underline-offset-4 hover:text-ink"
              >
                Not you? Change name
              </button>
            </div>
          )}
        </Card>
      </div>

      <section aria-labelledby="how-heading">
        <h2 id="how-heading" className="text-h2 font-semibold">
          How it works
        </h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <Card className="h-full p-5">
                <span aria-hidden="true" className="text-2xl">
                  {s.icon}
                </span>
                <h3 className="mt-2 text-h3 font-semibold">
                  {i + 1}. {s.title}
                </h3>
                <p className="mt-1 text-ink-2">{s.text}</p>
              </Card>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

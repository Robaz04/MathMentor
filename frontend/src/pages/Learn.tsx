/*
 * /learn — ruang tutor (PRD 9.4), halaman inti.
 *
 * Alur kirim:  bubble siswa (optimistis) → POST /chat dengan riwayat lengkap
 *              → balasan tutor, perbarui progress & hints_used dari respons
 *              → bila is_correct: soal "solved", skor dihitung, banner sukses.
 * Alur hint:   POST /chat dengan hint_requested=true. Permintaan hint TIDAK
 *              ditambahkan ke riwayat; hanya balasannya (bubble Hint n/3).
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { ApiError, type ChatRequest } from '../api/types'
import { Button } from '../components/Button'
import { ChatBubble, ErrorBubble, TypingIndicator } from '../components/chat/ChatBubble'
import { ChatInput } from '../components/chat/ChatInput'
import { ChatList } from '../components/chat/ChatList'
import { ProblemPanel } from '../components/learn/ProblemPanel'
import { ConfirmModal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { Chip, ErrorBanner } from '../components/ui'
import { SLOW_REPLY_MS } from '../lib/config'
import { nowIso } from '../lib/format'
import { useSession } from '../state/session'
import type { ChatMsg, Session } from '../state/types'

type Pending = null | 'send' | 'hint'
interface ChatError {
  message: string
  retry: () => void
}

const toApiMessages = (msgs: ChatMsg[]) => msgs.map((m) => ({ role: m.role, content: m.content }))

export default function Learn() {
  const s = useSession()
  const session = s.session as Session // dijamin ada oleh RequireActiveSession
  const navigate = useNavigate()
  const toast = useToast()

  const index = session.currentIndex
  const problem = session.problems[index]
  const isLast = index === session.problems.length - 1

  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState<Pending>(null)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState<ChatError | null>(null)
  const [notReady, setNotReady] = useState(false)
  const [showProblem, setShowProblem] = useState(true)
  const [modal, setModal] = useState<null | 'exit' | 'skip'>(null)
  const abortRef = useRef<AbortController | null>(null)

  // Batalkan request yang masih berjalan saat keluar halaman.
  useEffect(() => () => abortRef.current?.abort(), [])

  // Pindah soal → bersihkan state lokal.
  useEffect(() => {
    setDraft('')
    setError(null)
    setNotReady(false)
  }, [index])

  const run = useCallback(
    async (req: ChatRequest, kind: Exclude<Pending, null>, problemIndex: number) => {
      abortRef.current?.abort()
      const ctrl = new AbortController()
      abortRef.current = ctrl
      setPending(kind)
      setSlow(false)
      setError(null)
      setNotReady(false)
      const slowTimer = window.setTimeout(() => setSlow(true), SLOW_REPLY_MS)
      const retry = () => void run(req, kind, problemIndex)

      try {
        const res = await api.chat(req, ctrl.signal)
        s.applyReply(problemIndex, {
          msg: {
            role: 'tutor',
            content: res.reply,
            ts: nowIso(),
            ...(kind === 'hint' ? { kind: 'hint' as const, hintNo: res.hintsUsed } : {}),
            source: res.source,
            flags: res.flags,
          },
          hintsUsed: res.hintsUsed,
          progress: res.progress,
          isCorrect: res.isCorrect,
        })
      } catch (e) {
        const err = e instanceof ApiError ? e : new ApiError('network', 0, String(e))
        if (err.kind === 'aborted') return
        if (err.status === 404) {
          toast('That problem is no longer available. Please pick a topic again.')
          s.clearSession()
          navigate('/topics', { replace: true })
          return
        }
        if (err.status === 503) {
          setNotReady(true)
          setError({ message: 'The tutor is not ready yet.', retry })
          return
        }
        if (err.status === 422) console.error('[MathMentor] 422 from /chat — request format bug:', err.message, req)
        const message =
          err.kind === 'timeout'
            ? 'The tutor took too long to answer.'
            : err.kind === 'network'
              ? "Couldn't reach the tutor. Check that the server is running."
              : 'Something went wrong. Please try again.'
        setError({ message, retry })
      } finally {
        window.clearTimeout(slowTimer)
        if (abortRef.current === ctrl) {
          abortRef.current = null
          setPending(null)
          setSlow(false)
        }
      }
    },
    // s berubah setiap render; fungsi aksinya stabil secara perilaku.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [navigate, toast],
  )

  function send() {
    const text = draft.trim()
    if (!text || pending || problem.status !== 'active') return
    const msg: ChatMsg = { role: 'student', content: text, ts: nowIso() }
    const history = [...problem.messages, msg]
    s.addStudentMessage(index, msg)
    setDraft('')
    void run({ problemId: problem.id, messages: toApiMessages(history), hintsUsed: problem.hintsUsed, hintRequested: false }, 'send', index)
  }

  function hint() {
    if (pending || problem.status !== 'active') return
    void run(
      { problemId: problem.id, messages: toApiMessages(problem.messages), hintsUsed: problem.hintsUsed, hintRequested: true },
      'hint',
      index,
    )
  }

  function goNextOrSummary() {
    if (isLast) {
      s.endSession()
      navigate('/summary')
    } else {
      s.nextProblem()
    }
  }

  function confirmSkip() {
    setModal(null)
    abortRef.current?.abort()
    s.skipProblem(index)
    toast('Problem skipped')
    goNextOrSummary()
  }

  function confirmExit() {
    setModal(null)
    abortRef.current?.abort()
    const anyResult = session.problems.some((p) => p.status === 'solved' || p.status === 'skipped')
    if (anyResult) {
      s.endSession()
      navigate('/summary')
    } else {
      s.clearSession()
      navigate('/topics')
    }
  }

  const busy = pending !== null
  const solved = problem.status === 'solved'

  return (
    <div className="flex mm-learn-h flex-col">
      {/* Bar atas */}
      <div className="flex items-center gap-3 border-b border-line bg-surface px-3 py-2 sm:px-5">
        <Button variant="ghost" size="sm" onClick={() => setModal('exit')}>
          ← Exit
        </Button>
        <div className="flex flex-1 flex-col items-center gap-1">
          <span className="text-small font-medium">
            Problem {index + 1} of {session.problems.length}
          </span>
          <ol className="flex gap-1.5" aria-hidden="true">
            {session.problems.map((p, i) => (
              <li
                key={p.id}
                className={`h-2 w-2 rounded-full ${
                  p.status === 'solved'
                    ? 'bg-success'
                    : p.status === 'skipped'
                      ? 'bg-muted'
                      : i === index
                        ? 'bg-primary ring-2 ring-primary/40'
                        : 'bg-line'
                }`}
              />
            ))}
          </ol>
        </div>
        <Chip tone="primary">{session.difficulty}</Chip>
      </div>

      {notReady && (
        <div className="px-3 pt-3 sm:px-5">
          <ErrorBanner title="The tutor is not ready yet" tone="warning" onRetry={error?.retry}>
            The server is running, but the AI model has not finished loading.
          </ErrorBanner>
        </div>
      )}

      <div className="flex min-h-0 flex-1 flex-col lg:grid lg:grid-cols-[2fr_3fr]">
        {/* Panel soal */}
        <aside className="border-b border-line bg-base lg:overflow-y-auto lg:border-r lg:border-b-0">
          <div className="flex items-center justify-between px-4 pt-3 lg:hidden">
            <span className="text-small font-medium text-ink-2">Problem</span>
            <button
              type="button"
              aria-expanded={showProblem}
              aria-controls="problem-panel"
              onClick={() => setShowProblem((v) => !v)}
              className="min-h-11 rounded-lg px-2 text-small text-primary-hover"
            >
              {showProblem ? 'Hide problem' : 'Show problem'}
            </button>
          </div>
          <div
            id="problem-panel"
            className={`${showProblem ? 'block' : 'hidden'} max-h-[38vh] overflow-y-auto px-4 pt-1 pb-4 lg:block lg:max-h-none lg:p-6`}
          >
            <ProblemPanel
              problem={problem}
              topicName={session.topicName}
              busy={busy}
              hintLoading={pending === 'hint'}
              onHint={hint}
              onSkip={() => setModal('skip')}
            />
          </div>
        </aside>

        {/* Chat */}
        <section className="flex min-h-0 flex-1 flex-col" aria-label="Chat">
          <ChatList changeKey={`${problem.messages.length}-${pending}-${!!error}-${solved}`} resetKey={problem.id}>
            {problem.messages.map((m, i) => (
              <ChatBubble key={`${m.ts}-${i}`} msg={m} />
            ))}
            {pending && <TypingIndicator slow={slow} />}
            {error && !notReady && !pending && <ErrorBubble message={error.message} onRetry={error.retry} />}
            {solved && (
              <div role="status" className="mm-in rounded-xl border border-success/60 bg-elevated p-4">
                <p className="text-h3 font-semibold text-success">🎉 Nice work!</p>
                <p className="mt-1 text-ink-2">
                  Score for this problem: <strong className="text-ink">{problem.score ?? 0}</strong> · Hints used:{' '}
                  <strong className="text-ink">{problem.hintsUsed}</strong>
                </p>
                <Button className="mt-3" onClick={goNextOrSummary} autoFocus>
                  {isLast ? 'See summary' : 'Next problem →'}
                </Button>
              </div>
            )}
          </ChatList>

          <ChatInput value={draft} onChange={setDraft} onSend={send} busy={busy} disabled={problem.status !== 'active'} />
        </section>
      </div>

      <ConfirmModal
        open={modal === 'exit'}
        title="Leave this session?"
        message="Your progress so far will be saved in the summary. You can start a new session any time."
        confirmLabel="Exit session"
        cancelLabel="Keep learning"
        danger
        onConfirm={confirmExit}
        onCancel={() => setModal(null)}
      />
      <ConfirmModal
        open={modal === 'skip'}
        title="Skip this problem?"
        message="Skipped problems get a score of 0. You can't come back to this one in this session."
        confirmLabel="Skip problem"
        cancelLabel="Keep trying"
        danger
        onConfirm={confirmSkip}
        onCancel={() => setModal(null)}
      />
    </div>
  )
}

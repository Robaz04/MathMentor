// Form nama + pemilih avatar. Dipakai di Landing dan modal "Change name".
import { useId, useState, type FormEvent } from 'react'
import { AVATARS } from '../lib/avatars'
import { NAME_MAX } from '../lib/config'
import type { User } from '../state/types'
import { Button } from './Button'

interface Props {
  initial?: User | null
  submitLabel: string
  onSubmit: (user: User) => void
  onCancel?: () => void
}

export function NicknameForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? '')
  const [avatar, setAvatar] = useState(initial?.avatar ?? AVATARS[0].id)
  const [error, setError] = useState<string | null>(null)
  const inputId = useId()
  const errorId = useId()

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const trimmed = name.trim()
    if (trimmed.length === 0) {
      setError('Please enter a name so your tutor knows what to call you.')
      return
    }
    if (trimmed.length > NAME_MAX) {
      setError(`Please use ${NAME_MAX} characters or fewer.`)
      return
    }
    onSubmit({ name: trimmed, avatar })
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <label htmlFor={inputId} className="font-medium">
          What should we call you?
        </label>
        <input
          id={inputId}
          value={name}
          maxLength={NAME_MAX}
          autoComplete="nickname"
          placeholder="Your first name or a nickname"
          aria-invalid={!!error}
          aria-describedby={error ? errorId : undefined}
          onChange={(e) => {
            setName(e.target.value)
            if (error) setError(null)
          }}
          className={`min-h-11 rounded-xl border bg-elevated px-4 text-body placeholder:text-muted ${
            error ? 'border-danger' : 'border-line focus:border-primary'
          }`}
        />
        {error && (
          <p id={errorId} className="text-small text-danger">
            {error}
          </p>
        )}
      </div>

      <AvatarPicker value={avatar} onChange={setAvatar} />

      <div className="flex flex-col gap-2 sm:flex-row-reverse">
        <Button type="submit" className="sm:min-w-32">
          {submitLabel}
        </Button>
        {onCancel && (
          <Button variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  )
}

export function AvatarPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const name = useId()
  return (
    <fieldset>
      <legend className="mb-2 font-medium">Pick an avatar</legend>
      <div className="grid grid-cols-6 gap-2">
        {AVATARS.map((a) => (
          <label key={a.id} className="relative">
            <input
              type="radio"
              name={name}
              value={a.id}
              checked={value === a.id}
              onChange={() => onChange(a.id)}
              className="peer sr-only"
            />
            <span
              title={a.label}
              className="flex aspect-square min-h-11 cursor-pointer items-center justify-center rounded-xl border border-line bg-elevated text-2xl transition-colors duration-150 hover:border-primary peer-checked:border-primary peer-checked:bg-primary/15 peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary-hover"
            >
              <span aria-hidden="true">{a.emoji}</span>
              <span className="sr-only">{a.label}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

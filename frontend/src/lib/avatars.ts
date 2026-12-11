export const AVATARS = [
  { id: 'fox', emoji: '🦊', label: 'Fox' },
  { id: 'owl', emoji: '🦉', label: 'Owl' },
  { id: 'panda', emoji: '🐼', label: 'Panda' },
  { id: 'cat', emoji: '🐱', label: 'Cat' },
  { id: 'rocket', emoji: '🚀', label: 'Rocket' },
  { id: 'star', emoji: '⭐', label: 'Star' },
] as const

export function avatarEmoji(id: string | undefined): string {
  return AVATARS.find((a) => a.id === id)?.emoji ?? '🙂'
}

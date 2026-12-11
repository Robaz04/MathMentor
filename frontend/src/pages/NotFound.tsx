import { useNavigate } from 'react-router-dom'
import { Button } from '../components/Button'

export default function NotFound() {
  const navigate = useNavigate()
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-4 px-4 py-20 text-center">
      <span aria-hidden="true" className="text-5xl">
        🧭
      </span>
      <h1 className="text-h1 font-semibold">Page not found</h1>
      <p className="text-ink-2">This page doesn’t exist. Let’s get you back on track.</p>
      <Button onClick={() => navigate('/')}>Go home</Button>
    </div>
  )
}

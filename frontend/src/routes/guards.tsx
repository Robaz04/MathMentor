// Penjaga rute (PRD bagian 8).
import type { ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useSession } from '../state/session'
import { hasResult, isActive } from '../state/types'

/** /topics butuh nama → kalau belum ada, ke / */
export function RequireUser({ children }: { children: ReactNode }) {
  const { user } = useSession()
  return user ? <>{children}</> : <Navigate to="/" replace />
}

/** /learn butuh sesi aktif → kalau tidak ada, ke /topics (atau / bila belum ada nama) */
export function RequireActiveSession({ children }: { children: ReactNode }) {
  const { user, session } = useSession()
  if (!user) return <Navigate to="/" replace />
  return isActive(session) ? <>{children}</> : <Navigate to="/topics" replace />
}

/** /summary butuh sesi dengan minimal satu hasil → kalau tidak, ke /topics */
export function RequireResult({ children }: { children: ReactNode }) {
  const { user, session } = useSession()
  if (!user) return <Navigate to="/" replace />
  return hasResult(session) ? <>{children}</> : <Navigate to="/topics" replace />
}

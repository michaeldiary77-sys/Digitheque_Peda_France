import { Navigate, Outlet, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useSession } from '@/features/auth/useSession'
import type { Role } from '@/shared/lib/roles'
import { ROLE_HOME } from '@/shared/lib/roles'

function Chargement() {
  return <p className="p-8 text-muted" role="status">Chargement…</p>
}

/** Visiteur => page de connexion (C2). */
export function RequireAuth() {
  const { data: user, isLoading } = useSession()
  const location = useLocation()
  if (isLoading) return <Chargement />
  if (!user) return <Navigate to="/connexion" replace state={{ from: location.pathname }} />
  return <Outlet />
}

/**
 * Profil incomplet => formulaire de profil, aucune autre page accessible (C64, C66).
 * Compte en attente d'activation (consentement parental, C7/C8) => page d'attente.
 */
export function RequireProfile() {
  const { data: user } = useSession()
  if (!user) return null
  if (!user.profilComplet) return <Navigate to="/profil/completer" replace />
  if (user.statutCompte === 'EN_ATTENTE_ACTIVATION') return <Navigate to="/en-attente" replace />
  return <Outlet />
}

/** Réserve une page à certains rôles ; sinon renvoie vers l'accueil du rôle courant. */
export function RequireRole({ roles, children }: { roles: readonly Role[]; children: ReactNode }) {
  const { data: user } = useSession()
  if (!user) return null
  if (!roles.includes(user.role)) return <Navigate to={ROLE_HOME[user.role]} replace />
  return <>{children}</>
}

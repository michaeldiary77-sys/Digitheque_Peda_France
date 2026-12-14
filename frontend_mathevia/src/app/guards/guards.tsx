import { Navigate, Outlet, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useSession } from '@/features/auth/useSession'
import type { Role } from '@/shared/lib/roles'
import { ROLE_HOME } from '@/shared/lib/roles'
import { AccessDenied } from '@/shared/components/AccessDenied'

function Chargement() {
  return <p className="p-8 text-muted" role="status">Chargement…</p>
}

/** Visiteur => page de connexion (C2). */
export function RequireAuth() {
  const { data: user, isLoading } = useSession()
  const location = useLocation()
  if (isLoading) return <Chargement />
  if (!user) return <Navigate to="/connexion" replace state={{ from: location.pathname }} />
  if (user.statut_compte === 'SUSPENDU') {
    return (
      <div className="mx-auto max-w-[560px] p-8">
        <AccessDenied
          decision={{
            autorise: false,
            motifRefus: 'COMPTE_NON_ACTIF',
            message: "Ce compte est suspendu. Contactez l'administrateur.",
          }}
        />
      </div>
    )
  }
  return <Outlet />
}

/**
 * Étapes obligatoires avant d'entrer dans l'espace (C64, C66) :
 * consentement RGPD, profil, accord parental, puis espace du rôle.
 */
export function RequireProfile() {
  const { data: user, isLoading } = useSession()
  if (isLoading) return <Chargement />
  if (!user) return null
  switch (user.etape_suivante) {
    case 'CONSENTEMENT_RGPD':
      return <Navigate to="/consentement" replace />
    case 'COMPLETER_PROFIL':
      return <Navigate to="/profil/completer" replace />
    case 'ATTENTE_CONSENTEMENT_PARENTAL':
      return <Navigate to="/en-attente" replace />
    default:
      return <Outlet />
  }
}

/** Réserve une page à certains rôles ; sinon renvoie vers l'accueil du rôle courant. */
export function RequireRole({ roles, children }: { roles: readonly Role[]; children: ReactNode }) {
  const { data: user, isLoading } = useSession()
  if (isLoading) return <Chargement />
  if (!user) return null
  if (!roles.includes(user.role)) return <Navigate to={ROLE_HOME[user.role]} replace />
  return <>{children}</>
}

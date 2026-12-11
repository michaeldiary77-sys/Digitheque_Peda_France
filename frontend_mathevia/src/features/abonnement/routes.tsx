import type { RouteObject } from 'react-router-dom'
import { Placeholder } from '@/shared/components/Placeholder'
import { Notice } from '@/shared/ui/Notice'
import { flags } from '@/shared/lib/featureFlags'

// Zone 7 · derrière le flag VITE_FLAG_ABONNEMENT (périmètre v1/v2 en attente, H17 à H25).
// Aucune saisie de carte dans l'application (C48, C50) : redirection ou composant du prestataire.
function OffresPage() {
  return (
    <div className="mx-auto max-w-[640px]">
      <h1 className="mb-4 text-3xl font-extrabold">Offres</h1>
      <Notice tone="warn">Écran à construire : le périmètre de l'abonnement et du paiement n'est pas encore décidé.</Notice>
    </div>
  )
}

/** Page publique /offres (cible des refus « abonnement requis » et « quota atteint »). */
export const abonnementPublicRoutes: RouteObject[] = [{ path: 'offres', element: <OffresPage /> }]

export const abonnementRoutes: RouteObject[] = flags.abonnement
  ? [{ path: 'abonnement', element: <Placeholder titre="Abonnement" zone="Zone 7" responsable="à attribuer" /> }]
  : []

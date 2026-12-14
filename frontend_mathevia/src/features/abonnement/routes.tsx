import type { RouteObject } from 'react-router-dom'
import { AbonnementPage } from './AbonnementPage'
import { OffresPage } from './OffresPage'

/** Page publique /offres (cible des refus « abonnement requis » et « quota atteint »). */
export const abonnementPublicRoutes: RouteObject[] = [{ path: 'offres', element: <OffresPage /> }]

/** Espace personnel : souscription, cartes, factures et avoirs. */
export const abonnementRoutes: RouteObject[] = [
  { path: 'abonnement', element: <AbonnementPage /> },
]

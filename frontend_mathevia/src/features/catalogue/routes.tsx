import type { RouteObject } from 'react-router-dom'
import { CataloguePage } from './CataloguePage'
import { ResourcePage } from './ResourcePage'

// Zone 5 (consultation) · responsable : dev B
// Le visiteur ne voit que les ressources publiques (C30) ; mention « gratuit » / « abonnés » ; aucun résultat => suggérer de changer les filtres.
const pages: RouteObject[] = [
  { path: 'ressources', element: <CataloguePage /> },
  { path: 'ressources/:id', element: <ResourcePage /> },
]
export const cataloguePublicRoutes: RouteObject[] = pages // /ressources (visiteur ou connecté)
export const catalogueAppRoutes: RouteObject[] = pages // /app/ressources (avec menu latéral)

import type { RouteObject } from 'react-router-dom'
import { DroitsPage } from './DroitsPage'

/** « Mes droits » : accessible à tout compte connecté (C4). */
export const rgpdRoutes: RouteObject[] = [{ path: 'mes-droits', element: <DroitsPage /> }]

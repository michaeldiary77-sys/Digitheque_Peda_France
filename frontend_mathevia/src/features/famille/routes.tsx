import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { ParentPage } from './ParentPage'
import { MesLiensPage } from './MesLiensPage'
import { OrientationsPage } from './OrientationsPage'

export const familleRoutes: RouteObject[] = [
  { path: 'parent', element: <RequireRole roles={['PARENT']}><ParentPage /></RequireRole> },
  { path: 'liens', element: <RequireRole roles={['APPRENANT']}><MesLiensPage /></RequireRole> },
  { path: 'orientations', element: <RequireRole roles={['APPRENANT']}><OrientationsPage /></RequireRole> },
]

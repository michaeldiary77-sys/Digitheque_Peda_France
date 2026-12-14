import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { ProgressionPage } from './ProgressionPage'

// Zone 3 · responsable : dev B
// Une seule progression par apprenant (C22) ; le point de vue parent est dans features/famille.
export const progressionRoutes: RouteObject[] = [
  { path: 'progression', element: <RequireRole roles={['APPRENANT']}><ProgressionPage /></RequireRole> },
]

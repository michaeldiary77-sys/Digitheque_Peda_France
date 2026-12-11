import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { Placeholder } from '@/shared/components/Placeholder'
import { ProgressionPage } from './ProgressionPage'

// Zone 3 · responsable : dev B
// Une seule progression par apprenant (C22) ; trois points de vue : apprenant (fait), enseignant (C21), parent (C19).
export const progressionRoutes: RouteObject[] = [
  { path: 'progression', element: <RequireRole roles={['APPRENANT']}><ProgressionPage /></RequireRole> },
  { path: 'parent', element: <RequireRole roles={['PARENT']}><Placeholder titre="Mes enfants" zone="Zone 3" responsable="dev B" notes="Progression des enfants liés uniquement (C19)." /></RequireRole> },
]

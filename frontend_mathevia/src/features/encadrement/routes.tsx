import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { EnseignantPage } from './EnseignantPage'
import { GroupeDetailPage } from './GroupeDetailPage'
import { ParcoursPage } from './ParcoursPage'
import { ParcoursDetailPage } from './ParcoursDetailPage'
import { TuteurPage } from './TuteurPage'

const enseignant = (el: React.ReactNode) => <RequireRole roles={['ENSEIGNANT_FORMATEUR']}>{el}</RequireRole>

export const encadrementRoutes: RouteObject[] = [
  { path: 'enseignant', element: enseignant(<EnseignantPage />) },
  { path: 'enseignant/:id', element: enseignant(<GroupeDetailPage />) },
  { path: 'parcours', element: enseignant(<ParcoursPage />) },
  { path: 'parcours/:id', element: enseignant(<ParcoursDetailPage />) },
  { path: 'tuteur', element: <RequireRole roles={['TUTEUR']}><TuteurPage /></RequireRole> },
]

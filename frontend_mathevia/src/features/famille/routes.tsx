import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { EntrainementPage } from '@/features/suivi/EntrainementPage'
import { AccordParentalPage } from './AccordParentalPage'
import { EnfantPage } from './EnfantPage'
import { ParentPage } from './ParentPage'
import { MesLiensPage } from './MesLiensPage'
import { OrientationsPage } from './OrientationsPage'

/** Ouverte depuis l'e-mail reçu par le parent, sans compte. */
export const famillePublicRoutes: RouteObject[] = [{ path: 'consentement-parental/:jeton', element: <AccordParentalPage /> }]

export const familleRoutes: RouteObject[] = [
  { path: 'parent', element: <RequireRole roles={['PARENT']}><ParentPage /></RequireRole> },
  { path: 'parent/enfants/:id', element: <RequireRole roles={['PARENT']}><EnfantPage /></RequireRole> },
  { path: 'entrainement', element: <RequireRole roles={['APPRENANT']}><EntrainementPage /></RequireRole> },
  { path: 'liens', element: <RequireRole roles={['APPRENANT']}><MesLiensPage /></RequireRole> },
  { path: 'orientations', element: <RequireRole roles={['APPRENANT']}><OrientationsPage /></RequireRole> },
]

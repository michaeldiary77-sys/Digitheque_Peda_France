import type { RouteObject } from 'react-router-dom'
import { Placeholder } from '@/shared/components/Placeholder'

import { RequireRole } from '@/app/guards/guards'

// Zone 4 · responsable : dev C
// Groupes (classe/cohorte, H10), affectations avec échéance facultative (H11), parcours ordonnés (C27, C28).
// Tuteur : périmètre des données visibles non défini (H12).
export const encadrementRoutes: RouteObject[] = [
  { path: 'enseignant', element: <RequireRole roles={['ENSEIGNANT_FORMATEUR']}><Placeholder titre="Mes groupes" zone="Zone 4" responsable="dev C" /></RequireRole> },
  { path: 'tuteur', element: <RequireRole roles={['TUTEUR']}><Placeholder titre="Mes apprenants" zone="Zone 4" responsable="dev C" notes="Périmètre de suivi en attente (H12)." /></RequireRole> },
]

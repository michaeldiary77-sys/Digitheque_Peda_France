import type { RouteObject } from 'react-router-dom'
import { Placeholder } from '@/shared/components/Placeholder'

import { RequireRole } from '@/app/guards/guards'

// Zone 6 · responsable : dev A (après le socle)
// Utilisateurs et rôles, journal d'audit filtrable (C36), droits d'auteur (C37, C38), indexation RAG (C39).
export const adminRoutes: RouteObject[] = [
  { path: 'admin', element: <RequireRole roles={['ADMINISTRATEUR']}><Placeholder titre="Administration" zone="Zone 6" responsable="dev A" /></RequireRole> },
  { path: 'etablissement', element: <RequireRole roles={['ADMINISTRATEUR_ETABLISSEMENT']}><Placeholder titre="Mon établissement" zone="Zone 7" responsable="dev A" notes="Attribution des places, abonnement d'établissement." /></RequireRole> },
]

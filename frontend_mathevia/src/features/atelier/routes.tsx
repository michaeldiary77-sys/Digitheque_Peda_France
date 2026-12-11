import type { RouteObject } from 'react-router-dom'
import { Placeholder } from '@/shared/components/Placeholder'

import { RequireRole } from '@/app/guards/guards'

// Zone 5 (production) · responsable : dev C
// Cycle BROUILLON → COMPILE → EN_ATTENTE_RELECTURE → VALIDE | REFUSE → PUBLIE (C31). Compilation sans erreur avant soumission (C33).
// Refus de relecture : motif obligatoire (C29). Prévoir CodeMirror pour l'éditeur LaTeX.
export const atelierRoutes: RouteObject[] = [
  { path: 'atelier', element: <RequireRole roles={['CONCEPTEUR']}><Placeholder titre="Atelier" zone="Zone 5" responsable="dev C" /></RequireRole> },
  { path: 'relecture', element: <RequireRole roles={['RELECTEUR']}><Placeholder titre="Contenus à relire" zone="Zone 5" responsable="dev C" /></RequireRole> },
]

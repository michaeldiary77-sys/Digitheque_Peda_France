import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { EtablissementPage } from '@/features/etablissement/EtablissementPage'
import { RapportPage } from '@/features/etablissement/RapportPage'
import { AdminPage } from './AdminPage'

// Zone 6 : utilisateurs et rôles, journal d'audit (C36), droits d'auteur (C37, C38),
// indexation RAG (C39) et administration des offres/abonnements (Sprint 13-15).
export const adminRoutes: RouteObject[] = [
  {
    path: 'admin',
    element: (
      <RequireRole roles={['ADMINISTRATEUR']}>
        <AdminPage />
      </RequireRole>
    ),
  },
  {
    path: 'etablissement',
    element: (
      <RequireRole roles={['ADMINISTRATEUR_ETABLISSEMENT']}>
        <EtablissementPage />
      </RequireRole>
    ),
  },
  {
    path: 'etablissement/rapport',
    element: (
      <RequireRole roles={['ADMINISTRATEUR_ETABLISSEMENT']}>
        <RapportPage />
      </RequireRole>
    ),
  },
]

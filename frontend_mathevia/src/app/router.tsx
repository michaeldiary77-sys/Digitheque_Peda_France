import { createBrowserRouter, Navigate, type RouteObject } from 'react-router-dom'
import { PublicLayout } from './layouts/PublicLayout'
import { AuthLayout } from './layouts/AuthLayout'
import { AppLayout } from './layouts/AppLayout'
import { FocusLayout } from './layouts/FocusLayout'
import { RequireAuth, RequireProfile } from './guards/guards'
import { authPublicRoutes, authSplitRoutes } from '@/features/auth/routes'
import { cataloguePublicRoutes, catalogueAppRoutes } from '@/features/catalogue/routes'
import { quizRoutes, quizFocusRoutes } from '@/features/quiz/routes'
import { battleRoutes, battleFocusRoutes } from '@/features/battle/routes'
import { assistantRoutes } from '@/features/assistant-ia/routes'
import { progressionRoutes } from '@/features/progression/routes'
import { encadrementRoutes } from '@/features/encadrement/routes'
import { famillePublicRoutes, familleRoutes } from '@/features/famille/routes'
import { rgpdRoutes } from '@/features/rgpd/routes'
import { ConsentementPage } from '@/features/rgpd/ConsentementPage'
import { ConfidentialitePage } from '@/features/rgpd/ConfidentialitePage'
import { atelierRoutes } from '@/features/atelier/routes'
import { adminRoutes } from '@/features/admin/routes'
import { abonnementRoutes, abonnementPublicRoutes } from '@/features/abonnement/routes'
import { HomePage } from '@/features/home/HomePage'
import { ProfilPage } from '@/features/profil/ProfilPage'
import { WaitingPage } from '@/features/profil/WaitingPage'
import { useSession } from '@/features/auth/useSession'
import { ROLE_HOME } from '@/shared/lib/roles'
import { Card } from '@/shared/ui/Card'

/** /app => accueil du rôle courant. */
function RoleHomeRedirect() {
  const { data: user } = useSession()
  return <Navigate to={user ? ROLE_HOME[user.role] : '/'} replace />
}

/** Écrans de l'espace connecté, avec menu latéral. */
const appRoutes: RouteObject[] = [
  ...quizRoutes,
  ...battleRoutes,
  ...assistantRoutes,
  ...progressionRoutes,
  ...familleRoutes,
  ...rgpdRoutes,
  ...encadrementRoutes,
  ...atelierRoutes,
  ...adminRoutes,
  ...abonnementRoutes,
  ...catalogueAppRoutes,
]

export const router = createBrowserRouter([
  { element: <AuthLayout />, children: authSplitRoutes },
  {
    element: <PublicLayout />,
    children: [
      { index: true, element: <HomePage /> },
      ...authPublicRoutes,
      ...cataloguePublicRoutes,
      ...abonnementPublicRoutes,
      ...famillePublicRoutes,
      { path: 'confidentialite', element: <ConfidentialitePage /> },
      // Étapes après inscription : connecté, avant que le profil soit complet
      {
        element: <RequireAuth />,
        children: [
          { path: 'profil/completer', element: <ProfilPage /> },
          { path: 'consentement', element: <ConsentementPage /> },
          { path: 'en-attente', element: <WaitingPage /> },
        ],
      },
    ],
  },
  {
    path: 'app',
    element: <RequireAuth />,
    children: [
      {
        element: <RequireProfile />,
        children: [
          { element: <AppLayout />, children: [{ index: true, element: <RoleHomeRedirect /> }, ...appRoutes] },
          { element: <FocusLayout />, children: [...quizFocusRoutes, ...battleFocusRoutes] },
        ],
      },
    ],
  },
  { path: '*', element: <PublicLayout />, children: [{ path: '*', element: <Card title="Page introuvable"><p>Cette adresse n'existe pas.</p></Card> }] },
])

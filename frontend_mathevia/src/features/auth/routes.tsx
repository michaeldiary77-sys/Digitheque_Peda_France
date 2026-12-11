import type { RouteObject } from 'react-router-dom'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { ForgotPasswordPage } from './pages/ForgotPasswordPage'

// Responsable : dev A (zone 1)
/** Connexion et inscription : affichées dans le layout à panneau bleu (AuthLayout). */
export const authSplitRoutes: RouteObject[] = [
  { path: 'connexion', element: <LoginPage /> },
  { path: 'inscription', element: <RegisterPage /> },
]
/** Pages publiques classiques (PublicLayout). */
export const authPublicRoutes: RouteObject[] = [
  { path: 'mot-de-passe-oublie', element: <ForgotPasswordPage /> },
  // TODO (dev A) : /reinitialiser/:token, page « mes droits RGPD », confirmation du lien parental (US-14)
]

import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { DashboardPage } from './DashboardPage'
import { QuizListPage } from './QuizListPage'
import { QuizPlayPage } from './QuizPlayPage'
import { QuizResultPage } from './QuizResultPage'
import { TravailPage } from '@/features/travail/TravailPage'

// Zone 2 · responsable : dev B
// Rappels : questions une à une (C10), reprise d'un quiz (H6), TEXTE_LIBRE sans correction auto (C61), correction visible une fois terminé (C9).
const apprenant = (el: React.ReactNode) => <RequireRole roles={['APPRENANT']}>{el}</RequireRole>

/** Écrans dans l'espace avec menu latéral (AppLayout). */
export const quizRoutes: RouteObject[] = [
  { path: 'apprenant', element: apprenant(<DashboardPage />) },
  { path: 'travail/:id', element: apprenant(<TravailPage />) },
  { path: 'quiz', element: apprenant(<QuizListPage />) },
  { path: 'quiz/resultat/:id', element: apprenant(<QuizResultPage />) },
]
/** Passage du quiz : plein écran (FocusLayout). */
export const quizFocusRoutes: RouteObject[] = [{ path: 'quiz/jouer', element: apprenant(<QuizPlayPage />) }]

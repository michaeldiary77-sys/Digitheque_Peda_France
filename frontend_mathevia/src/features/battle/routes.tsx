import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { BattlePage } from './BattlePage'
import { BattlesPage } from './BattlesPage'
import { JouerPage } from './JouerPage'

const apprenant = (el: React.ReactNode) => <RequireRole roles={['APPRENANT']}>{el}</RequireRole>

export const battleRoutes: RouteObject[] = [
  { path: 'battles', element: apprenant(<BattlesPage />) },
  { path: 'battles/:id', element: apprenant(<BattlePage />) },
]
/** Jeu : plein écran, sans menu ni assistant. */
export const battleFocusRoutes: RouteObject[] = [{ path: 'battles/:id/jouer', element: apprenant(<JouerPage />) }]

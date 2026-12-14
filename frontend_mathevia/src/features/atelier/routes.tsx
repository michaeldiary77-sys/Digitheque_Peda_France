import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { AtelierPage } from './AtelierPage'
import { AtelierDetailPage } from './AtelierDetailPage'
import { QuizConceptionPage } from './QuizConceptionPage'
import { RelecturePage } from './RelecturePage'

const concepteur = (el: React.ReactNode) => <RequireRole roles={['CONCEPTEUR']}>{el}</RequireRole>

export const atelierRoutes: RouteObject[] = [
  { path: 'atelier', element: concepteur(<AtelierPage />) },
  { path: 'atelier/quiz/:id', element: concepteur(<QuizConceptionPage />) },
  { path: 'atelier/:id', element: concepteur(<AtelierDetailPage />) },
  { path: 'relecture', element: <RequireRole roles={['RELECTEUR']}><RelecturePage /></RequireRole> },
]

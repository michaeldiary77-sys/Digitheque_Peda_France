import type { RouteObject } from 'react-router-dom'
import { RequireRole } from '@/app/guards/guards'
import { AssistantPage } from './AssistantPage'

// Zone 2 · responsable : dev B
export const assistantRoutes: RouteObject[] = [
  { path: 'assistant', element: <RequireRole roles={['APPRENANT']}><AssistantPage /></RequireRole> },
]

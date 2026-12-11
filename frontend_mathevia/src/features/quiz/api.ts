import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { AnswerResult, AttemptState, ModeQuiz, QuizResult, QuizSummary } from '@/shared/api/types'

export const CURRENT_ATTEMPT_KEY = ['attempt', 'current'] as const

export const quizApi = {
  list: () => api<QuizSummary[]>('/quizzes'),
  current: () => api<AttemptState | null>('/attempts/current'),
  start: (quizId: string, mode: ModeQuiz) => api<AttemptState>(`/quizzes/${quizId}/attempts`, { method: 'POST', json: { mode } }),
  answer: (attemptId: string, choix: number) => api<AnswerResult>(`/attempts/${attemptId}/answers`, { method: 'POST', json: { choix } }),
  result: (attemptId: string) => api<QuizResult>(`/attempts/${attemptId}/result`),
}

/** Tentative en cours (reprise d'un quiz interrompu, mode évaluation actif). */
export function useCurrentAttempt() {
  return useQuery({ queryKey: CURRENT_ATTEMPT_KEY, queryFn: quizApi.current })
}

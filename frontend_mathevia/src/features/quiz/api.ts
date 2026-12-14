import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  CorrectionDetaillee,
  ModeQuiz,
  ReponsePayload,
  Resultat,
  TentativeEtat,
  TentativeResume,
  QuizDisponible,
} from '@/shared/api/types'

export const CURRENT_ATTEMPT_KEY = ['quiz', 'tentative-en-cours'] as const
export const QUIZ_LIST_KEY = ['quiz', 'disponibles'] as const
export const TENTATIVES_KEY = ['quiz', 'tentatives'] as const

export const quizApi = {
  list: () => api<QuizDisponible[]>('/quiz'),
  tentatives: (statut?: 'EN_COURS' | 'TERMINEE') =>
    api<TentativeResume[]>(`/quiz/tentatives${statut ? `?statut=${statut}` : ''}`),
  enCours: () => api<TentativeResume[]>('/quiz/tentatives?statut=EN_COURS'),
  start: (idRessource: string, mode: ModeQuiz) =>
    api<TentativeEtat>(`/quiz/${idRessource}/tentatives`, { method: 'POST', json: { mode } }),
  reprendre: (idRessource: string) => api<TentativeEtat>(`/quiz/${idRessource}/tentative-en-cours`),
  etat: (idTentative: string) => api<TentativeEtat>(`/quiz/tentatives/${idTentative}`),
  repondre: (idTentative: string, reponse: ReponsePayload) =>
    api<TentativeEtat>(`/quiz/tentatives/${idTentative}/reponses`, { method: 'POST', json: reponse }),
  terminer: (idTentative: string) =>
    api<Resultat>(`/quiz/tentatives/${idTentative}/terminer`, { method: 'POST' }),
  resultat: (idTentative: string) => api<Resultat>(`/quiz/tentatives/${idTentative}/resultat`),
  correction: (idTentative: string) => api<CorrectionDetaillee>(`/quiz/tentatives/${idTentative}/correction`),
  autoEvaluer: (idTentative: string, idQuestion: string, juste: boolean) =>
    api<CorrectionDetaillee>(`/quiz/tentatives/${idTentative}/auto-evaluation`, {
      method: 'POST',
      json: { id_question: idQuestion, juste },
    }),
}

/** Tentative en cours de l'apprenant, avec sa question courante (reprise après interruption). */
export function useCurrentAttempt() {
  return useQuery({
    queryKey: CURRENT_ATTEMPT_KEY,
    queryFn: async (): Promise<TentativeEtat | null> => {
      const enCours = await quizApi.enCours()
      if (enCours.length === 0) return null
      return quizApi.etat(enCours[0].id_tentative)
    },
  })
}

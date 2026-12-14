import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { ReponseAssistant, StatutAssistant } from '@/shared/api/types'

export const ASSISTANT_STATUT_KEY = ['assistant', 'statut'] as const

export const assistantApi = {
  /** État de l'assistant : actif ou non, fournisseur, quota annoncé (ADR-11). */
  statut: () => api<StatutAssistant>('/assistant/statut'),
  /** Pose une question (la réponse cite toujours ses sources, C15). */
  ask: (question: string, niveau?: string) =>
    api<ReponseAssistant>('/assistant/questions', {
      method: 'POST',
      json: { question, niveau: niveau ?? null },
    }),
}

export function useAssistantStatut() {
  return useQuery({ queryKey: ASSISTANT_STATUT_KEY, queryFn: assistantApi.statut, staleTime: 5 * 60_000 })
}

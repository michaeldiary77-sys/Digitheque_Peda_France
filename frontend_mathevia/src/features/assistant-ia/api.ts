import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { AssistantAnswer, Quota } from '@/shared/api/types'

export const QUOTA_KEY = ['assistant', 'quota'] as const

export const assistantApi = {
  quota: () => api<Quota>('/assistant/quota'),
  ask: (question: string) => api<AssistantAnswer>('/assistant/questions', { method: 'POST', json: { question } }),
  report: (reponseId: string, motif: string) => api<void>('/assistant/signalements', { method: 'POST', json: { reponseId, motif } }),
}

export function useQuota() {
  return useQuery({ queryKey: QUOTA_KEY, queryFn: assistantApi.quota })
}

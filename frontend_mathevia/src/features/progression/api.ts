import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { MonAffectation, NotionProgression } from '@/shared/api/types'

export function useProgression() {
  return useQuery({ queryKey: ['progression'], queryFn: () => api<NotionProgression[]>('/progression') })
}

/** Travail donné par les enseignants / tuteurs de l'apprenant. */
export function useAffectations() {
  return useQuery({ queryKey: ['affectations'], queryFn: () => api<MonAffectation[]>('/affectations') })
}

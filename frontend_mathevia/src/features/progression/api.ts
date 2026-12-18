import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { ErreursEleveVue, MonAffectation, NotionProgression, SuiviCritereVue } from '@/shared/api/types'

export function useProgression() {
  return useQuery({ queryKey: ['progression'], queryFn: () => api<NotionProgression[]>('/progression') })
}

/** Erreurs qui reviennent dans mes quiz (DG-03). */
export function useErreurs() {
  return useQuery({ queryKey: ['progression', 'erreurs'], queryFn: () => api<ErreursEleveVue>('/progression/erreurs') })
}

/** Avis des enseignants sur mes copies (DG-02). */
export function useCriteres() {
  return useQuery({ queryKey: ['progression', 'criteres'], queryFn: () => api<SuiviCritereVue[]>('/progression/criteres') })
}

/** Travail donné par les enseignants / tuteurs de l'apprenant. */
export function useAffectations() {
  return useQuery({ queryKey: ['affectations'], queryFn: () => api<MonAffectation[]>('/affectations') })
}

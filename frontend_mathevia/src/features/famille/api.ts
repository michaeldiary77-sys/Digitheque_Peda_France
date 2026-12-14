import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  ApprenantSuivi,
  EnfantVue,
  LienParente,
  MesLiens,
  OrientationVue,
  ProgressionEnfant,
} from '@/shared/api/types'

export const ENFANTS_KEY = ['parent', 'enfants'] as const
export const LIENS_KEY = ['liens'] as const
export const ORIENTATIONS_KEY = ['orientations'] as const

export interface NouvelEnfantPayload {
  email: string
  lien_parente: LienParente
  attestation_autorite_parentale: boolean
}

export const familleApi = {
  enfants: () => api<EnfantVue[]>('/parent/enfants'),
  declarerEnfant: (payload: NouvelEnfantPayload) =>
    api<EnfantVue[]>('/parent/enfants', { method: 'POST', json: payload }),
  progressionEnfant: (idEnfant: string) =>
    api<ProgressionEnfant>(`/parent/enfants/${idEnfant}/progression`),
  tuteursEnfant: (idEnfant: string) => api<ApprenantSuivi[]>(`/parent/enfants/${idEnfant}/tuteurs`),
  accepterTuteur: (idRattachement: string) =>
    api<void>(`/parent/tuteurs/${idRattachement}/acceptation`, { method: 'POST' }),
  refuserTuteur: (idRattachement: string) =>
    api<void>(`/parent/tuteurs/${idRattachement}/refus`, { method: 'POST' }),

  liens: () => api<MesLiens>('/liens'),
  confirmerParent: (idLien: string) => api<void>(`/liens/parents/${idLien}/confirmation`, { method: 'POST' }),
  refuserParent: (idLien: string) => api<void>(`/liens/parents/${idLien}/refus`, { method: 'POST' }),
  accepterTuteurLien: (idRattachement: string) =>
    api<void>(`/liens/tuteurs/${idRattachement}/acceptation`, { method: 'POST' }),
  refuserTuteurLien: (idRattachement: string) =>
    api<void>(`/liens/tuteurs/${idRattachement}/refus`, { method: 'POST' }),

  orientations: () => api<OrientationVue[]>('/orientations'),
  marquerOrientationLue: (idOrientation: string) =>
    api<OrientationVue>(`/orientations/${idOrientation}/lecture`, { method: 'POST' }),
}

export function useEnfants() {
  return useQuery({ queryKey: ENFANTS_KEY, queryFn: familleApi.enfants })
}

export function useLiens() {
  return useQuery({ queryKey: LIENS_KEY, queryFn: familleApi.liens })
}

export function useOrientations() {
  return useQuery({ queryKey: ORIENTATIONS_KEY, queryFn: familleApi.orientations })
}

export function useDeclarerEnfant() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: familleApi.declarerEnfant,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ENFANTS_KEY })
      await qc.invalidateQueries({ queryKey: LIENS_KEY })
    },
  })
}

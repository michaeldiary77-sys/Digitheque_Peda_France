import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  ApprenantSuivi,
  DemandeVueParParent,
  EnfantTableau,
  EnfantVue,
  LienParente,
  MesLiens,
  OrientationVue,
  ProgressionEnfant,
  SuiviEnfant,
} from '@/shared/api/types'

export const PARENT_KEY = ['parent'] as const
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
  tableauDeBord: () => api<EnfantTableau[]>('/parent/tableau-de-bord'),
  suiviEnfant: (idEnfant: string) => api<SuiviEnfant>(`/parent/enfants/${idEnfant}/suivi`),
  retirerEnfant: (idEnfant: string) => api<void>(`/parent/enfants/${idEnfant}`, { method: 'DELETE' }),
  // Le jeton du lien reçu par e-mail voyage dans le corps, jamais dans l'adresse d'appel.
  consulterDemande: (jeton: string) =>
    api<DemandeVueParParent>('/consentements/parental/consulter', { method: 'POST', json: { jeton } }),
  deciderAccord: (jeton: string, decision: 'CONFIRME' | 'REFUSE') =>
    api<void>('/consentements/parental/decision', {
      method: 'POST',
      json: { jeton, decision, attestation_autorite_parentale: true },
    }),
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

export function useTableauDeBord() {
  return useQuery({ queryKey: [...PARENT_KEY, 'tableau-de-bord'], queryFn: familleApi.tableauDeBord })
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
    onSuccess: () => qc.invalidateQueries({ queryKey: PARENT_KEY }),
  })
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  ApprenantSuivi,
  GroupeDetail,
  GroupeResume,
  NiveauCode,
  ParcoursDetail,
  ParcoursResume,
  SuiviGroupe,
  SuiviMinimal,
  OrientationVue,
} from '@/shared/api/types'

export const GROUPES_KEY = ['groupes'] as const
export const PARCOURS_KEY = ['parcours'] as const
export const TUTEUR_APPRENANTS_KEY = ['tuteur', 'apprenants'] as const

export interface NouveauGroupePayload {
  nom: string
  niveau: NiveauCode | null
}

export interface NouvelleAffectationPayload {
  id_ressource?: string
  id_parcours?: string
  date_echeance?: string | null
  consigne?: string | null
}

export const encadrementApi = {
  groupes: () => api<GroupeResume[]>('/groupes'),
  groupe: (id: string) => api<GroupeDetail>(`/groupes/${id}`),
  creerGroupe: (payload: NouveauGroupePayload) =>
    api<GroupeDetail>('/groupes', { method: 'POST', json: payload }),
  supprimerGroupe: (id: string) => api<void>(`/groupes/${id}`, { method: 'DELETE' }),
  ajouterApprenant: (idGroupe: string, email: string) =>
    api<GroupeDetail>(`/groupes/${idGroupe}/apprenants`, { method: 'POST', json: { email } }),
  retirerApprenant: (idGroupe: string, idApprenant: string) =>
    api<void>(`/groupes/${idGroupe}/apprenants/${idApprenant}`, { method: 'DELETE' }),
  affecter: (idGroupe: string, payload: NouvelleAffectationPayload) =>
    api<GroupeDetail>(`/groupes/${idGroupe}/affectations`, { method: 'POST', json: payload }),
  retirerAffectation: (idGroupe: string, idAffectation: string) =>
    api<void>(`/groupes/${idGroupe}/affectations/${idAffectation}`, { method: 'DELETE' }),
  suivi: (idGroupe: string) => api<SuiviGroupe>(`/groupes/${idGroupe}/suivi`),

  parcours: () => api<ParcoursResume[]>('/parcours'),
  parcoursDetail: (id: string) => api<ParcoursDetail>(`/parcours/${id}`),
  creerParcours: (payload: { titre: string; description?: string | null; ressources: string[] }) =>
    api<ParcoursDetail>('/parcours', { method: 'POST', json: payload }),
  modifierParcours: (id: string, payload: { titre: string; description?: string | null }) =>
    api<ParcoursDetail>(`/parcours/${id}`, { method: 'PUT', json: payload }),
  etapesParcours: (id: string, ressources: string[]) =>
    api<ParcoursDetail>(`/parcours/${id}/etapes`, { method: 'PUT', json: { ressources } }),
  supprimerParcours: (id: string) => api<void>(`/parcours/${id}`, { method: 'DELETE' }),

  apprenantsTuteur: () => api<ApprenantSuivi[]>('/tuteur/apprenants'),
  suiviTuteur: (idApprenant: string) => api<SuiviMinimal>(`/tuteur/apprenants/${idApprenant}/suivi`),
  orientationsTuteur: (idApprenant: string) =>
    api<OrientationVue[]>(`/tuteur/apprenants/${idApprenant}/orientations`),
  orienter: (idApprenant: string, payload: { message: string; id_ressource?: string | null }) =>
    api<OrientationVue>(`/tuteur/apprenants/${idApprenant}/orientations`, { method: 'POST', json: payload }),
}

export function useGroupes() {
  return useQuery({ queryKey: GROUPES_KEY, queryFn: encadrementApi.groupes })
}

export function useParcours() {
  return useQuery({ queryKey: PARCOURS_KEY, queryFn: encadrementApi.parcours })
}

export function useApprenantsTuteur() {
  return useQuery({ queryKey: TUTEUR_APPRENANTS_KEY, queryFn: encadrementApi.apprenantsTuteur })
}

export function useCreerGroupe() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: encadrementApi.creerGroupe,
    onSuccess: () => qc.invalidateQueries({ queryKey: GROUPES_KEY }),
  })
}

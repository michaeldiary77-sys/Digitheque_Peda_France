import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, telecharger } from '@/shared/api/client'
import type { BilanPlaces, EquipeInvitee, EquipeVue, PlacesVue, RapportVue } from '@/shared/api/types'
import { toutLeCatalogue } from '@/shared/lib/ressources'

const ETABLISSEMENT_KEY = ['etablissement'] as const

export const etablissementApi = {
  equipe: () => api<EquipeVue>('/etablissement/equipe'),
  inviter: (emails: string[]) => api<EquipeInvitee>('/etablissement/equipe', { method: 'POST', json: { emails } }),
  retirer: (idMembre: string) => api<void>(`/etablissement/equipe/${idMembre}`, { method: 'DELETE' }),
  activites: async () =>
    (await toutLeCatalogue()).filter((r) => r.type_ressource === 'QUIZ' || r.type_ressource === 'EXERCICE'),
  donner: (idGroupe: string, payload: { id_ressource: string; date_echeance: string | null; consigne: string | null }) =>
    api<void>(`/etablissement/classes/${idGroupe}/affectations`, { method: 'POST', json: payload }),
  rapport: (debut: string, fin: string) => api<RapportVue>(`/etablissement/rapport?debut=${debut}&fin=${fin}`),
  rapportPdf: (debut: string, fin: string) =>
    telecharger(`/etablissement/rapport/pdf?debut=${debut}&fin=${fin}`, `rapport-${debut}-${fin}.pdf`),
  places: () => api<PlacesVue>('/etablissement/places'),
  attribuer: (email: string) =>
    api<PlacesVue['places'][number]>('/etablissement/places', { method: 'POST', json: { email } }),
  liberer: (numero: number) =>
    api<void>(`/etablissement/places/${numero}`, { method: 'DELETE' }),
  rattacherGroupe: (idGroupe: string) =>
    api<BilanPlaces>('/etablissement/groupes', { method: 'POST', json: { id_groupe: idGroupe } }),
  detacherGroupe: (idGroupe: string) =>
    api<BilanPlaces>(`/etablissement/groupes/${idGroupe}`, { method: 'DELETE' }),
}

export function usePlaces() {
  return useQuery({ queryKey: [...ETABLISSEMENT_KEY, 'places'], queryFn: etablissementApi.places, retry: false })
}

export function useEquipe() {
  return useQuery({ queryKey: [...ETABLISSEMENT_KEY, 'equipe'], queryFn: etablissementApi.equipe })
}

export function useActions() {
  const qc = useQueryClient()
  const invalider = () => qc.invalidateQueries({ queryKey: ETABLISSEMENT_KEY })
  return {
    inviter: useMutation({ mutationFn: etablissementApi.inviter, onSuccess: invalider }),
    retirer: useMutation({ mutationFn: etablissementApi.retirer, onSuccess: invalider }),
    attribuer: useMutation({ mutationFn: etablissementApi.attribuer, onSuccess: invalider }),
    liberer: useMutation({ mutationFn: etablissementApi.liberer, onSuccess: invalider }),
    rattacher: useMutation({ mutationFn: etablissementApi.rattacherGroupe, onSuccess: invalider }),
    detacher: useMutation({ mutationFn: etablissementApi.detacherGroupe, onSuccess: invalider }),
  }
}

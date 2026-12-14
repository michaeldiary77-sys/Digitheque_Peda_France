import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { BilanPlaces, PlacesVue } from '@/shared/api/types'

export const PLACES_KEY = ['etablissement', 'places'] as const

export const etablissementApi = {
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
  return useQuery({ queryKey: PLACES_KEY, queryFn: etablissementApi.places })
}

export function usePlacesActions() {
  const qc = useQueryClient()
  const invalider = () => qc.invalidateQueries({ queryKey: PLACES_KEY })
  return {
    attribuer: useMutation({ mutationFn: etablissementApi.attribuer, onSuccess: invalider }),
    liberer: useMutation({ mutationFn: etablissementApi.liberer, onSuccess: invalider }),
    rattacher: useMutation({ mutationFn: etablissementApi.rattacherGroupe, onSuccess: invalider }),
    detacher: useMutation({ mutationFn: etablissementApi.detacherGroupe, onSuccess: invalider }),
  }
}

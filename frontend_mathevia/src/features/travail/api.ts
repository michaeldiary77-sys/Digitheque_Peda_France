import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { InvitationRecue, ParcoursDetail, TravailVue } from '@/shared/api/types'

export const INVITATIONS_KEY = ['invitations'] as const
export const AFFECTATIONS_KEY = ['affectations'] as const

export const travailApi = {
  invitations: () => api<InvitationRecue[]>('/invitations'),
  accepterInvitation: (id: string) => api<void>(`/invitations/${id}/acceptation`, { method: 'POST' }),
  refuserInvitation: (id: string) => api<void>(`/invitations/${id}/refus`, { method: 'POST' }),
  ouvrir: (id: string) => api<TravailVue>(`/affectations/${id}`),
  rendre: (id: string, texte: string) => api<TravailVue>(`/affectations/${id}/copie`, { method: 'PUT', json: { texte } }),
  ajouterPage: (id: string, photo: Blob) =>
    api<TravailVue>(`/affectations/${id}/copie/pages`, { method: 'POST', body: photo, headers: { 'Content-Type': 'image/jpeg' } }),
  retirerPage: (id: string, idPage: string) => api<TravailVue>(`/affectations/${id}/copie/pages/${idPage}`, { method: 'DELETE' }),
  parcours: (id: string) => api<ParcoursDetail>(`/parcours/${id}`),
}

export function useInvitations() {
  return useQuery({ queryKey: INVITATIONS_KEY, queryFn: travailApi.invitations })
}

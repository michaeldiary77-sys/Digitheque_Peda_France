import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, telecharger } from '@/shared/api/client'
import type {
  AbonnementVue,
  AvoirVue,
  CatalogueOffres,
  CGVVue,
  FactureVue,
  MoyenPaiementVue,
  PaiementVue,
  RemboursementVue,
} from '@/shared/api/types'

export const OFFRES_KEY = ['offres'] as const
export const ABONNEMENTS_KEY = ['souscriptions'] as const
export const MOYENS_KEY = ['moyens-paiement'] as const
export const FACTURES_KEY = ['factures'] as const
export const AVOIRS_KEY = ['avoirs'] as const
export const CGV_KEY = ['cgv'] as const

export interface SouscriptionPayload {
  id_offre: string
  id_beneficiaire?: string | null
  cgv_acceptees: boolean
  version_cgv?: string | null
}

export const abonnementApi = {
  catalogue: () => api<CatalogueOffres>('/offres'),
  cgv: () => api<CGVVue>('/cgv'),
  mesAbonnements: () => api<AbonnementVue[]>('/souscriptions'),
  souscrire: (payload: SouscriptionPayload) =>
    api<AbonnementVue>('/souscriptions', { method: 'POST', json: payload }),
  annulerSouscription: (id: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/annulation`, { method: 'POST' }),
  resilier: (id: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/resiliation`, { method: 'POST' }),
  annulerResiliation: (id: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/resiliation/annulation`, { method: 'POST' }),
  changerOffre: (id: string, idOffre: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/changement-offre`, {
      method: 'POST',
      json: { id_offre: idOffre },
    }),
  annulerChangementOffre: (id: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/changement-offre/annulation`, { method: 'POST' }),
  changerMoyen: (id: string, idMoyen: string) =>
    api<AbonnementVue>(`/souscriptions/${id}/moyen-paiement`, {
      method: 'PUT',
      json: { id_moyen_paiement: idMoyen },
    }),
  retracter: (id: string) =>
    api<RemboursementVue>(`/souscriptions/${id}/retractation`, { method: 'POST' }),

  moyens: () => api<MoyenPaiementVue[]>('/moyens-paiement'),
  ajouterMoyen: (jeton: string) =>
    api<MoyenPaiementVue>('/moyens-paiement', { method: 'POST', json: { jeton } }),
  desactiverMoyen: (id: string) =>
    api<MoyenPaiementVue>(`/moyens-paiement/${id}/desactivation`, { method: 'POST' }),

  payer: (idAbonnement: string, idMoyen: string) =>
    api<PaiementVue>(`/souscriptions/${idAbonnement}/paiement`, {
      method: 'POST',
      json: { id_moyen_paiement: idMoyen },
    }),
  paiements: (idAbonnement: string) =>
    api<PaiementVue[]>(`/souscriptions/${idAbonnement}/paiements`),

  factures: () => api<FactureVue[]>('/factures'),
  facturePdf: (id: string, numero: string) =>
    telecharger(`/factures/${id}/pdf`, `${numero}.pdf`),
  avoirs: () => api<AvoirVue[]>('/avoirs'),
  avoirPdf: (id: string, numero: string) => telecharger(`/avoirs/${id}/pdf`, `${numero}.pdf`),
}

export function useCatalogueOffres() {
  return useQuery({ queryKey: OFFRES_KEY, queryFn: abonnementApi.catalogue })
}

export function useCGV() {
  return useQuery({ queryKey: CGV_KEY, queryFn: abonnementApi.cgv, retry: false })
}

export function useMesAbonnements() {
  return useQuery({ queryKey: ABONNEMENTS_KEY, queryFn: abonnementApi.mesAbonnements })
}

export function useMoyensPaiement() {
  return useQuery({ queryKey: MOYENS_KEY, queryFn: abonnementApi.moyens })
}

export function useFactures() {
  return useQuery({ queryKey: FACTURES_KEY, queryFn: abonnementApi.factures })
}

export function useAvoirs() {
  return useQuery({ queryKey: AVOIRS_KEY, queryFn: abonnementApi.avoirs })
}

/** Invalide les données touchées par une action sur l'abonnement. */
export function useInvaliderAbonnement() {
  const qc = useQueryClient()
  return async () => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: ABONNEMENTS_KEY }),
      qc.invalidateQueries({ queryKey: MOYENS_KEY }),
      qc.invalidateQueries({ queryKey: FACTURES_KEY }),
      qc.invalidateQueries({ queryKey: AVOIRS_KEY }),
      qc.invalidateQueries({ queryKey: ['session'] }),
    ])
  }
}

export function useSouscrire() {
  const invalider = useInvaliderAbonnement()
  return useMutation({ mutationFn: abonnementApi.souscrire, onSuccess: invalider })
}

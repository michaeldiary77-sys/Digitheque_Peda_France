import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, telecharger } from '@/shared/api/client'
import type { DemandeDroitVue, EtatConsentements, TypeDroit } from '@/shared/api/types'

export const CONSENTEMENTS_KEY = ['consentements'] as const
export const DROITS_KEY = ['droits-rgpd'] as const

/** Type de droit réellement demandable par l'API (l'accès se fait par export immédiat). */
export type DroitDemandable = Exclude<TypeDroit, 'ACCES'>

export function useConsentements() {
  return useQuery({ queryKey: CONSENTEMENTS_KEY, queryFn: () => api<EtatConsentements>('/consentements') })
}

export function useDroits() {
  return useQuery({ queryKey: DROITS_KEY, queryFn: () => api<DemandeDroitVue[]>('/droits-rgpd') })
}

export const rgpdApi = {
  consentements: () => api<EtatConsentements>('/consentements'),
  redonnerRgpd: () => api<EtatConsentements>('/consentements/rgpd', { method: 'POST' }),
  retirerRgpd: () => api<void>('/consentements/rgpd/retrait', { method: 'POST' }),
  demanderAccordParental: (emailParent: string) =>
    api<EtatConsentements>('/consentements/parental/demande', {
      method: 'POST',
      json: { email_parent: emailParent },
    }),
  demanderDroit: (typeDroit: DroitDemandable) =>
    api<DemandeDroitVue>('/droits-rgpd', { method: 'POST', json: { type_droit: typeDroit } }),
  // Le droit d'accès est une action tracée (POST), pas une simple lecture.
  exporterDonnees: () => telecharger('/droits-rgpd/acces', 'mes-donnees-autoped.json', 'POST'),
}

/** Mutations liées au consentement : invalident aussi la session (l'étape suivante change). */
export function useConsentementMutations() {
  const qc = useQueryClient()
  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: CONSENTEMENTS_KEY })
    await qc.invalidateQueries({ queryKey: ['session'] })
  }
  return {
    redonner: useMutation({ mutationFn: rgpdApi.redonnerRgpd, onSuccess: invalider }),
    retirer: useMutation({ mutationFn: rgpdApi.retirerRgpd, onSuccess: invalider }),
    demanderParental: useMutation({ mutationFn: rgpdApi.demanderAccordParental, onSuccess: invalider }),
  }
}

export function useDroitMutations() {
  const qc = useQueryClient()
  return {
    demander: useMutation({
      mutationFn: rgpdApi.demanderDroit,
      onSuccess: async () => qc.invalidateQueries({ queryKey: DROITS_KEY }),
    }),
  }
}

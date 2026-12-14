import { api } from '@/shared/api/client'
import type { NiveauCode, PageRessources, RessourceDetail, TypeRessource } from '@/shared/api/types'

export interface FiltresCatalogue {
  q?: string
  niveau?: NiveauCode | ''
  type_ressource?: TypeRessource | ''
  mention?: 'GRATUIT' | 'ABONNES' | ''
  limite?: number
  decalage?: number
}

export const catalogueApi = {
  list: (filtres: FiltresCatalogue = {}) => {
    const qs = new URLSearchParams()
    if (filtres.q) qs.set('q', filtres.q)
    if (filtres.niveau) qs.set('niveau', filtres.niveau)
    if (filtres.type_ressource) qs.set('type_ressource', filtres.type_ressource)
    if (filtres.mention) qs.set('mention', filtres.mention)
    if (filtres.limite) qs.set('limite', String(filtres.limite))
    if (filtres.decalage) qs.set('decalage', String(filtres.decalage))
    const suffixe = qs.toString()
    return api<PageRessources>(`/ressources${suffixe ? `?${suffixe}` : ''}`)
  },
  get: (id: string) => api<RessourceDetail>(`/ressources/${id}`),
}

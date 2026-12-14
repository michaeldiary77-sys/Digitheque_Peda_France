import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  AbonnementVue,
  AvoirVue,
  CGVResume,
  CompteVue,
  DemandeDroitAdmin,
  FactureVue,
  LitigeVue,
  MotifRemboursement,
  NatureDroits,
  OffreAdministration,
  PageComptes,
  PageJournal,
  PaiementVue,
  RemboursementVue,
  RessourceAdmin,
  StatutCompte,
  StatutRessource,
  TableauDeBord,
} from '@/shared/api/types'
import type { Role } from '@/shared/lib/roles'

export const ADMIN_COMPTES_KEY = ['admin', 'comptes'] as const
export const ADMIN_JOURNAL_KEY = ['admin', 'journal'] as const
export const ADMIN_RGPD_KEY = ['admin', 'droits-rgpd'] as const
export const ADMIN_CONTENUS_KEY = ['admin', 'ressources'] as const

export interface FiltresComptes {
  email?: string
  role?: Role | ''
  statut?: StatutCompte | ''
  limite?: number
  decalage?: number
}

export interface FiltresJournal {
  action?: string
  type_evenement?: string
  limite?: number
  decalage?: number
}

export interface SaisieOffrePayload {
  code: string
  libelle: string
  description?: string | null
  type_titulaire: 'PARTICULIER' | 'ETABLISSEMENT'
  periodicite: 'MENSUELLE' | 'ANNUELLE'
  nombre_places: number
  prix_ht_centimes: number
  taux_tva: number
}

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== '') p.set(k, String(v))
  }
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const adminApi = {
  comptes: (filtres: FiltresComptes = {}) =>
    api<PageComptes>(`/admin/comptes${qs({ email: filtres.email, role: filtres.role, statut: filtres.statut, limite: filtres.limite, decalage: filtres.decalage })}`),
  compte: (id: string) => api<CompteVue>(`/admin/comptes/${id}`),
  changerRole: (id: string, role: Role, motif?: string | null) =>
    api<CompteVue>(`/admin/comptes/${id}/role`, { method: 'PUT', json: { role, motif: motif || null } }),
  changerStatut: (id: string, action: 'SUSPENDRE' | 'REACTIVER', motif?: string | null) =>
    api<CompteVue>(`/admin/comptes/${id}/statut`, { method: 'POST', json: { action, motif: motif || null } }),

  journal: (filtres: FiltresJournal = {}) =>
    api<PageJournal>(`/admin/journal${qs({ action: filtres.action, type_evenement: filtres.type_evenement, limite: filtres.limite, decalage: filtres.decalage })}`),

  droitsRgpd: (statut?: 'ENREGISTREE' | 'TRAITEE') => api<DemandeDroitAdmin[]>(`/admin/droits-rgpd${qs({ statut })}`),
  traiterDroit: (id: string) => api<DemandeDroitAdmin>(`/admin/droits-rgpd/${id}/traiter`, { method: 'POST' }),

  ressources: (statut: StatutRessource = 'VALIDE') => api<RessourceAdmin[]>(`/admin/ressources${qs({ statut })}`),
  droitsAuteur: (id: string, payload: { nature: NatureDroits; titulaire: string; licence: string; justificatif?: string | null }) =>
    api<RessourceAdmin>(`/admin/ressources/${id}/droits-auteur`, { method: 'PUT', json: payload }),
  publier: (id: string) => api<RessourceAdmin>(`/admin/ressources/${id}/publication`, { method: 'POST' }),

  tableauDeBord: () => api<TableauDeBord>('/admin/tableau-de-bord'),
  offres: () => api<OffreAdministration[]>('/admin/offres'),
  creerOffre: (payload: SaisieOffrePayload) =>
    api<OffreAdministration>('/admin/offres', { method: 'POST', json: payload }),
  basculerOffre: (id: string, action: 'activation' | 'desactivation') =>
    api<OffreAdministration>(`/admin/offres/${id}/${action}`, { method: 'POST' }),
  abonnements: () => api<AbonnementVue[]>('/admin/abonnements'),
  paiements: () => api<PaiementVue[]>('/admin/paiements'),
  factures: () => api<FactureVue[]>('/admin/factures'),
  remboursements: () => api<RemboursementVue[]>('/admin/remboursements'),
  avoirs: () => api<AvoirVue[]>('/admin/avoirs'),
  rembourser: (
    idPaiement: string,
    payload: { montant_centimes?: number | null; motif: MotifRemboursement; commentaire?: string | null },
  ) => api<RemboursementVue>(`/admin/paiements/${idPaiement}/remboursement`, { method: 'POST', json: payload }),
  litiges: () => api<LitigeVue[]>('/admin/litiges'),
  ouvrirLitige: (payload: { id_paiement: string; reference_prestataire: string; motif: string; montant_centimes: number }) =>
    api<LitigeVue>('/admin/litiges', { method: 'POST', json: payload }),
  cloturerLitige: (id: string, issue: 'GAGNE' | 'PERDU') =>
    api<LitigeVue>(`/admin/litiges/${id}/cloture`, { method: 'POST', json: { issue } }),
  cgv: () => api<CGVResume[]>('/admin/cgv'),
  publierCgv: (payload: { version: string; contenu: string; juriste: string; date_validation_juridique: string }) =>
    api<CGVResume>('/admin/cgv', { method: 'POST', json: payload }),
}

export function useAdminComptes(filtres: FiltresComptes) {
  return useQuery({ queryKey: [...ADMIN_COMPTES_KEY, filtres], queryFn: () => adminApi.comptes(filtres) })
}

export function useAdminJournal(filtres: FiltresJournal) {
  return useQuery({ queryKey: [...ADMIN_JOURNAL_KEY, filtres], queryFn: () => adminApi.journal(filtres) })
}

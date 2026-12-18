import { api } from '@/shared/api/client'
import type {
  BattleVue,
  ClassementNiveau,
  EspaceBattles,
  QuestionBattleVue,
  ReponseBattleFormulaire,
  RetourBattle,
} from '@/shared/api/types'

export const BATTLES_KEY = ['battles'] as const

export const battleApi = {
  espace: () => api<EspaceBattles>('/battles'),
  participer: () => api<{ pseudonyme: string }>('/battles/joueur', { method: 'POST' }),
  quitter: () => api<void>('/battles/joueur', { method: 'DELETE' }),
  classement: () => api<ClassementNiveau>('/battles/classement'),
  duel: (prive: boolean) => api<BattleVue>('/battles/duels', { method: 'POST', json: { prive } }),
  parCode: (code: string) => api<BattleVue>('/battles/code', { method: 'POST', json: { code } }),
  rejoindre: (id: string) => api<BattleVue>(`/battles/${id}/participation`, { method: 'POST' }),
  lire: (id: string) => api<BattleVue>(`/battles/${id}`),
  question: (id: string) => api<QuestionBattleVue>(`/battles/${id}/question`, { method: 'POST' }),
  repondre: (id: string, reponse: ReponseBattleFormulaire) =>
    api<RetourBattle>(`/battles/${id}/reponses`, { method: 'POST', json: reponse }),
  deClasse: (idGroupe: string) => api<BattleVue[]>(`/groupes/${idGroupe}/battles`),
  lancerEnClasse: (idGroupe: string, payload: { id_ressource: string; equipes: boolean; jours: number }) =>
    api<BattleVue>(`/groupes/${idGroupe}/battles`, { method: 'POST', json: payload }),
  cloturer: (idGroupe: string, id: string) =>
    api<BattleVue>(`/groupes/${idGroupe}/battles/${id}/cloture`, { method: 'POST' }),
}

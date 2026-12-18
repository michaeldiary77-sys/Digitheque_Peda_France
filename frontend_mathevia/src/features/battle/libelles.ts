import type { BattleVue } from '@/shared/api/types'

export function titreBattle(b: BattleVue): string {
  if (b.format === 'DUEL') return b.code ? `Duel avec un camarade (code ${b.code})` : 'Duel'
  return `${b.titre}${b.classe ? ` · ${b.classe}` : ''}${b.format === 'EQUIPES' ? ' (en équipes)' : ''}`
}

/** Résultat d'une Battle terminée, vu par l'élève. */
export function issue(b: BattleVue): string {
  if (b.victoire === null) return b.joueurs < 2 ? 'Sans adversaire' : 'Pas de vainqueur'
  return b.victoire ? 'Gagnée' : 'Perdue'
}

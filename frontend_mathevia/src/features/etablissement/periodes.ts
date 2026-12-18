import { jourLocal } from '@/features/encadrement/dates'

/** Jours « AAAA-MM-JJ », bornes comprises. */
export interface Periode { debut: string; fin: string }

export function derniersJours(jours: number, aujourdhui = new Date()): Periode {
  const debut = new Date(aujourdhui)
  debut.setDate(debut.getDate() - jours + 1)
  return { debut: jourLocal(debut.toISOString()), fin: jourLocal(aujourdhui.toISOString()) }
}

/** Depuis le 1er septembre. */
export function depuisLaRentree(aujourdhui = new Date()): Periode {
  const annee = aujourdhui.getFullYear() - (aujourdhui.getMonth() < 8 ? 1 : 0)
  return { debut: `${annee}-09-01`, fin: jourLocal(aujourdhui.toISOString()) }
}

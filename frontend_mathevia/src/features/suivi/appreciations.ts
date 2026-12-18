import type { AppreciationCopie, Appreciations, Critere, Maitrise } from '@/shared/api/types'

export const MAITRISE_LABELS: Record<Maitrise, string> = { A_RENFORCER: 'À renforcer', EN_COURS: 'En cours', ACQUISE: 'Acquise' }
export const APPRECIATION_LABELS: Record<AppreciationCopie, string> = { A_REVOIR: 'À revoir', ASSEZ_BIEN: 'Assez bien', BIEN: 'Bien' }
export const CRITERE_LABELS: Record<Critere, string> = { RAISONNEMENT: 'Raisonnement', REDACTION: 'Rédaction', CALCULS: 'Calculs' }

/** Champs d'une copie, dans l'ordre d'affichage. */
export const CRITERES: { champ: keyof Appreciations; libelle: string }[] = [
  { champ: 'raisonnement', libelle: CRITERE_LABELS.RAISONNEMENT },
  { champ: 'redaction', libelle: CRITERE_LABELS.REDACTION },
  { champ: 'calculs', libelle: CRITERE_LABELS.CALCULS },
]
export const tonAppreciation = (a: AppreciationCopie) => (a === 'BIEN' ? 'ok' : a === 'A_REVOIR' ? 'danger' : 'brand')

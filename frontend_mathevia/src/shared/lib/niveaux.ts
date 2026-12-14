// Niveaux scolaires : codes de l'API (NiveauScolaire), libellés d'affichage et cycle dérivé.
export const NIVEAUX = [
  'CP',
  'CE1',
  'CE2',
  'CM1',
  'CM2',
  '6E',
  '5E',
  '4E',
  '3E',
  '2NDE',
  '1RE',
  'TERMINALE',
  'POST_BAC',
] as const
export type Niveau = (typeof NIVEAUX)[number]
export type Cycle = 'Cycle 2' | 'Cycle 3' | 'Cycle 4' | 'Lycée' | 'Supérieur'

/** Libellés affichés dans l'interface (les codes restent ceux de l'API). */
export const NIVEAU_LABELS: Record<Niveau, string> = {
  CP: 'CP',
  CE1: 'CE1',
  CE2: 'CE2',
  CM1: 'CM1',
  CM2: 'CM2',
  '6E': '6e',
  '5E': '5e',
  '4E': '4e',
  '3E': '3e',
  '2NDE': '2de',
  '1RE': '1re',
  TERMINALE: 'Terminale',
  POST_BAC: 'Post-bac',
}

export function libelleNiveau(code: string | null | undefined): string {
  return code && code in NIVEAU_LABELS ? NIVEAU_LABELS[code as Niveau] : (code ?? '—')
}

/** Cycle dérivé du niveau (formulaire 1) : non stocké, calculé. */
export function cycleDuNiveau(niveau: Niveau): Cycle {
  if (['CP', 'CE1', 'CE2'].includes(niveau)) return 'Cycle 2'
  if (['CM1', 'CM2', '6E'].includes(niveau)) return 'Cycle 3'
  if (['5E', '4E', '3E'].includes(niveau)) return 'Cycle 4'
  if (['2NDE', '1RE', 'TERMINALE'].includes(niveau)) return 'Lycée'
  return 'Supérieur'
}

export const SEUIL_CONSENTEMENT_PARENTAL = 15 // H4 (provisoire) : RGPD, avant 15 ans

export function calculerAge(dateNaissance: Date, aujourdhui = new Date()): number {
  let age = aujourdhui.getFullYear() - dateNaissance.getFullYear()
  const anniversairePasse =
    aujourdhui.getMonth() > dateNaissance.getMonth() ||
    (aujourdhui.getMonth() === dateNaissance.getMonth() && aujourdhui.getDate() >= dateNaissance.getDate())
  if (!anniversairePasse) age -= 1
  return age
}

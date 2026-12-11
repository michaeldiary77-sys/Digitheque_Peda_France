// Propositions à valider avec le programme officiel (H14, Q-22).
// À terme, ces listes viendront de l'API ; cette constante sert de valeur de repli.
export const NIVEAUX = ['CP', 'CE1', 'CE2', 'CM1', 'CM2', '6e', '5e', '4e', '3e', '2nde', '1re', 'Terminale', 'Post-bac'] as const
export type Niveau = (typeof NIVEAUX)[number]
export type Cycle = 'Cycle 2' | 'Cycle 3' | 'Cycle 4' | 'Lycée' | 'Supérieur'

/** Cycle dérivé du niveau (formulaire 1) : non stocké, calculé. */
export function cycleDuNiveau(niveau: Niveau): Cycle {
  if (['CP', 'CE1', 'CE2'].includes(niveau)) return 'Cycle 2'
  if (['CM1', 'CM2', '6e'].includes(niveau)) return 'Cycle 3'
  if (['5e', '4e', '3e'].includes(niveau)) return 'Cycle 4'
  if (['2nde', '1re', 'Terminale'].includes(niveau)) return 'Lycée'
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

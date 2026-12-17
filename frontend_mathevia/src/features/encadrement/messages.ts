import type { ResultatInvitation } from '@/shared/api/types'

export const RESULTAT_INVITATION_LABELS: Record<ResultatInvitation, string> = {
  ENVOYEE: 'invitation envoyée',
  EMAIL_NON_ENVOYE: "l'e-mail n'est pas parti, réessayez",
  DEJA_MEMBRE: 'déjà dans la classe',
  DEJA_INVITEE: "déjà invité aujourd'hui",
  REFUSEE: "l'élève a refusé ; annulez l'invitation pour en refaire une",
}

const ADRESSE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

/** Adresses collées depuis une liste : une par ligne, ou séparées par virgule, point-virgule ou espace. */
export function lireAdresses(saisie: string): { adresses: string[]; invalides: string[] } {
  const toutes = [...new Set(saisie.split(/[\s,;]+/).map((a) => a.trim().toLowerCase()).filter(Boolean))]
  return { adresses: toutes.filter((a) => ADRESSE.test(a)), invalides: toutes.filter((a) => !ADRESSE.test(a)) }
}

export const messageErreur = (e: unknown, defaut: string) => (e instanceof Error && e.message ? e.message : defaut)

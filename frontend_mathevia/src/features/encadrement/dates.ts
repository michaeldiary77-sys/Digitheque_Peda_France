/** Jour choisi → fin de cette journée, heure locale. */
export const finDeJournee = (jour: string) => (jour ? new Date(`${jour}T23:59:59`).toISOString() : null)

/** Date de l'API → « AAAA-MM-JJ » local, pour un champ de type date. */
export function jourLocal(date: string | null): string {
  if (!date) return ''
  const d = new Date(date)
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
}

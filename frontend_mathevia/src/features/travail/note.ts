import type { DecimalLike } from '@/shared/api/types'

/** « 14.50 » (API) → « 14,5 ». */
export const noteSaisie = (note: DecimalLike | null) => (note === null ? '' : String(Number(note)).replace('.', ','))
export const noteSur20 = (note: DecimalLike) => `${noteSaisie(note)}/20`

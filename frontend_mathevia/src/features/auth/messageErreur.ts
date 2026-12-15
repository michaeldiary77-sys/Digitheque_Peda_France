import { ApiError } from '@/shared/api/client'

/** Message du backend (en français) quand il y en a un, sinon un message générique. */
export const messageErreur = (err: unknown, defaut: string) =>
  err instanceof ApiError && err.message && !err.message.startsWith('Erreur API') ? err.message : defaut

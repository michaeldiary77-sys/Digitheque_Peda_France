import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError } from '@/shared/api/client'
import type { EtatCompte } from '@/shared/api/types'
import { authApi } from './api'

export const SESSION_KEY = ['session'] as const

/** Compte courant. `data === null` => visiteur non connecté. */
export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: async (): Promise<EtatCompte | null> => {
      try {
        return await authApi.etat()
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null
        throw e
      }
    },
    staleTime: 30_000,
    retry: false,
  })
}

/** Enregistre le compte renvoyé par la connexion ou l'inscription, sans le redemander au serveur. */
export function useOuvrirSession() {
  const qc = useQueryClient()
  return async (compte: EtatCompte) => {
    await qc.cancelQueries({ queryKey: SESSION_KEY }) // une lecture « visiteur » en cours ne doit pas l'écraser
    qc.setQueryData(SESSION_KEY, compte)
  }
}

export function useInvalidateSession() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: SESSION_KEY })
}

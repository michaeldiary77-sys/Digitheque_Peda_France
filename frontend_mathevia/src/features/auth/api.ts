import { api } from '@/shared/api/client'
import type { Utilisateur } from '@/shared/api/types'
import type { Role } from '@/shared/lib/roles'

export interface InscriptionPayload {
  email: string
  motDePasse: string
  nom: string
  prenom: string
  role: Role
  consentementRgpd: true // C1 : sans accord, la création s'arrête
}

export const authApi = {
  me: () => api<Utilisateur>('/auth/me'),
  login: (email: string, motDePasse: string) => api<Utilisateur>('/auth/login', { method: 'POST', json: { email, motDePasse } }),
  logout: () => api<void>('/auth/logout', { method: 'POST' }),
  register: (p: InscriptionPayload) => api<Utilisateur>('/auth/register', { method: 'POST', json: p }),
  demanderReset: (email: string) => api<void>('/auth/password-reset', { method: 'POST', json: { email } }),
  confirmerReset: (token: string, motDePasse: string) => api<void>('/auth/password-reset/confirm', { method: 'POST', json: { token, motDePasse } }),
}

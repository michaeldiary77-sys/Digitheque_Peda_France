// Client HTTP minimal. La session vit dans un cookie HttpOnly posé par FastAPI :
// on n'y touche jamais depuis JavaScript (jeton jamais stocké côté navigateur, C68).
import type { DecisionAcces, MotifRefus } from '@/shared/api/types'

const CODES_REFUS = new Set<MotifRefus>([
  'CONNEXION_REQUISE',
  'COMPTE_NON_ACTIF',
  'ABONNEMENT_REQUIS',
  'ABONNEMENT_SUSPENDU',
  'CONSENTEMENT_PARENTAL_REQUIS',
  'EVALUATION_EN_COURS',
  'QUOTA_ATTEINT',
])

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
    /** Code métier renvoyé dans X-Code-Acces, X-Code-Eligibilite ou X-Code-Refus. */
    public code?: string,
    message?: string,
  ) {
    super(message ?? messageDe(detail) ?? `Erreur API ${status}`)
  }
}

/** Message lisible d'un corps d'erreur FastAPI (`detail` chaîne, objet ou liste 422). */
export function messageDe(detail: unknown): string | undefined {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (item && typeof item === 'object' && 'msg' in item ? String(item.msg) : null))
      .filter(Boolean)
    if (messages.length) return messages.join(' · ')
  }
  if (detail && typeof detail === 'object' && 'message' in detail) return String(detail.message)
  return undefined
}

const BASE = '/api'

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init
  const res = await fetch(`${BASE}${path}`, {
    credentials: 'include',
    ...rest,
    headers: {
      Accept: 'application/json',
      ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...headers,
    },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const code =
      res.headers.get('X-Code-Acces') ??
      res.headers.get('X-Code-Eligibilite') ??
      res.headers.get('X-Code-Refus') ??
      undefined
    throw new ApiError(res.status, body?.detail ?? body, code ?? undefined, messageDe(body?.detail))
  }
  return body as T
}

/** Télécharge un fichier protégé (PDF, export) avec le cookie de session. */
export async function telecharger(path: string, nomFichier: string, method: 'GET' | 'POST' = 'GET'): Promise<void> {
  const res = await fetch(`${BASE}${path}`, { credentials: 'include', method })
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nomFichier
  a.click()
  URL.revokeObjectURL(url)
}

/** Si l'API a refusé l'accès (401/403), le convertit en décision affichable. */
export function toDecision(e: unknown): DecisionAcces | null {
  if (!(e instanceof ApiError)) return null
  if (e.status !== 401 && e.status !== 403) return null
  const motif = e.code && CODES_REFUS.has(e.code as MotifRefus) ? (e.code as MotifRefus) : undefined
  return {
    autorise: false,
    message: e.message || 'Accès refusé.',
    motifRefus: motif,
    code: e.code,
  }
}

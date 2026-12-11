// Client HTTP minimal. La session vit dans un cookie HttpOnly posé par FastAPI :
// on n'y touche jamais depuis JavaScript (jeton jamais stocké côté navigateur, C68).
export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
    message?: string,
  ) {
    super(message ?? `Erreur API ${status}`)
  }
}

const BASE = '/api'

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init
  const res = await fetch(`${BASE}${path}`, {
    credentials: 'include',
    ...rest,
    headers: { Accept: 'application/json', ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}), ...headers },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, body?.detail ?? body)
  return body as T
}

import type { DecisionAcces } from '@/shared/api/types'

/** Si l'API a refusé l'accès avec un motif (403), le convertit en décision affichable. */
export function toDecision(e: unknown): DecisionAcces | null {
  if (!(e instanceof ApiError) || e.status !== 403) return null
  const d = e.detail as Partial<DecisionAcces> | null
  if (!d || typeof d !== 'object' || !d.motifRefus) return null
  return { autorise: false, message: d.message ?? 'Accès refusé.', motifRefus: d.motifRefus }
}

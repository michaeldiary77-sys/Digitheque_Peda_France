import { api } from '@/shared/api/client'
import type { Resource } from '@/shared/api/types'

export const resourcesApi = {
  list: (params: { niveau?: string; q?: string }) => {
    const qs = new URLSearchParams()
    if (params.niveau) qs.set('niveau', params.niveau)
    if (params.q) qs.set('q', params.q)
    return api<Resource[]>(`/ressources?${qs.toString()}`)
  },
  get: (id: string) => api<Resource>(`/ressources/${id}`),
}

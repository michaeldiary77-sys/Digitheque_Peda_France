import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { NotionProgress } from '@/shared/api/types'

export function useProgression() {
  return useQuery({ queryKey: ['progression'], queryFn: () => api<NotionProgress[]>('/progression') })
}

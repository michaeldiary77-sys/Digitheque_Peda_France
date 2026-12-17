import type { TravailVue } from '@/shared/api/types'

export const PAGES_MAX = 8
export const adressesPages = (t: TravailVue) => t.pages.map((p) => `/api/affectations/${t.id_affectation}/copie/pages/${p}`)

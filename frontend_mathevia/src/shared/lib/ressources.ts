import { api } from '@/shared/api/client'
import type { PageRessources, RessourceResume } from '@/shared/api/types'
import { libelleNiveau, NIVEAUX } from './niveaux'

/** Tout le catalogue en une fois, pour les listes où l'on choisit une ressource. */
export const toutLeCatalogue = async () => (await api<PageRessources>('/ressources?limite=500')).ressources

/** Ressources rangées par niveau, dans l'ordre de la scolarité ; `premier` passe devant. */
export function parNiveau(ressources: RessourceResume[], premier?: string | null) {
  const rang = (code: string) => (code === premier ? -1 : (NIVEAUX as readonly string[]).indexOf(code))
  return [...new Set(ressources.map((r) => r.niveau.code as string))]
    .sort((a, b) => rang(a) - rang(b))
    .map((code) => ({ code, libelle: libelleNiveau(code), ressources: ressources.filter((r) => r.niveau.code === code) }))
}

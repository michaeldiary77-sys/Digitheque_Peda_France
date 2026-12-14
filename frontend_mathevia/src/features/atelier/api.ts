import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, telecharger } from '@/shared/api/client'
import type {
  BrouillonDetail,
  BrouillonResume,
  CompilationVue,
  DecisionRelecture,
  DecisionVue,
  NiveauCode,
  QuizConception,
  RessourceARelire,
  RessourceARelireDetail,
  TypeConception,
  TypeQuestion,
  VersionDetail,
} from '@/shared/api/types'

export const CONCEPTION_KEY = ['conception', 'ressources'] as const
export const RELECTURE_KEY = ['relecture', 'ressources'] as const

export interface NouveauBrouillonPayload {
  type_ressource: TypeConception
  titre: string
  resume: string
  niveau: NiveauCode
  notions: string[]
  contenu_latex: string
  commentaire?: string | null
  acces?: 'PUBLIC' | 'CONNECTE' | 'ABONNE'
  licence?: string
  source?: string | null
  objectif?: string | null
  etapes?: string[]
}

export interface NouveauQuizPayload {
  titre: string
  resume: string
  niveau: NiveauCode
  notions: string[]
  acces?: 'PUBLIC' | 'CONNECTE' | 'ABONNE'
  licence?: string
  source?: string | null
  duree_minutes?: number | null
}

export interface NouvelleQuestionPayload {
  type_question: TypeQuestion
  enonce: string
  options?: string[] | null
  bonnes_reponses?: number[] | null
  valeur_attendue?: string | null
  tolerance?: string | null
  reponse_modele?: string | null
  explication?: string | null
  points?: string
}

export const conceptionApi = {
  ressources: () => api<BrouillonResume[]>('/conception/ressources'),
  ressource: (id: string) => api<BrouillonDetail>(`/conception/ressources/${id}`),
  creer: (payload: NouveauBrouillonPayload) =>
    api<BrouillonDetail>('/conception/ressources', { method: 'POST', json: payload }),
  aligner: (id: string, niveau: NiveauCode, notions: string[]) =>
    api<BrouillonDetail>(`/conception/ressources/${id}/alignement`, { method: 'PUT', json: { niveau, notions } }),
  nouvelleVersion: (id: string, contenu_latex: string, commentaire?: string | null) =>
    api<VersionDetail>(`/conception/ressources/${id}/versions`, {
      method: 'POST',
      json: { contenu_latex, commentaire: commentaire || null },
    }),
  version: (id: string, numero: number) =>
    api<VersionDetail>(`/conception/ressources/${id}/versions/${numero}`),
  compiler: (id: string, numero: number) =>
    api<CompilationVue>(`/conception/ressources/${id}/versions/${numero}/compilation`, { method: 'POST' }),
  soumettre: (id: string) =>
    api<BrouillonDetail>(`/conception/ressources/${id}/soumission`, { method: 'POST' }),
  pdf: (idCompilation: string) => telecharger(`/conception/compilations/${idCompilation}/pdf`, 'document.pdf'),

  quiz: (id: string) => api<QuizConception>(`/conception/quiz/${id}`),
  creerQuiz: (payload: NouveauQuizPayload) => api<QuizConception>('/conception/quiz', { method: 'POST', json: payload }),
  ajouterQuestion: (id: string, payload: NouvelleQuestionPayload) =>
    api<QuizConception>(`/conception/quiz/${id}/questions`, { method: 'POST', json: payload }),
  supprimerQuestion: (id: string, idQuestion: string) =>
    api<QuizConception>(`/conception/quiz/${id}/questions/${idQuestion}`, { method: 'DELETE' }),
  verifierQuiz: (id: string) => api<QuizConception>(`/conception/quiz/${id}/verification`, { method: 'POST' }),
  soumettreQuiz: (id: string) => api<QuizConception>(`/conception/quiz/${id}/soumission`, { method: 'POST' }),

  aRelire: () => api<RessourceARelire[]>('/relecture/ressources'),
  aRelireDetail: (id: string) => api<RessourceARelireDetail>(`/relecture/ressources/${id}`),
  decider: (id: string, decision: DecisionRelecture, motif?: string | null) =>
    api<DecisionVue>(`/relecture/ressources/${id}/decision`, { method: 'POST', json: { decision, motif: motif || null } }),
  pdfRelecture: (id: string) => telecharger(`/relecture/ressources/${id}/pdf`, 'a-relire.pdf'),
}

export function useMesRessources() {
  return useQuery({ queryKey: CONCEPTION_KEY, queryFn: conceptionApi.ressources })
}

export function useRessourcesARelire() {
  return useQuery({ queryKey: RELECTURE_KEY, queryFn: conceptionApi.aRelire })
}

export function useCreerBrouillon() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: conceptionApi.creer,
    onSuccess: () => qc.invalidateQueries({ queryKey: CONCEPTION_KEY }),
  })
}

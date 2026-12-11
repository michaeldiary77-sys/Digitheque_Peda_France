// Types écrits à la main TANT QUE le schéma OpenAPI n'est pas disponible.
// Une fois FastAPI en place : `npm run api:types` génère schema.d.ts, puis on remplace ces types par ceux du schéma.
import type { Role, StatutCompte } from '@/shared/lib/roles'

export interface Utilisateur {
  id: string
  email: string
  nom: string
  prenom: string
  role: Role
  statutCompte: StatutCompte
  /** Dérivé côté serveur : la ligne de profil du rôle courant existe (C66). */
  profilComplet: boolean
  /** Niveau scolaire de l'apprenant (profil). */
  niveau?: string
}

/** Résultat des contrôles d'accès (diagramme 7c, C56). */
export type MotifRefus = 'CONNEXION_REQUISE' | 'ABONNEMENT_REQUIS' | 'QUOTA_ATTEINT' | 'EVALUATION_EN_COURS'
export interface DecisionAcces {
  autorise: boolean
  message: string
  motifRefus?: MotifRefus
}

// ---- Quiz
export type ModeQuiz = 'ENTRAINEMENT' | 'EVALUATION'
export interface QuizSummary { id: string; titre: string; niveau: string; nbQuestions: number; disponible: boolean }
export interface AttemptState {
  id: string
  quizId: string
  titre: string
  mode: ModeQuiz
  index: number
  total: number
  question: { enonce: string; options: string[] }
}
export interface AnswerResult { done: boolean; attemptId: string }
export interface QuizResult {
  titre: string
  score: number
  total: number
  items: { enonce: string; votre: string | null; bonne: string; explication: string; juste: boolean }[]
}

// ---- Assistant IA
export interface AssistantAnswer { id: string; reponse: string; sources: string[]; restant: number }
export interface Quota { restant: number; total: number }

// ---- Progression et ressources
export interface NotionProgress { notion: string; pourcentage: number }
export interface Resource { id: string; titre: string; niveau: string; type: string; gratuit: boolean; contenu?: string }

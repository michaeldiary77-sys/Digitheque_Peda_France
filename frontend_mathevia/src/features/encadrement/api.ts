import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type {
  Appreciations,
  ApprenantSuivi,
  ContenuDetail,
  ContenuResume,
  CopieDetail,
  CopieRecue,
  EtablissementEnseignant,
  GroupeDetail,
  GroupeResume,
  InvitationsEnvoyees,
  NiveauCode,
  ParcoursDetail,
  ParcoursResume,
  SuiviEleve,
  SuiviGroupe,
  SuiviMinimal,
  OrientationVue,
  TypeContenu,
  TypeQuestion,
} from '@/shared/api/types'

export const GROUPES_KEY = ['groupes'] as const
export const PARCOURS_KEY = ['parcours'] as const
export const TUTEUR_APPRENANTS_KEY = ['tuteur', 'apprenants'] as const

export const CONTENUS_KEY = ['contenus'] as const
export const COPIES_KEY = ['copies'] as const

export interface NouveauGroupePayload {
  nom: string
  niveau: NiveauCode | null
}

export interface NouvelleAffectationPayload {
  id_ressource?: string
  id_parcours?: string
  date_echeance?: string | null
  consigne?: string | null
}

export interface ContenuPayload {
  type_ressource: TypeContenu
  titre: string
  resume: string
  niveau: NiveauCode
  notions: string[]
  texte: string | null
  indication: string | null
  corrige: string | null
  duree_minutes: number | null
}

export interface QuestionPayload {
  type_question: TypeQuestion
  enonce: string
  options: string[] | null
  bonnes_reponses: number[] | null
  valeur_attendue: string | null
  tolerance: string | null
  explication: string | null
  points: string
}

export interface CorrectionPayload extends Appreciations {
  note: string | null
  commentaire: string | null
}

export const encadrementApi = {
  groupes: () => api<GroupeResume[]>('/groupes'),
  groupe: (id: string) => api<GroupeDetail>(`/groupes/${id}`),
  creerGroupe: (payload: NouveauGroupePayload) =>
    api<GroupeDetail>('/groupes', { method: 'POST', json: payload }),
  modifierGroupe: (id: string, payload: NouveauGroupePayload) =>
    api<GroupeDetail>(`/groupes/${id}`, { method: 'PUT', json: payload }),
  supprimerGroupe: (id: string) => api<void>(`/groupes/${id}`, { method: 'DELETE' }),
  inviter: (idGroupe: string, emails: string[]) =>
    api<InvitationsEnvoyees>(`/groupes/${idGroupe}/invitations`, { method: 'POST', json: { emails } }),
  annulerInvitation: (idGroupe: string, idInvitation: string) =>
    api<void>(`/groupes/${idGroupe}/invitations/${idInvitation}`, { method: 'DELETE' }),
  retirerApprenant: (idGroupe: string, idApprenant: string) =>
    api<void>(`/groupes/${idGroupe}/apprenants/${idApprenant}`, { method: 'DELETE' }),
  affecter: (idGroupe: string, payload: NouvelleAffectationPayload) =>
    api<GroupeDetail>(`/groupes/${idGroupe}/affectations`, { method: 'POST', json: payload }),
  modifierAffectation: (idGroupe: string, idAffectation: string, payload: { date_echeance: string | null; consigne: string | null }) =>
    api<GroupeDetail>(`/groupes/${idGroupe}/affectations/${idAffectation}`, { method: 'PUT', json: payload }),
  retirerAffectation: (idGroupe: string, idAffectation: string) =>
    api<void>(`/groupes/${idGroupe}/affectations/${idAffectation}`, { method: 'DELETE' }),
  suiviEleve: (idGroupe: string, idApprenant: string) =>
    api<SuiviEleve>(`/enseignant/classes/${idGroupe}/eleves/${idApprenant}`),
  suivi: (idGroupe: string) => api<SuiviGroupe>(`/groupes/${idGroupe}/suivi`),

  etablissements: () => api<EtablissementEnseignant[]>('/enseignant/etablissements'),
  rejoindreEtablissement: (idMembre: string) => api<void>(`/enseignant/etablissements/${idMembre}/acceptation`, { method: 'POST' }),
  refuserEtablissement: (idMembre: string) => api<void>(`/enseignant/etablissements/${idMembre}/refus`, { method: 'POST' }),
  quitterEtablissement: (idMembre: string) => api<void>(`/enseignant/etablissements/${idMembre}`, { method: 'DELETE' }),

  contenus: () => api<ContenuResume[]>('/enseignant/contenus'),
  contenu: (id: string) => api<ContenuDetail>(`/enseignant/contenus/${id}`),
  creerContenu: (payload: ContenuPayload) =>
    api<ContenuDetail>('/enseignant/contenus', { method: 'POST', json: payload }),
  modifierContenu: (id: string, payload: ContenuPayload) =>
    api<ContenuDetail>(`/enseignant/contenus/${id}`, { method: 'PUT', json: payload }),
  supprimerContenu: (id: string) => api<void>(`/enseignant/contenus/${id}`, { method: 'DELETE' }),
  ajouterQuestion: (id: string, payload: QuestionPayload) =>
    api<ContenuDetail>(`/enseignant/contenus/${id}/questions`, { method: 'POST', json: payload }),
  modifierQuestion: (id: string, idQuestion: string, payload: QuestionPayload) =>
    api<ContenuDetail>(`/enseignant/contenus/${id}/questions/${idQuestion}`, { method: 'PUT', json: payload }),
  supprimerQuestion: (id: string, idQuestion: string) =>
    api<ContenuDetail>(`/enseignant/contenus/${id}/questions/${idQuestion}`, { method: 'DELETE' }),
  ordreQuestions: (id: string, questions: string[]) =>
    api<ContenuDetail>(`/enseignant/contenus/${id}/ordre`, { method: 'PUT', json: { questions } }),

  copies: () => api<CopieRecue[]>('/enseignant/copies'),
  copie: (id: string) => api<CopieDetail>(`/enseignant/copies/${id}`),
  corriger: (id: string, payload: CorrectionPayload) =>
    api<CopieDetail>(`/enseignant/copies/${id}/correction`, { method: 'PUT', json: payload }),

  parcours: () => api<ParcoursResume[]>('/parcours'),
  parcoursDetail: (id: string) => api<ParcoursDetail>(`/parcours/${id}`),
  creerParcours: (payload: { titre: string; description?: string | null; ressources: string[] }) =>
    api<ParcoursDetail>('/parcours', { method: 'POST', json: payload }),
  modifierParcours: (id: string, payload: { titre: string; description?: string | null }) =>
    api<ParcoursDetail>(`/parcours/${id}`, { method: 'PUT', json: payload }),
  etapesParcours: (id: string, ressources: string[]) =>
    api<ParcoursDetail>(`/parcours/${id}/etapes`, { method: 'PUT', json: { ressources } }),
  supprimerParcours: (id: string) => api<void>(`/parcours/${id}`, { method: 'DELETE' }),

  apprenantsTuteur: () => api<ApprenantSuivi[]>('/tuteur/apprenants'),
  demanderSuivi: (email: string) =>
    api<ApprenantSuivi[]>('/tuteur/apprenants', { method: 'POST', json: { email } }),
  arreterSuivi: (idApprenant: string) => api<void>(`/tuteur/apprenants/${idApprenant}`, { method: 'DELETE' }),
  suiviTuteur: (idApprenant: string) => api<SuiviMinimal>(`/tuteur/apprenants/${idApprenant}/suivi`),
  orientationsTuteur: (idApprenant: string) =>
    api<OrientationVue[]>(`/tuteur/apprenants/${idApprenant}/orientations`),
  orienter: (idApprenant: string, payload: { message: string; id_ressource?: string | null }) =>
    api<OrientationVue>(`/tuteur/apprenants/${idApprenant}/orientations`, { method: 'POST', json: payload }),
}

export function useGroupes() {
  return useQuery({ queryKey: GROUPES_KEY, queryFn: encadrementApi.groupes })
}

export function useContenus() {
  return useQuery({ queryKey: CONTENUS_KEY, queryFn: encadrementApi.contenus })
}

export function useCopies() {
  return useQuery({ queryKey: COPIES_KEY, queryFn: encadrementApi.copies })
}

export function useParcours() {
  return useQuery({ queryKey: PARCOURS_KEY, queryFn: encadrementApi.parcours })
}

export function useApprenantsTuteur() {
  return useQuery({ queryKey: TUTEUR_APPRENANTS_KEY, queryFn: encadrementApi.apprenantsTuteur })
}

export function useCreerGroupe() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: encadrementApi.creerGroupe,
    onSuccess: () => qc.invalidateQueries({ queryKey: GROUPES_KEY }),
  })
}

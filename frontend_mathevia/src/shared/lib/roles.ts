// Source : diagramme de classes 1 (énumération Role) et C65.
export const ROLES = [
  'APPRENANT',
  'PARENT',
  'ENSEIGNANT_FORMATEUR',
  'TUTEUR',
  'CONCEPTEUR',
  'RELECTEUR',
  'ADMINISTRATEUR',
  'ADMINISTRATEUR_ETABLISSEMENT',
] as const
export type Role = (typeof ROLES)[number]

/** Rôles que le visiteur peut choisir à l'inscription (C65). Les 4 autres sont attribués par un Administrateur. */
export const ROLES_LIBRES: readonly Role[] = ['APPRENANT', 'PARENT', 'ENSEIGNANT_FORMATEUR', 'TUTEUR']

export const ROLE_LABELS: Record<Role, string> = {
  APPRENANT: 'Apprenant',
  PARENT: 'Parent',
  ENSEIGNANT_FORMATEUR: 'Enseignant / Formateur',
  TUTEUR: 'Tuteur',
  CONCEPTEUR: 'Concepteur de contenu',
  RELECTEUR: 'Relecteur',
  ADMINISTRATEUR: 'Administrateur',
  ADMINISTRATEUR_ETABLISSEMENT: "Administrateur d'établissement",
}

/** Page d'accueil de chaque rôle une fois connecté et profil complet. */
export const ROLE_HOME: Record<Role, string> = {
  APPRENANT: '/app/apprenant',
  PARENT: '/app/parent',
  ENSEIGNANT_FORMATEUR: '/app/enseignant',
  TUTEUR: '/app/tuteur',
  CONCEPTEUR: '/app/atelier',
  RELECTEUR: '/app/relecture',
  ADMINISTRATEUR: '/app/admin',
  ADMINISTRATEUR_ETABLISSEMENT: '/app/etablissement',
}

export type StatutCompte = 'EN_ATTENTE_ACTIVATION' | 'ACTIF' | 'SUSPENDU' | 'ABONNEMENT_SUSPENDU'

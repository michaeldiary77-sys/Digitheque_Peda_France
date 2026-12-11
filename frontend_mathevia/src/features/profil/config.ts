// Les 8 formulaires de profil. Source : « Formulaires de profil par rôle (H26) v2 ».
// Une seule définition par rôle : elle sert à afficher le formulaire ET à générer sa validation (schema.ts).
import { NIVEAUX } from '@/shared/lib/niveaux'
import type { Role } from '@/shared/lib/roles'

export type FieldType =
  | 'text' | 'email' | 'tel' | 'number' | 'date' | 'select' | 'multi' | 'checkbox' | 'textarea' | 'emails'
  | 'parentEmail' // e-mail du parent : visible et obligatoire si moins de 15 ans
  | 'readonly' | 'cycle' | 'children'

export interface FieldDef {
  key: string
  label: string
  type: FieldType
  required?: boolean
  options?: readonly string[]
  min?: number
  max?: number
  hint?: string
  /** Texte de la case (checkbox) ou valeur affichée (readonly). */
  text?: string
}

export interface ProfileFormDef {
  note: string
  /** Rôle attribué par un Administrateur : formulaire affiché à la première connexion. */
  attribue?: boolean
  fields: FieldDef[]
}

// Listes provisoires, à valider avec le programme officiel (H14, Q-22).
export const NOTIONS = ['Calcul numérique', 'Fractions', 'Proportionnalité', 'Calcul littéral', 'Équations', 'Géométrie plane', 'Théorème de Pythagore', 'Statistiques', 'Probabilités', 'Fonctions'] as const
export const PAYS = ['Madagascar', 'France', 'Maurice', 'Comores', 'Belgique', 'Suisse', 'Canada', 'Autre'] as const
const TEL_HINT = 'Format international, par exemple +261340000000'

export const PROFILE_FORMS: Record<Role, ProfileFormDef> = {
  APPRENANT: {
    note: "Moins de 15 ans : une demande d'accord est envoyée au parent et le compte reste en attente jusqu'à sa confirmation.",
    fields: [
      { key: 'dn', label: 'Date de naissance', type: 'date', required: true },
      { key: 'nv', label: 'Niveau scolaire', type: 'select', required: true, options: NIVEAUX },
      { key: 'cy', label: 'Cycle (déduit du niveau)', type: 'cycle' },
      { key: 'et', label: 'Établissement fréquenté', type: 'text', min: 2, max: 120 },
      { key: 'ob', label: 'Objectif principal', type: 'select', options: ['Soutien scolaire', "Révision d'un examen", 'Approfondissement', 'Remise à niveau'] },
      { key: 'no', label: 'Notions à renforcer (10 au maximum)', type: 'multi', options: NOTIONS, max: 10 },
      { key: 'pm', label: 'E-mail du parent ou responsable légal', type: 'parentEmail', hint: "Nous lui envoyons une demande d'accord. Le compte sera activé après sa confirmation." },
    ],
  },
  PARENT: {
    note: 'Au moins un enfant est requis. Vous ne verrez que la progression des enfants rattachés. Prototype : un e-mail contenant « inconnu » simule un compte inexistant.',
    fields: [
      { key: 'enfants', label: 'Enfants rattachés', type: 'children', required: true },
      { key: 'tel', label: 'Téléphone', type: 'tel', hint: TEL_HINT },
    ],
  },
  ENSEIGNANT_FORMATEUR: {
    note: 'Vous ne suivez que les groupes que vous gérez.',
    fields: [
      { key: 'st', label: 'Statut', type: 'select', required: true, options: ['Enseignant du primaire', 'Enseignant du collège', 'Enseignant du lycée', 'Enseignant du supérieur', 'Formateur', 'Autre'] },
      { key: 'nx', label: 'Niveaux enseignés', type: 'multi', required: true, options: NIVEAUX },
      { key: 'di', label: 'Discipline', type: 'readonly', text: 'Mathématiques' },
      { key: 'et', label: 'Établissement ou organisme', type: 'text', required: true, min: 2, max: 120 },
      { key: 'ty', label: "Type d'établissement", type: 'select', required: true, options: ['Public', 'Privé sous contrat', 'Privé hors contrat', 'Organisme de formation', 'Autre'] },
      { key: 'vi', label: 'Ville', type: 'text', min: 2, max: 80 },
      { key: 'pa', label: 'Pays', type: 'select', options: PAYS },
      { key: 'an', label: "Années d'expérience", type: 'number', min: 0, max: 50 },
      { key: 'us', label: 'Usage prévu', type: 'multi', options: ['Suivre des classes', 'Assigner des quiz', 'Construire des parcours', 'Autre'] },
    ],
  },
  TUTEUR: {
    note: "Vous ne voyez que les apprenants rattachés. Le périmètre exact des données visibles reste à confirmer (H12). Prototype : un e-mail contenant « inconnu » simule un compte inexistant.",
    fields: [
      { key: 'ta', label: "Type d'accompagnement", type: 'select', required: true, options: ['Soutien scolaire bénévole', 'Tuteur particulier', 'Association', 'Accompagnement familial', 'Autre'] },
      { key: 'sa', label: 'Structure ou association', type: 'text', min: 2, max: 120 },
      { key: 'nx', label: 'Niveaux accompagnés', type: 'multi', required: true, options: NIVEAUX },
      { key: 'em', label: 'Apprenants accompagnés (e-mails)', type: 'emails', required: true, hint: 'Un e-mail par ligne. Chaque compte doit exister.' },
      { key: 'at', label: 'Attestation de légitimité', type: 'checkbox', required: true, text: "Je suis autorisé à accompagner ces apprenants (ou leurs responsables légaux l'ont accepté)." },
    ],
  },
  CONCEPTEUR: {
    attribue: true,
    note: 'Un contenu sans droits renseignés est exclu de la publication.',
    fields: [
      { key: 'qu', label: 'Qualification ou fonction', type: 'text', required: true, min: 2, max: 120, hint: 'Diplôme ou métier' },
      { key: 'no', label: 'Domaines et notions maîtrisés (1 à 20)', type: 'multi', required: true, options: NOTIONS, max: 20 },
      { key: 'nx', label: 'Niveaux visés', type: 'multi', required: true, options: NIVEAUX },
      { key: 'lx', label: 'Maîtrise de LaTeX', type: 'select', required: true, options: ['Débutant', 'Intermédiaire', 'Avancé'] },
      { key: 'or', label: "Organisation d'origine", type: 'text', max: 120 },
      { key: 'pr', label: 'Présentation', type: 'textarea', max: 500, hint: '500 caractères au maximum' },
      { key: 'dr', label: "Engagement sur les droits d'auteur", type: 'checkbox', required: true, text: "Je m'engage à ne soumettre que des contenus originaux, sous licence ou issus du programme officiel." },
    ],
  },
  RELECTEUR: {
    attribue: true,
    note: 'Vous ne relisez que les contenus en attente de relecture ; un refus exige un motif.',
    fields: [
      { key: 'qu', label: 'Qualification', type: 'select', required: true, options: ['Agrégation', 'CAPES', 'Doctorat', 'Master', 'Autre'] },
      { key: 'no', label: 'Domaines de relecture (1 à 20)', type: 'multi', required: true, options: NOTIONS, max: 20 },
      { key: 'nx', label: 'Niveaux relus', type: 'multi', required: true, options: NIVEAUX },
      { key: 'an', label: "Années d'expérience", type: 'number', min: 0, max: 50 },
      { key: 'di', label: 'Disponibilité (heures par semaine)', type: 'number', min: 1, max: 40 },
      { key: 'ci', label: "Déclaration d'absence de conflit d'intérêts", type: 'checkbox', required: true, text: 'Je ne relirai pas mes propres contenus.' },
      { key: 'ch', label: 'Engagement sur la charte de relecture', type: 'checkbox', required: true, text: "Je m'engage à respecter la rigueur mathématique, la conformité au programme et les droits d'auteur." },
    ],
  },
  ADMINISTRATEUR: {
    attribue: true,
    note: "Toute action sensible est tracée dans le journal d'audit.",
    fields: [
      { key: 'fo', label: 'Fonction ou service', type: 'text', required: true, min: 2, max: 120 },
      { key: 'pe', label: "Périmètre d'administration", type: 'multi', required: true, options: ['Comptes et rôles', "Journal d'audit", 'Droits RGPD', 'Offres et abonnements', 'Contenus et indexation'] },
      { key: 'tp', label: 'Téléphone professionnel', type: 'tel', hint: TEL_HINT },
      { key: 'co', label: 'Engagement de confidentialité', type: 'checkbox', required: true, text: 'Je consulte les données personnelles et celles de mineurs uniquement pour les besoins de ma fonction.' },
      { key: 'ar', label: 'Authentification renforcée', type: 'checkbox', text: "Activer l'authentification renforcée (recommandé)." },
    ],
  },
  ADMINISTRATEUR_ETABLISSEMENT: {
    attribue: true,
    note: "Seul l'administrateur d'établissement souscrit et résilie un abonnement d'établissement.",
    fields: [
      { key: 'nm', label: "Nom de l'établissement", type: 'text', required: true, min: 2, max: 120 },
      { key: 'ty', label: "Type d'établissement", type: 'select', required: true, options: ['École', 'Collège', 'Lycée', 'Établissement supérieur', 'Organisme de formation', 'Autre'] },
      { key: 'ad', label: 'Adresse', type: 'text', required: true, min: 5, max: 200 },
      { key: 'cp', label: 'Code postal', type: 'text', max: 12 },
      { key: 'vi', label: 'Ville', type: 'text', required: true, min: 2, max: 80 },
      { key: 'pa', label: 'Pays', type: 'select', required: true, options: PAYS },
      { key: 'id', label: 'Identifiant officiel', type: 'text', max: 40, hint: 'Code UAI ou équivalent selon le pays' },
      { key: 'fo', label: "Fonction dans l'établissement", type: 'select', required: true, options: ["Chef d'établissement", 'Directeur', 'Gestionnaire', 'Responsable numérique', 'Autre'] },
      { key: 'em', label: 'E-mail professionnel', type: 'email' },
      { key: 'tl', label: 'Téléphone', type: 'tel', hint: TEL_HINT },
      { key: 'na', label: "Nombre d'apprenants estimé", type: 'number', min: 1, max: 100000 },
      { key: 'ha', label: "Habilitation à engager l'établissement", type: 'checkbox', required: true, text: "Je suis habilité à souscrire et résilier pour cet établissement." },
    ],
  },
}

export const LIENS_PARENTE = ['Mère', 'Père', 'Tuteur légal', 'Autre responsable légal'] as const

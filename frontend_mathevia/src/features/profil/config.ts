// Les 7 formulaires de profil. Les clés sont celles attendues par l'API (PUT /profil/{rôle}).
import { NIVEAUX } from '@/shared/lib/niveaux'
import {
  FONCTION_ETABLISSEMENT_LABELS,
  LATEX_LABELS,
  LIEN_PARENTE_LABELS,
  OBJECTIF_LABELS,
  QUALIFICATION_LABELS,
  STATUT_ENSEIGNANT_LABELS,
  TYPE_ETABLISSEMENT_LABELS,
  USAGE_PREVU_LABELS,
} from '@/shared/lib/libelles'
import type { Role } from '@/shared/lib/roles'

export type FieldType =
  | 'text' | 'email' | 'tel' | 'number' | 'date' | 'select' | 'multi' | 'checkbox' | 'textarea'
  | 'parentEmail' // e-mail du parent : visible et obligatoire si moins de 15 ans
  | 'readonly' | 'cycle' | 'children'

export interface FieldDef {
  key: string
  label: string
  type: FieldType
  required?: boolean
  /** Valeurs envoyées à l'API. */
  options?: readonly string[]
  /** Libellés affichés pour chaque valeur (par défaut la valeur elle-même). */
  labels?: Record<string, string>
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
export const NOTIONS = [
  'calcul_numerique', 'fractions', 'proportionnalite', 'calcul_litteral', 'equations',
  'geometrie_plane', 'pythagore', 'statistiques', 'probabilites', 'fonctions',
] as const

/**
 * Programmes de Madagascar : le code est celui du référentiel sans son préfixe
 * (`C4_TRANSLATION` → `translation`), c'est ainsi que le backend propose les exercices.
 */
const NOTIONS_PAR_NIVEAU: Partial<Record<string, readonly string[]>> = {
  '4E': [
    'puissances_de_10', 'relatifs', 'rapports_taux', 'proportionnalite', 'puissances', 'priorites', 'calcul_mental',
    'fractions', 'fonctions_affines', 'calcul_litteral', 'equations', 'symetrie_centrale', 'symetrie_axiale',
    'translation', 'homothetie', 'pyramide_cone', 'conversions', 'statistiques', 'probabilites',
  ],
  '2NDE': [
    'ensembles_nombres', 'valeur_absolue', 'encadrements', 'second_degre', 'troisieme_degre', 'fonctions_reference',
    'logique', 'algorithmique', 'droites_cercles', 'vecteurs', 'produit_scalaire', 'trigonometrie', 'statistiques',
  ],
}
export const notionsDuNiveau = (niveau?: string): readonly string[] => NOTIONS_PAR_NIVEAU[niveau ?? ''] ?? NOTIONS

export const NOTION_LABELS: Record<string, string> = {
  calcul_numerique: 'Calcul numérique',
  fractions: 'Fractions',
  proportionnalite: 'Proportionnalité',
  calcul_litteral: 'Calcul littéral',
  equations: 'Équations',
  geometrie_plane: 'Géométrie plane',
  pythagore: 'Théorème de Pythagore',
  statistiques: 'Statistiques',
  probabilites: 'Probabilités',
  fonctions: 'Fonctions',
  puissances_de_10: 'Puissances de 10',
  relatifs: 'Nombres relatifs',
  rapports_taux: 'Rapports et taux',
  puissances: 'Puissances',
  priorites: 'Priorités des opérations',
  calcul_mental: 'Calcul mental',
  fonctions_affines: 'Relations y = ax et y = ax + b',
  symetrie_centrale: 'Symétrie centrale',
  symetrie_axiale: 'Symétrie axiale',
  translation: 'Translation',
  homothetie: 'Homothétie',
  pyramide_cone: 'Pyramide et cône',
  conversions: 'Conversions',
  ensembles_nombres: 'Nombres réels et calcul',
  valeur_absolue: 'Intervalles et valeur absolue',
  encadrements: 'Encadrements',
  second_degre: 'Second degré',
  troisieme_degre: 'Troisième degré',
  fonctions_reference: 'Fonctions de référence',
  logique: 'Logique',
  algorithmique: 'Algorithmique',
  droites_cercles: 'Droites et cercles',
  vecteurs: 'Vecteurs',
  produit_scalaire: 'Produit scalaire',
  trigonometrie: 'Cercle trigonométrique',
}

/** Codes ISO 3166-1 à deux lettres (format attendu par l'API). */
const PAYS = ['FR', 'MG', 'MU', 'KM', 'BE', 'CH', 'CA', 'LU'] as const
const PAYS_LABELS: Record<string, string> = {
  FR: 'France', MG: 'Madagascar', MU: 'Maurice', KM: 'Comores',
  BE: 'Belgique', CH: 'Suisse', CA: 'Canada', LU: 'Luxembourg',
}

export const LIENS_PARENTE = ['MERE', 'PERE', 'TUTEUR_LEGAL', 'AUTRE_RESPONSABLE'] as const

/** « Formateur » n'est plus proposé : la plateforme s'adresse aux enseignants. */
const STATUTS_ENSEIGNANT = Object.keys(STATUT_ENSEIGNANT_LABELS).filter((s) => s !== 'FORMATEUR')

const TEL_HINT = 'Format international, par exemple +261340000000'

export const PROFILE_FORMS: Record<Role, ProfileFormDef> = {
  APPRENANT: {
    note: "Moins de 15 ans : une demande d'accord est envoyée au parent et le compte reste en attente jusqu'à sa confirmation.",
    fields: [
      { key: 'date_naissance', label: 'Date de naissance', type: 'date', required: true },
      { key: 'niveau', label: 'Niveau scolaire', type: 'select', required: true, options: NIVEAUX },
      { key: 'cycle', label: 'Cycle (déduit du niveau)', type: 'cycle' },
      { key: 'etablissement_frequente', label: 'Établissement fréquenté', type: 'text', min: 2, max: 120 },
      {
        key: 'objectif', label: 'Objectif principal', type: 'select',
        options: Object.keys(OBJECTIF_LABELS), labels: OBJECTIF_LABELS,
      },
      {
        key: 'notions_a_renforcer', label: 'Notions à renforcer (10 au maximum)', type: 'multi',
        options: NOTIONS, labels: NOTION_LABELS, max: 10,
      },
      {
        key: 'email_parent', label: 'E-mail du parent ou responsable légal', type: 'parentEmail',
        hint: "Nous lui envoyons une demande d'accord. Le compte sera activé après sa confirmation.",
      },
    ],
  },
  PARENT: {
    note: 'Au moins un enfant est requis. Vous ne verrez que la progression des enfants rattachés.',
    fields: [
      { key: 'enfants', label: 'Enfants rattachés', type: 'children', required: true },
      { key: 'telephone', label: 'Téléphone', type: 'tel', hint: TEL_HINT },
    ],
  },
  ENSEIGNANT_FORMATEUR: {
    note: 'Vous ne suivez que les élèves de vos classes et ceux qui vous ont accepté comme tuteur.',
    fields: [
      {
        key: 'statut_enseignant', label: 'Statut', type: 'select', required: true,
        options: STATUTS_ENSEIGNANT, labels: STATUT_ENSEIGNANT_LABELS,
      },
      { key: 'niveaux_enseignes', label: 'Niveaux enseignés', type: 'multi', required: true, options: NIVEAUX },
      { key: 'discipline', label: 'Discipline', type: 'readonly', text: 'Mathématiques' },
      { key: 'etablissement_nom', label: 'Établissement ou organisme', type: 'text', required: true, min: 2, max: 120 },
      {
        key: 'type_etablissement', label: "Type d'établissement", type: 'select', required: true,
        options: Object.keys(TYPE_ETABLISSEMENT_LABELS), labels: TYPE_ETABLISSEMENT_LABELS,
      },
      { key: 'ville', label: 'Ville', type: 'text', min: 2, max: 80 },
      { key: 'pays', label: 'Pays', type: 'select', options: PAYS, labels: PAYS_LABELS },
      { key: 'annees_experience', label: "Années d'expérience", type: 'number', min: 0, max: 50 },
      {
        key: 'usage_prevu', label: 'Usage prévu', type: 'multi',
        options: Object.keys(USAGE_PREVU_LABELS), labels: USAGE_PREVU_LABELS,
      },
    ],
  },
  CONCEPTEUR: {
    attribue: true,
    note: 'Un contenu sans droits renseignés est exclu de la publication.',
    fields: [
      { key: 'qualification', label: 'Qualification ou fonction', type: 'text', required: true, min: 2, max: 120, hint: 'Diplôme ou métier' },
      { key: 'notions_maitrisees', label: 'Domaines et notions maîtrisés (1 à 30)', type: 'multi', required: true, options: NOTIONS, labels: NOTION_LABELS, max: 30 },
      { key: 'niveaux_vises', label: 'Niveaux visés', type: 'multi', required: true, options: NIVEAUX },
      {
        key: 'maitrise_latex', label: 'Maîtrise de LaTeX', type: 'select', required: true,
        options: Object.keys(LATEX_LABELS), labels: LATEX_LABELS,
      },
      { key: 'organisation_origine', label: "Organisation d'origine", type: 'text', min: 2, max: 120 },
      { key: 'presentation', label: 'Présentation', type: 'textarea', max: 500, hint: '500 caractères au maximum' },
      { key: 'engagement_droits_auteur', label: "Engagement sur les droits d'auteur", type: 'checkbox', required: true, text: "Je m'engage à ne soumettre que des contenus originaux, sous licence ou issus du programme officiel." },
    ],
  },
  RELECTEUR: {
    attribue: true,
    note: 'Vous ne relisez que les contenus en attente de relecture ; un refus exige un motif.',
    fields: [
      {
        key: 'qualification', label: 'Qualification', type: 'select', required: true,
        options: Object.keys(QUALIFICATION_LABELS), labels: QUALIFICATION_LABELS,
      },
      { key: 'domaines_relecture', label: 'Domaines de relecture (1 à 30)', type: 'multi', required: true, options: NOTIONS, labels: NOTION_LABELS, max: 30 },
      { key: 'niveaux_relus', label: 'Niveaux relus', type: 'multi', required: true, options: NIVEAUX },
      { key: 'annees_experience', label: "Années d'expérience", type: 'number', min: 0, max: 50 },
      { key: 'disponibilite_heures_semaine', label: 'Disponibilité (heures par semaine)', type: 'number', min: 1, max: 40 },
      { key: 'declaration_conflit_interets', label: "Déclaration d'absence de conflit d'intérêts", type: 'checkbox', required: true, text: 'Je ne relirai pas mes propres contenus.' },
      { key: 'engagement_charte', label: 'Engagement sur la charte de relecture', type: 'checkbox', required: true, text: "Je m'engage à respecter la rigueur mathématique, la conformité au programme et les droits d'auteur." },
    ],
  },
  ADMINISTRATEUR: {
    attribue: true,
    note: "Le profil administrateur est créé hors de l'application (script d'administration). Toute action sensible est tracée dans le journal d'audit.",
    fields: [],
  },
  ADMINISTRATEUR_ETABLISSEMENT: {
    attribue: true,
    note: "Seul l'administrateur d'établissement souscrit et résilie un abonnement d'établissement.",
    fields: [
      { key: 'etablissement.nom', label: "Nom de l'établissement", type: 'text', required: true, min: 2, max: 200 },
      {
        key: 'etablissement.type_etablissement', label: "Type d'établissement", type: 'select', required: true,
        options: Object.keys(TYPE_ETABLISSEMENT_LABELS), labels: TYPE_ETABLISSEMENT_LABELS,
      },
      { key: 'etablissement.adresse', label: 'Adresse', type: 'text', required: true, min: 3, max: 300 },
      { key: 'etablissement.code_postal', label: 'Code postal', type: 'text', min: 2, max: 12 },
      { key: 'etablissement.ville', label: 'Ville', type: 'text', required: true, min: 2, max: 120 },
      { key: 'etablissement.pays', label: 'Pays', type: 'select', required: true, options: PAYS, labels: PAYS_LABELS },
      { key: 'etablissement.identifiant_officiel', label: 'Identifiant officiel', type: 'text', min: 2, max: 40, hint: 'Code UAI ou équivalent selon le pays' },
      {
        key: 'fonction', label: "Fonction dans l'établissement", type: 'select', required: true,
        options: Object.keys(FONCTION_ETABLISSEMENT_LABELS), labels: FONCTION_ETABLISSEMENT_LABELS,
      },
      { key: 'email_professionnel', label: 'E-mail professionnel', type: 'email' },
      { key: 'telephone', label: 'Téléphone', type: 'tel', hint: TEL_HINT },
      { key: 'etablissement.nombre_apprenants_estime', label: "Nombre d'apprenants estimé", type: 'number', min: 1, max: 100000 },
      { key: 'attestation_habilitation', label: "Habilitation à engager l'établissement", type: 'checkbox', required: true, text: 'Je suis habilité à souscrire et résilier pour cet établissement.' },
    ],
  },
}

export function libelleOption(f: FieldDef, valeur: string): string {
  if (f.key === 'enfants' || f.key.endsWith('lien_parente')) return LIEN_PARENTE_LABELS[valeur as keyof typeof LIEN_PARENTE_LABELS] ?? valeur
  return f.labels?.[valeur] ?? valeur
}

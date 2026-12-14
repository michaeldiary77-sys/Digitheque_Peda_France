// Libellés français des énumérations de l'API, pour un affichage homogène.
import type {
  LienParente,
  TypeRessource,
  NiveauAcces,
  StatutRessource,
  StatutAffectation,
  StatutCompte,
  StatutAbonnement,
  StatutPaiement,
  StatutRemboursement,
  TypeDroit,
  StatutDemandeRGPD,
  StatutEnseignant,
  UsagePrevu,
  TypeEtablissement,
  TypeAccompagnement,
  QualificationRelecteur,
  MaitriseLatex,
  ObjectifApprentissage,
  NatureDroits,
  MotifSignalement,
  StatutLien,
  StatutConsentementParental,
  Periodicite,
  TypeTitulaire,
  FonctionEtablissement,
  TypeConception,
  StatutTentative,
  StatutLitige,
  MotifRemboursement,
} from '@/shared/api/types'

export const TYPE_RESSOURCE_LABELS: Record<TypeRessource, string> = {
  LIVRE: 'Livre',
  FICHE_METHODE: 'Fiche méthode',
  QUIZ: 'Quiz',
  EXERCICE: 'Exercice',
}

export const TYPE_CONCEPTION_LABELS: Record<TypeConception, string> = {
  LIVRE: 'Livre',
  FICHE_METHODE: 'Fiche méthode',
}

export const ACCES_LABELS: Record<NiveauAcces, string> = {
  PUBLIC: 'Public',
  CONNECTE: 'Compte requis',
  ABONNE: 'Abonnés',
}

export const STATUT_RESSOURCE_LABELS: Record<StatutRessource, string> = {
  BROUILLON: 'Brouillon',
  COMPILE: 'Compilé',
  EN_ATTENTE_RELECTURE: 'En attente de relecture',
  VALIDE: 'Validé',
  REFUSE: 'Refusé',
  PUBLIE: 'Publié',
}

export const STATUT_AFFECTATION_LABELS: Record<StatutAffectation, string> = {
  FAIT: 'Fait',
  A_FAIRE: 'À faire',
  EN_RETARD: 'En retard',
  NON_SUIVI: 'Non suivi',
}

export const STATUT_COMPTE_LABELS: Record<StatutCompte, string> = {
  EN_ATTENTE_ACTIVATION: 'En attente d’activation',
  ACTIF: 'Actif',
  SUSPENDU: 'Suspendu',
  ABONNEMENT_SUSPENDU: 'Abonnement suspendu',
}

export const STATUT_ABONNEMENT_LABELS: Record<StatutAbonnement, string> = {
  EN_ATTENTE_PAIEMENT: 'En attente de paiement',
  ACTIF: 'Actif',
  SUSPENDU: 'Suspendu',
  RESILIE: 'Résilié',
  ANNULE: 'Annulé',
}

export const STATUT_PAIEMENT_LABELS: Record<StatutPaiement, string> = {
  EN_COURS: 'En cours',
  REUSSI: 'Réussi',
  REFUSE: 'Refusé',
  NON_ABOUTI: 'Non abouti',
}

export const STATUT_REMBOURSEMENT_LABELS: Record<StatutRemboursement, string> = {
  EN_COURS: 'En cours',
  REUSSI: 'Réussi',
  REFUSE: 'Refusé',
  NON_ABOUTI: 'Non abouti',
}

export const MOTIF_REMBOURSEMENT_LABELS: Record<MotifRemboursement, string> = {
  RETRACTATION: 'Rétractation',
  GESTE_COMMERCIAL: 'Geste commercial',
  ERREUR: 'Erreur',
  LITIGE: 'Litige',
}

export const STATUT_LITIGE_LABELS: Record<StatutLitige, string> = {
  OUVERT: 'Ouvert',
  GAGNE: 'Gagné',
  PERDU: 'Perdu',
}

export const TYPE_DROIT_LABELS: Record<TypeDroit, string> = {
  ACCES: 'Droit d’accès',
  RECTIFICATION: 'Rectification',
  EFFACEMENT: 'Effacement',
  AUTRE_DROIT_RGPD: 'Autre droit RGPD',
}

export const STATUT_DEMANDE_LABELS: Record<StatutDemandeRGPD, string> = {
  ENREGISTREE: 'Enregistrée',
  TRAITEE: 'Traitée',
}

export const STATUT_ENSEIGNANT_LABELS: Record<StatutEnseignant, string> = {
  PRIMAIRE: 'Enseignant du primaire',
  COLLEGE: 'Enseignant du collège',
  LYCEE: 'Enseignant du lycée',
  SUPERIEUR: 'Enseignant du supérieur',
  FORMATEUR: 'Formateur',
  AUTRE: 'Autre',
}

export const USAGE_PREVU_LABELS: Record<UsagePrevu, string> = {
  SUIVRE_CLASSES: 'Suivre des classes',
  ASSIGNER_QUIZ: 'Assigner des quiz',
  CONSTRUIRE_PARCOURS: 'Construire des parcours',
  AUTRE: 'Autre',
}

export const TYPE_ETABLISSEMENT_LABELS: Record<TypeEtablissement, string> = {
  ECOLE: 'École',
  COLLEGE: 'Collège',
  LYCEE: 'Lycée',
  SUPERIEUR: 'Établissement supérieur',
  ORGANISME_FORMATION: 'Organisme de formation',
  AUTRE: 'Autre',
}

export const TYPE_ACCOMPAGNEMENT_LABELS: Record<TypeAccompagnement, string> = {
  SOUTIEN_BENEVOLE: 'Soutien scolaire bénévole',
  TUTEUR_PARTICULIER: 'Tuteur particulier',
  ASSOCIATION: 'Association',
  ACCOMPAGNEMENT_FAMILIAL: 'Accompagnement familial',
  AUTRE: 'Autre',
}

export const QUALIFICATION_LABELS: Record<QualificationRelecteur, string> = {
  AGREGATION: 'Agrégation',
  CAPES: 'CAPES',
  DOCTORAT: 'Doctorat',
  MASTER: 'Master',
  AUTRE: 'Autre',
}

export const LATEX_LABELS: Record<MaitriseLatex, string> = {
  DEBUTANT: 'Débutant',
  INTERMEDIAIRE: 'Intermédiaire',
  AVANCE: 'Avancé',
}

export const OBJECTIF_LABELS: Record<ObjectifApprentissage, string> = {
  SOUTIEN: 'Soutien scolaire',
  REVISION_EXAMEN: 'Révision d’un examen',
  APPROFONDISSEMENT: 'Approfondissement',
  REMISE_A_NIVEAU: 'Remise à niveau',
}

export const NATURE_DROITS_LABELS: Record<NatureDroits, string> = {
  CREATION_ORIGINALE: 'Création originale',
  CESSION_DROITS: 'Cession de droits',
  LICENCE_LIBRE: 'Licence libre',
}

export const MOTIF_SIGNALEMENT_LABELS: Record<MotifSignalement, string> = {
  ERREUR_MATHEMATIQUE: 'Erreur mathématique',
  SOURCE_ABSENTE_OU_ERRONEE: 'Source absente ou erronée',
  REPONSE_INCOMPLETE: 'Réponse incomplète',
  AUTRE: 'Autre',
}

export const STATUT_LIEN_LABELS: Record<StatutLien, string> = {
  EN_ATTENTE: 'En attente',
  VERIFIE: 'Vérifié',
}

export const STATUT_CONSENTEMENT_LABELS: Record<StatutConsentementParental, string> = {
  EN_ATTENTE: 'En attente',
  CONFIRME: 'Confirmé',
  REFUSE: 'Refusé',
}

export const PERIODICITE_LABELS: Record<Periodicite, string> = {
  MENSUELLE: 'Mensuelle',
  ANNUELLE: 'Annuelle',
}

export const TITULAIRE_LABELS: Record<TypeTitulaire, string> = {
  PARTICULIER: 'Particulier',
  ETABLISSEMENT: 'Établissement',
}

export const FONCTION_ETABLISSEMENT_LABELS: Record<FonctionEtablissement, string> = {
  CHEF_ETABLISSEMENT: 'Chef d’établissement',
  DIRECTEUR: 'Directeur',
  GESTIONNAIRE: 'Gestionnaire',
  RESPONSABLE_NUMERIQUE: 'Responsable numérique',
  AUTRE: 'Autre',
}

export const LIEN_PARENTE_LABELS: Record<LienParente, string> = {
  MERE: 'Mère',
  PERE: 'Père',
  TUTEUR_LEGAL: 'Tuteur légal',
  AUTRE_RESPONSABLE: 'Autre responsable légal',
}

export const STATUT_TENTATIVE_LABELS: Record<StatutTentative, string> = {
  EN_COURS: 'En cours',
  TERMINEE: 'Terminée',
}

/** « 12,50 € » à partir de centimes. */
export function euros(centimes: number): string {
  return new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' }).format(centimes / 100)
}

/** « 4,00 / 10 » à partir de décimaux. */
export function points(score: number, max: number): string {
  const f = (n: number) => n.toLocaleString('fr-FR', { maximumFractionDigits: 2 })
  return `${f(score)} / ${f(max)}`
}

export function dateCourte(valeur: string | null | undefined): string {
  if (!valeur) return '—'
  const d = new Date(valeur)
  return Number.isNaN(d.getTime()) ? valeur : d.toLocaleDateString('fr-FR')
}

export function dateHeure(valeur: string | null | undefined): string {
  if (!valeur) return '—'
  const d = new Date(valeur)
  return Number.isNaN(d.getTime()) ? valeur : d.toLocaleString('fr-FR')
}

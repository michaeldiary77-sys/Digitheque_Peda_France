// Types alignés sur le contrat FastAPI (backend_mathevia/docs/openapi.json).
// Les montants / scores décimaux arrivent en chaînes (« 4.00 ») : voir `nombre()`.
import type { Role, StatutCompte } from '@/shared/lib/roles'

export type DecimalLike = number | string

/** Convertit un décimal renvoyé par l'API (nombre ou chaîne) en nombre. */
export function nombre(valeur: DecimalLike | null | undefined): number {
  const n = typeof valeur === 'string' ? Number.parseFloat(valeur) : (valeur ?? 0)
  return Number.isFinite(n) ? n : 0
}

export type { StatutCompte }
export type EtapeSuivante =
  | 'CONSENTEMENT_RGPD'
  | 'COMPLETER_PROFIL'
  | 'ATTENTE_CONSENTEMENT_PARENTAL'
  | 'ESPACE'
export type StatutConsentementParental = 'EN_ATTENTE' | 'CONFIRME' | 'REFUSE'

/** GET /profil — état du compte (C66). */
/** Réponse de POST /auth/verification-email : un code à 6 chiffres est parti par e-mail. */
export interface CodeEmailEnvoye {
  message: string
  validite_minutes: number
}

/** Réponse de POST /auth/verification-email/confirmer : jeton qui autorise l'inscription. */
export interface EmailVerifie {
  email: string
  jeton_verification_email: string
  date_expiration: string
}

export interface EtatCompte {
  id_utilisateur: string
  email: string
  nom: string
  prenom: string
  role: Role
  statut_compte: StatutCompte
  profil_complet: boolean
  consentement_rgpd: boolean
  consentement_parental_requis: boolean
  consentement_parental: StatutConsentementParental | null
  etape_suivante: EtapeSuivante
}

/** Refus d'accès : 401/403 avec un code dans l'en-tête (X-Code-Acces, etc.). */
export type MotifRefus =
  | 'CONNEXION_REQUISE'
  | 'COMPTE_NON_ACTIF'
  | 'ABONNEMENT_REQUIS'
  | 'ABONNEMENT_SUSPENDU'
  | 'CONSENTEMENT_PARENTAL_REQUIS'
  | 'EVALUATION_EN_COURS'
  | 'QUOTA_ATTEINT'

export interface DecisionAcces {
  autorise: false
  message: string
  motifRefus?: MotifRefus
  code?: string
}

// ---- référentiel et catalogue

export type NiveauCode =
  | 'CP'
  | 'CE1'
  | 'CE2'
  | 'CM1'
  | 'CM2'
  | '6E'
  | '5E'
  | '4E'
  | '3E'
  | '2NDE'
  | '1RE'
  | 'TERMINALE'
  | 'POST_BAC'

export interface CodeLibelle {
  code: string
  libelle: string
}
export interface NiveauVue {
  code: NiveauCode
  libelle: string
}
export interface CycleVue extends CodeLibelle {
  niveaux: NiveauVue[]
}
export interface NotionVue extends CodeLibelle {
  theme: string
  cycle: string
  discipline: string
}
export interface TypeRaisonnementVue extends CodeLibelle {
  description: string
}
export interface Referentiel {
  source: string
  cycles: CycleVue[]
  disciplines: CodeLibelle[]
  notions: NotionVue[]
  types_raisonnement: TypeRaisonnementVue[]
}

export type TypeRessource = 'LIVRE' | 'FICHE_METHODE' | 'QUIZ' | 'EXERCICE' | 'COURS'
export type NiveauAcces = 'PUBLIC' | 'CONNECTE' | 'ABONNE'
export type Mention = 'GRATUIT' | 'ABONNES'

export interface RessourceResume {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  resume: string
  discipline: CodeLibelle
  niveau: NiveauVue
  cycle: CodeLibelle
  notions: CodeLibelle[]
  acces: NiveauAcces
  mention: Mention
  accessible: boolean
  date_publication: string | null
}
export interface PageRessources {
  total: number
  ressources: RessourceResume[]
  message: string | null
}
export interface DetailLivre {
  nombre_chapitres: number | null
  isbn: string | null
}
export interface DetailFicheMethode {
  objectif: string
  etapes: string[]
}
export interface DetailQuiz {
  duree_minutes: number | null
  nombre_questions: number | null
}
export interface DetailExercice {
  enonce: string
  difficulte: number
  indication: string | null
  type_raisonnement: CodeLibelle | null
  corrige: string | null
  /** Exercice donné par sa classe : le corrigé attend la correction de sa copie. */
  corrige_apres_copie: boolean
}
export interface DetailCours {
  contenu: string
}
export interface RessourceDetail extends RessourceResume {
  indexable: boolean
  licence: string
  source: string | null
  detail: DetailLivre | DetailFicheMethode | DetailQuiz | DetailExercice | DetailCours | null
}

// ---- quiz

export type ModeQuiz = 'ENTRAINEMENT' | 'EVALUATION'
export type StatutTentative = 'EN_COURS' | 'TERMINEE'
export type TypeQuestion = 'QCM' | 'NUMERIQUE' | 'TEXTE_LIBRE'

export interface QuizDisponible {
  id_ressource: string
  titre: string
  niveau: NiveauVue
  nombre_questions: number
  duree_minutes: number | null
  mention: Mention
  accessible: boolean
}
export interface QuestionPosee {
  id_question: string
  ordre: number
  type_question: TypeQuestion
  enonce: string
  options: string[] | null
  plusieurs_reponses: boolean
  points: DecimalLike
}
export interface Retour {
  ordre: number
  est_correcte: boolean | null
  bonne_reponse: string
  explication: string | null
}
export interface TentativeEtat {
  id_tentative: string
  mode: ModeQuiz
  date_debut: string
  id_ressource: string
  titre: string
  statut: StatutTentative
  total: number
  repondues: number
  question: QuestionPosee | null
  retour: Retour | null
}
export interface ReponsePayload {
  id_question: string
  choix?: number[]
  valeur?: string
  texte?: string
}
export interface ResultatQuestion {
  ordre: number
  type_question: TypeQuestion
  points: DecimalLike
  repondue: boolean
  est_correcte: boolean | null
  points_obtenus: DecimalLike | null
}
export interface Resultat {
  id_tentative: string
  titre: string
  mode: ModeQuiz
  date_debut: string
  date_fin: string
  score: DecimalLike
  score_max: DecimalLike
  total: number
  repondues: number
  a_corriger: number
  questions: ResultatQuestion[]
}
export interface CorrectionQuestion {
  id_question: string
  ordre: number
  type_question: TypeQuestion
  enonce: string
  options: string[] | null
  votre_reponse: string | null
  bonne_reponse: string
  explication: string | null
  correction_latex: string | null
  correction_validee: boolean
  points: DecimalLike
  est_correcte: boolean | null
  points_obtenus: DecimalLike | null
  auto_evaluation: boolean | null
  peut_s_auto_evaluer: boolean
}
export interface CorrectionDetaillee {
  id_tentative: string
  titre: string
  mode: ModeQuiz
  score: DecimalLike
  score_max: DecimalLike
  auto_evaluation_comptee: boolean
  questions: CorrectionQuestion[]
}
export interface TentativeResume {
  id_tentative: string
  id_ressource: string
  titre: string
  mode: ModeQuiz
  statut: StatutTentative
  date_debut: string
  date_fin: string | null
  score: DecimalLike | null
  score_max: DecimalLike
}

// ---- assistant IA

export type MotifSignalement = 'ERREUR_MATHEMATIQUE' | 'SOURCE_ABSENTE_OU_ERRONEE' | 'REPONSE_INCOMPLETE' | 'AUTRE'

export interface StatutAssistant {
  actif: boolean
  fournisseur: string
  quota_journalier: number
  motifs_signalement: MotifSignalement[]
  message: string
}
export interface SourceIA {
  titre: string
  extrait: string
}
export interface ReponseAssistant {
  statut: 'REPONDUE' | 'INFORMATION_ABSENTE'
  reponse: string
  sources: SourceIA[]
}

// ---- progression, affectations

export interface NotionProgression {
  code: string
  notion: string
  pourcentage: number
  score: DecimalLike
  score_max: DecimalLike
  quiz: number
  maitrise: Maitrise
}
export type StatutAffectation = 'FAIT' | 'A_FAIRE' | 'EN_RETARD' | 'NON_SUIVI'
export interface EtatAffectation {
  id_affectation: string
  titre: string
  statut: StatutAffectation
}
export interface MonAffectation {
  id_affectation: string
  groupe: string
  id_ressource: string | null
  id_parcours: string | null
  titre: string
  type_ressource: TypeRessource | null
  consigne: string | null
  date_affectation: string
  date_echeance: string | null
  statut: StatutAffectation
}

// ---- groupes et suivi

export interface GroupeResume {
  id_groupe: string
  nom: string
  niveau: NiveauCode | null
  date_creation: string
  nombre_apprenants: number
  nombre_affectations: number
  rattache_abonnement: boolean
}
export interface MembreVue {
  id_apprenant: string
  nom: string
  prenom: string
  date_ajout: string
}
export interface AffectationVue {
  id_affectation: string
  id_ressource: string | null
  id_parcours: string | null
  titre: string
  type_ressource: TypeRessource | null
  consigne: string | null
  date_affectation: string
  date_echeance: string | null
  faits: number | null
  destinataires: number
}
export interface InvitationVue {
  id_invitation: string
  email: string
  date_envoi: string
  refusee: boolean
  expiree: boolean
}
export interface GroupeDetail extends GroupeResume {
  apprenants: MembreVue[]
  invitations: InvitationVue[]
  affectations: AffectationVue[]
}
export interface NotionGroupe extends NotionProgression {
  apprenants: number
}
export interface SuiviApprenant {
  id_apprenant: string
  nom: string
  prenom: string
  donnees_visibles: boolean
  quiz_termines: number | null
  pourcentage: number | null
  notions: NotionProgression[]
  affectations: EtatAffectation[]
}
export interface SemaineSuivi {
  debut: string
  quiz: number
  pourcentage: number
}
export interface SuiviGroupe {
  id_groupe: string
  nom: string
  apprenants: SuiviApprenant[]
  notions: NotionGroupe[]
  a_renforcer: string[]
  evolution: SemaineSuivi[]
  criteres: RepartitionCritereVue[]
  erreurs: ErreursClasseVue
}

// ---- équipe d'un établissement

export type StatutMembre = 'MEMBRE' | 'INVITE' | 'REFUSE' | 'EXPIRE'
export interface MembreVueEquipe {
  id_membre: string
  email: string
  nom: string | null
  prenom: string | null
  statut: StatutMembre
  date_envoi: string
}
export interface ClasseEtablissement {
  id_groupe: string
  nom: string
  niveau: NiveauCode | null
  enseignant: string
  rattachee: boolean
  eleves: number
  travaux_donnes: number
  travail_fait: number | null
  reussite: number | null
  a_renforcer: string[]
}
export interface EquipeVue {
  etablissement: string
  effectif_min: number
  enseignants: number
  eleves: number
  equipe: MembreVueEquipe[]
  classes: ClasseEtablissement[]
}
export interface EquipeInvitee {
  resultats: InvitationResultat[]
}
export interface EtablissementEnseignant {
  id_membre: string
  etablissement: string
  ville: string
  membre: boolean
  date_envoi: string
}

// ---- suivi d'un élève (parent, enseignant) et exercices adaptés

export interface TravailSuivi {
  id_affectation: string
  titre: string
  type_ressource: TypeRessource | null
  classe: string
  enseignant: string
  consigne: string | null
  date_affectation: string
  date_echeance: string | null
  statut: StatutAffectation
  id_copie: string | null
  date_rendu: string | null
  date_correction: string | null
  note: DecimalLike | null
  commentaire: string | null
}
export interface ResultatQuiz {
  titre: string
  date_fin: string
  pourcentage: number
}
export interface SuiviEleve {
  id_apprenant: string
  prenom: string
  nom: string
  niveau: NiveauCode | null
  quiz_termines: number
  pourcentage: number | null
  derniere_activite: string | null
  activites_7_jours: number
  travaux: TravailSuivi[]
  resultats: ResultatQuiz[]
  evolution: SemaineSuivi[]
  notions: NotionProgression[]
  a_renforcer: string[]
  criteres: SuiviCritereVue[]
  erreurs: ErreursEleveVue
}
export type Raison = 'A_RENFORCER' | 'OBJECTIF' | 'NIVEAU' | 'REVISION'
export interface SuggestionVue {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  resume: string
  notions: CodeLibelle[]
  difficulte: number | null
  raison: Raison
}
export interface SuiviEnfant extends SuiviEleve {
  conseils: OrientationVue[]
  suggestions: SuggestionVue[]
}
export interface EnfantTableau extends EnfantVue {
  a_faire: number | null
  en_retard: number | null
  prochaine_echeance: string | null
  pourcentage: number | null
  activites_7_jours: number | null
  derniere_note: DecimalLike | null
  derniere_note_titre: string | null
  a_renforcer: string[]
  tuteurs_en_attente: number
}

// ---- espace de l'enseignant : invitations, contenus de classe, copies

export type ResultatInvitation = 'ENVOYEE' | 'EMAIL_NON_ENVOYE' | 'DEJA_MEMBRE' | 'DEJA_INVITEE' | 'REFUSEE'
export interface InvitationResultat {
  email: string
  resultat: ResultatInvitation
}
export interface InvitationsEnvoyees {
  resultats: InvitationResultat[]
  invitations: InvitationVue[]
}
export interface InvitationRecue {
  id_invitation: string
  classe: string
  enseignant: string
  date_envoi: string
}
export type TypeContenu = 'COURS' | 'EXERCICE' | 'QUIZ'
export interface ContenuResume {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  resume: string
  niveau: NiveauVue
  notions: CodeLibelle[]
  date_creation: string
  nombre_questions: number | null
  classes: string[]
}
export interface ContenuDetail extends ContenuResume {
  texte: string | null
  indication: string | null
  corrige: string | null
  duree_minutes: number | null
  questions: QuestionConception[]
  questions_modifiables: boolean
}
export interface CopieVue extends Appreciations {
  texte: string
  date_rendu: string
  en_retard: boolean
  note: DecimalLike | null
  commentaire: string | null
  date_correction: string | null
}
export interface TravailVue extends MonAffectation {
  enseignant: string
  texte: string | null
  indication: string | null
  corrige: string | null
  copie: CopieVue | null
  pages: string[]
}
export interface CopieRecue {
  id_copie: string
  classe: string
  titre: string
  prenom: string
  nom: string
  date_rendu: string
  en_retard: boolean
  note: DecimalLike | null
  date_correction: string | null
}
export interface CopieDetail extends CopieRecue, Appreciations {
  pages: string[]
  enonce: string
  corrige: string | null
  texte: string
  commentaire: string | null
}

// ---- parcours

export interface EtapeVue {
  ordre: number
  id_ressource: string
  titre: string
  type_ressource: TypeRessource
  statut: StatutAffectation | null
}
export interface ParcoursResume {
  id_parcours: string
  titre: string
  description: string | null
  date_creation: string
  nombre_etapes: number
}
export interface ParcoursDetail extends ParcoursResume {
  etapes: EtapeVue[]
  etape_courante: number | null
}

// ---- famille, liens, tuteur

export type StatutLien = 'EN_ATTENTE' | 'VERIFIE'
export type MoyenVerificationLien = 'ACCORD_PARENTAL' | 'CONFIRMATION_APPRENANT' | 'CONFIRMATION_PARENT'
export type LienParente = 'MERE' | 'PERE' | 'TUTEUR_LEGAL' | 'AUTRE_RESPONSABLE'

export interface EnfantVue {
  id_lien: string
  id_enfant: string
  prenom: string
  nom: string
  lien_parente: LienParente
  statut: StatutLien
  moyen_verification: MoyenVerificationLien | null
  date_verification: string | null
}
export interface ProgressionEnfant {
  id_enfant: string
  prenom: string
  quiz_termines: number
  pourcentage: number | null
  notions: NotionProgression[]
  affectations: EtatAffectation[]
}
export interface LienVue {
  id: string
  prenom: string
  nom: string
  statut: StatutLien
  date_verification: string | null
}
export interface MesLiens {
  parents: LienVue[]
  tuteurs: LienVue[]
}
export interface ApprenantSuivi {
  id_rattachement: string
  id_apprenant: string
  prenom: string
  nom: string
  statut: StatutLien
}
export interface NotionMinimale {
  code: string
  notion: string
  pourcentage: number
}
export interface SuiviMinimal {
  id_apprenant: string
  prenom: string
  notions: NotionMinimale[]
}
export interface OrientationVue {
  id_orientation: string
  tuteur: string
  message: string
  id_ressource: string | null
  titre_ressource: string | null
  date_orientation: string
  date_lecture: string | null
}

// ---- conception et relecture

export type StatutRessource =
  | 'BROUILLON'
  | 'COMPILE'
  | 'EN_ATTENTE_RELECTURE'
  | 'VALIDE'
  | 'REFUSE'
  | 'PUBLIE'
  | 'CLASSE'
export type StatutCompilation = 'COMPILE' | 'ERREUR'
export type DecisionRelecture = 'VALIDE' | 'REFUSE'
export type NatureDroits = 'CREATION_ORIGINALE' | 'CESSION_DROITS' | 'LICENCE_LIBRE'
export type TypeConception = 'LIVRE' | 'FICHE_METHODE'
export type MaitriseLatex = 'DEBUTANT' | 'INTERMEDIAIRE' | 'AVANCE'

export interface RelectureVue {
  numero_version: number | null
  date_soumission: string
  decision: DecisionRelecture | null
  motif: string | null
  date_decision: string | null
}
export interface CompilationVue {
  id_compilation: string
  statut_ressource: StatutRessource | null
  numero_version: number
  statut: StatutCompilation
  date_compilation: string
  duree_ms: number
  erreurs: string[]
  url_pdf: string | null
}
export interface VersionResume {
  numero: number
  commentaire: string | null
  date_creation: string
  derniere_compilation: CompilationVue | null
}
export interface VersionDetail extends VersionResume {
  contenu_latex: string
}
export interface BrouillonResume {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  statut: StatutRessource
  niveau: NiveauVue
  notions: CodeLibelle[]
  nombre_versions: number
  date_creation: string
}
export interface BrouillonDetail extends BrouillonResume {
  resume: string
  acces: NiveauAcces
  licence: string
  source: string | null
  detail: DetailFicheMethode | null
  versions: VersionResume[]
  relectures: RelectureVue[]
}
export interface QuestionConception {
  id_question: string
  ordre: number
  type_question: TypeQuestion
  enonce: string
  options: string[] | null
  bonnes_reponses: number[] | null
  valeur_attendue: DecimalLike | null
  tolerance: DecimalLike | null
  reponse_modele: string | null
  explication: string | null
  correction_latex: string | null
  correction_validee: boolean
  points: DecimalLike
}
export interface QuizConception {
  id_ressource: string
  titre: string
  resume: string
  statut: StatutRessource
  niveau: NiveauVue
  notions: CodeLibelle[]
  acces: NiveauAcces
  licence: string
  source: string | null
  duree_minutes: number | null
  points_total: DecimalLike
  questions: QuestionConception[]
  relectures: RelectureVue[]
}
export interface RessourceARelire {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  niveau: NiveauVue
  notions: CodeLibelle[]
  numero_version: number | null
  date_soumission: string
  dans_mes_niveaux: boolean
}
export interface RessourceARelireDetail extends RessourceARelire {
  resume: string
  acces: NiveauAcces
  licence: string
  source: string | null
  detail: DetailFicheMethode | null
  contenu_latex: string | null
  questions: QuestionConception[] | null
  url_pdf: string | null
  relectures: RelectureVue[]
}
export interface DecisionVue {
  id_ressource: string
  statut: StatutRessource
  decision: DecisionRelecture
  motif: string | null
}
export interface DroitsVue {
  nature: NatureDroits
  titulaire: string
  licence: string
  justificatif: string | null
  date_verification: string
}
export interface RessourceAdmin {
  id_ressource: string
  type_ressource: TypeRessource
  titre: string
  statut: StatutRessource
  acces: NiveauAcces
  licence: string
  indexable: boolean
  date_publication: string | null
  droits: DroitsVue | null
}

// ---- administration, consentements, droits

export interface CompteVue {
  id_utilisateur: string
  email: string
  nom: string
  prenom: string
  role: Role
  statut_compte: StatutCompte
  date_creation: string
}
export interface PageComptes {
  total: number
  comptes: CompteVue[]
}
export interface EvenementVue {
  id_evenement_audit: string
  date_heure: string
  type_evenement: string
  action: string
  details: string | null
  id_utilisateur: string | null
  id_utilisateur_auteur: string | null
}
export interface PageJournal {
  total: number
  evenements: EvenementVue[]
}
export type StatutDemandeRGPD = 'ENREGISTREE' | 'TRAITEE'
export type TypeDroit = 'ACCES' | 'RECTIFICATION' | 'EFFACEMENT' | 'AUTRE_DROIT_RGPD'
export interface DemandeDroitVue {
  id_demande_droit_rgpd: string
  type_droit: TypeDroit
  statut: StatutDemandeRGPD
  date_demande: string
  date_traitement: string | null
  echeance: string
}
export interface DemandeDroitAdmin extends DemandeDroitVue {
  id_utilisateur: string
  email: string
  en_retard: boolean
}
export interface DecisionRGPD {
  decision: boolean
  date_heure: string
}
export interface DemandeParentaleEtat {
  email_parent: string
  statut: StatutConsentementParental
  date_demande: string
  date_decision: string | null
  lien_valable_jusqu_au: string | null
}
export interface EtatConsentements {
  consentement_rgpd: boolean
  historique_rgpd: DecisionRGPD[]
  consentement_parental_requis: boolean
  demande_parentale: DemandeParentaleEtat | null
}
export interface DemandeVueParParent {
  prenom_enfant: string
  nom_enfant: string
  date_demande: string
  lien_valable_jusqu_au: string
}

// ---- abonnements, paiements, établissement

export type Periodicite = 'MENSUELLE' | 'ANNUELLE'
export type TypeTitulaire = 'PARTICULIER' | 'ETABLISSEMENT'
export type StatutAbonnement = 'EN_ATTENTE_PAIEMENT' | 'ACTIF' | 'SUSPENDU' | 'RESILIE' | 'ANNULE'
export type StatutPaiement = 'EN_COURS' | 'REUSSI' | 'REFUSE' | 'NON_ABOUTI'
export type StatutRemboursement = 'EN_COURS' | 'REUSSI' | 'REFUSE' | 'NON_ABOUTI'
export type MotifRemboursement = 'RETRACTATION' | 'GESTE_COMMERCIAL' | 'ERREUR' | 'LITIGE'
export type StatutLitige = 'OUVERT' | 'GAGNE' | 'PERDU'
export type TypeMoyenPaiement = 'CARTE'

export interface OffrePublique {
  id_offre: string
  code: string
  libelle: string
  description: string | null
  type_titulaire: TypeTitulaire
  periodicite: Periodicite
  nombre_places: number
  prix_ht_centimes: number
  taux_tva: DecimalLike
  prix_ttc_centimes: number
  prix_affiche: string
}
export interface OffreAdministration extends OffrePublique {
  active: boolean
  date_creation: string
  date_modification: string
}
export interface CatalogueOffres {
  souscription_ouverte: boolean
  cgv_version: string | null
  offres: OffrePublique[]
}
export interface AbonnementVue {
  id_abonnement: string
  id_offre: string
  libelle_offre: string
  statut: StatutAbonnement
  id_souscripteur: string
  id_beneficiaire: string | null
  id_etablissement: string | null
  periodicite: Periodicite
  prix_ht_centimes: number
  taux_tva: DecimalLike
  prix_ttc_centimes: number
  prix_affiche: string
  nombre_places: number
  places_attribuees: number
  version_cgv: string
  date_acceptation_cgv: string
  date_souscription: string
  date_debut: string | null
  fin_periode: string | null
  date_fin_grace: string | null
  date_fin: string | null
  renouvellement_auto: boolean
  id_offre_suivante: string | null
}
export interface PlaceVue {
  numero: number
  id_utilisateur: string | null
  nom: string | null
  prenom: string | null
  id_groupe: string | null
  date_attribution: string | null
}
export interface PlacesVue {
  id_abonnement: string
  statut: StatutAbonnement
  nombre_places: number
  attribuees: number
  places: PlaceVue[]
}
export interface BilanPlaces {
  places: number
}
export interface TableauDeBord {
  abonnements_par_statut: Record<string, number>
  encaisse_mois_centimes: number
  rembourse_mois_centimes: number
  encaisse_total_centimes: number
  rembourse_total_centimes: number
  paiements_refuses_30_jours: number
  paiements_en_suspens: number
  renouvellements_7_jours: number
  resiliations_en_attente: number
  litiges_ouverts: number
  places_attribuees: number
  places_total: number
  derniers_evenements: { date_evenement: string; type_evenement: string; action: string; details: string | null }[]
}
export interface CGVVue {
  version: string
  contenu: string
  date_publication: string
  date_validation_juridique: string
}
export interface CGVResume {
  id_cgv: string
  version: string
  juriste: string
  date_validation_juridique: string
  date_publication: string
}
export interface MoyenPaiementVue {
  id_moyen_paiement: string
  type_moyen: TypeMoyenPaiement
  marque: string
  derniers_chiffres: string
  mois_expiration: number
  annee_expiration: number
  actif: boolean
  date_creation: string
}
export interface PaiementVue {
  id_paiement: string
  id_abonnement: string
  id_facture: string | null
  statut: StatutPaiement
  motif: 'PREMIERE_PERIODE' | 'RENOUVELLEMENT' | 'REPRISE'
  montant_ttc_centimes: number
  reference: string
  code_refus: string | null
  periode_debut: string
  periode_fin: string
  date_creation: string
  date_reglement: string | null
}
export interface FactureVue {
  id_facture: string
  id_paiement: string
  id_abonnement: string
  numero: string
  date_emission: string
  client: string
  emetteur: string
  designation: string
  quantite: number
  montant_ht_centimes: number
  montant_tva_centimes: number
  montant_ttc_centimes: number
  taux_tva: DecimalLike
  mentions: string
}
export interface AvoirVue {
  id_avoir: string
  id_remboursement: string
  id_facture: string
  numero: string
  date_emission: string
  client: string
  emetteur: string
  designation: string
  montant_ht_centimes: number
  montant_tva_centimes: number
  montant_ttc_centimes: number
  taux_tva: DecimalLike
  mentions: string
}
export interface RemboursementVue {
  id_remboursement: string
  id_paiement: string
  id_avoir: string | null
  statut: StatutRemboursement
  motif: MotifRemboursement
  montant_centimes: number
  reference: string
  code_refus: string | null
  commentaire: string | null
  date_creation: string
  date_reglement: string | null
}
export interface LitigeVue {
  id_litige: string
  id_paiement: string
  montant_centimes: number
  motif: string
  reference_prestataire: string
  statut: StatutLitige
  date_ouverture: string
  date_cloture: string | null
}

// ---- profils par rôle (PUT /profil/…)

export type ObjectifApprentissage = 'SOUTIEN' | 'REVISION_EXAMEN' | 'APPROFONDISSEMENT' | 'REMISE_A_NIVEAU'
export type StatutEnseignant = 'PRIMAIRE' | 'COLLEGE' | 'LYCEE' | 'SUPERIEUR' | 'FORMATEUR' | 'AUTRE'
export type UsagePrevu = 'SUIVRE_CLASSES' | 'ASSIGNER_QUIZ' | 'CONSTRUIRE_PARCOURS' | 'AUTRE'
export type TypeEtablissement = 'ECOLE' | 'COLLEGE' | 'LYCEE' | 'SUPERIEUR' | 'ORGANISME_FORMATION' | 'AUTRE'
export type QualificationRelecteur = 'AGREGATION' | 'CAPES' | 'DOCTORAT' | 'MASTER' | 'AUTRE'
export type FonctionEtablissement =
  | 'CHEF_ETABLISSEMENT'
  | 'DIRECTEUR'
  | 'GESTIONNAIRE'
  | 'RESPONSABLE_NUMERIQUE'
  | 'AUTRE'

export interface ProfilApprenantFormulaire {
  date_naissance: string
  niveau: NiveauCode
  email_parent?: string | null
  etablissement_frequente?: string | null
  notions_a_renforcer?: string[]
  objectif?: ObjectifApprentissage | null
}
export interface EnfantRattache {
  email: string
  lien_parente: LienParente
  attestation_autorite_parentale: boolean
}
export interface ProfilParentFormulaire {
  enfants: EnfantRattache[]
  telephone?: string | null
}
export interface ProfilEnseignantFormulaire {
  statut_enseignant: StatutEnseignant
  niveaux_enseignes: NiveauCode[]
  etablissement_nom: string
  type_etablissement: TypeEtablissement
  ville?: string | null
  pays?: string | null
  annees_experience?: number | null
  usage_prevu?: UsagePrevu[]
}
export interface ProfilConcepteurFormulaire {
  qualification: string
  notions_maitrisees: string[]
  niveaux_vises: NiveauCode[]
  maitrise_latex: MaitriseLatex
  organisation_origine?: string | null
  presentation?: string | null
  engagement_droits_auteur: boolean
}
export interface ProfilRelecteurFormulaire {
  qualification: QualificationRelecteur
  domaines_relecture: string[]
  niveaux_relus: NiveauCode[]
  annees_experience?: number | null
  disponibilite_heures_semaine?: number | null
  declaration_conflit_interets: boolean
  engagement_charte: boolean
}
export interface EtablissementFormulaire {
  nom: string
  type_etablissement: TypeEtablissement
  adresse: string
  code_postal?: string | null
  ville: string
  pays: string
  identifiant_officiel?: string | null
  nombre_apprenants_estime?: number | null
}
export interface ProfilAdministrateurEtablissementFormulaire {
  etablissement: EtablissementFormulaire
  fonction: FonctionEtablissement
  email_professionnel?: string | null
  telephone?: string | null
  attestation_habilitation: boolean
}

/** Rapport d'activité d'un établissement ; `null` : trop peu d'élèves pour afficher la valeur. */
export interface MesuresRapport {
  actifs: number | null
  quiz_termines: number | null
  copies_rendues: number | null
  copies_corrigees: number | null
  reussite: number | null
  reussite_precedente: number | null
}
export interface ClasseRapport {
  id_groupe: string
  nom: string
  niveau: NiveauCode | null
  enseignant: string
  eleves: number
  travaux_donnes: number
  mesures: MesuresRapport
  a_renforcer: string[]
}
export interface RapportVue {
  etablissement: string
  debut: string
  fin: string
  effectif_min: number
  enseignants: number
  eleves: number
  places: number | null
  places_attribuees: number | null
  travaux_donnes: number
  mesures: MesuresRapport
  classes: ClasseRapport[]
}

/** Battles de mathématiques (BT-01 à BT-05). */
export type FormatBattle = 'DUEL' | 'CLASSE' | 'EQUIPES'
export type EtatJoueur = 'A_JOUER' | 'EN_COURS' | 'FINI'
export interface ParticipantBattle {
  rang: number | null
  pseudonyme: string
  nom: string | null
  moi: boolean
  equipe: number | null
  points: number
  justes: number
  duree_ms: number
  fini: boolean
}
export interface EquipeBattle {
  equipe: number
  joueurs: number
  points_moyens: number
}
export interface CorrectionBattle {
  enonce: string
  bonne_reponse: string
  explication: string | null
  est_correcte: boolean | null
}
export interface BattleVue {
  id_battle: string
  format: FormatBattle
  titre: string
  niveau: NiveauCode
  classe: string | null
  code: string | null
  date_limite: string
  terminee: boolean
  questions: number
  joueurs: number
  etat: EtatJoueur | null
  mon_equipe: number | null
  victoire: boolean | null
  classement: ParticipantBattle[]
  equipes: EquipeBattle[]
  corrections: CorrectionBattle[]
}
export interface BadgeVue {
  code: string
  titre: string
  description: string
  valeur: number
  objectif: number
  obtenu: boolean
}
export interface BilanBattles {
  jouees: number
  victoires: number
  reussite: number | null
}
export interface EspaceBattles {
  pseudonyme: string | null
  niveau: NiveauCode
  duel_possible: boolean
  bilan: BilanBattles
  badges: BadgeVue[]
  a_rejoindre: BattleVue[]
  en_cours: BattleVue[]
  terminees: BattleVue[]
}
export interface QuestionBattleVue {
  question: QuestionPosee | null
  ordre: number
  total: number
  restant_ms: number
}
/** Ni choix ni valeur : question passée. */
export interface ReponseBattleFormulaire {
  id_question: string
  choix?: number[]
  valeur?: string
}
export interface RetourBattle {
  est_correcte: boolean
  points: number
  total_points: number
  fini: boolean
}
export interface LigneClassementVue {
  rang: number
  pseudonyme: string
  points: number
  victoires: number
  moi: boolean
}
export interface ClassementNiveau {
  niveau: NiveauCode
  depuis: string
  joueurs: number
  lignes: LigneClassementVue[]
}

/** Erreurs qui reviennent (DG-03). */
export type NatureErreur = 'SIGNE' | 'VIRGULE' | 'INCOMPLETE'
export interface HabitudeErreur {
  nature: NatureErreur
  questions: number
  exemples: { enonce: string; reponse: string }[]
}
export interface QuestionRateeVue {
  enonce: string
  quiz: string
  id_ressource: string | null
  reponse: string
  fautes: number
  meme_reponse: boolean
}
export interface ErreursEleveVue {
  habitudes: HabitudeErreur[]
  questions: QuestionRateeVue[]
}
export interface QuestionRateeClasseVue {
  enonce: string
  quiz: string
  eleves: number
  reponses: number
  reponse_frequente: string | null
  eleves_frequente: number
}
export interface ErreursClasseVue {
  habitudes: { nature: NatureErreur; eleves: number }[]
  questions: QuestionRateeClasseVue[]
}

/** Maîtrise d'une notion (DG-01) et rigueur des copies (DG-02). */
export type Maitrise = 'A_RENFORCER' | 'EN_COURS' | 'ACQUISE'
export type AppreciationCopie = 'A_REVOIR' | 'ASSEZ_BIEN' | 'BIEN'
export type Critere = 'RAISONNEMENT' | 'REDACTION' | 'CALCULS'
export interface Appreciations {
  raisonnement: AppreciationCopie | null
  redaction: AppreciationCopie | null
  calculs: AppreciationCopie | null
}
export interface AppreciationVue {
  titre: string
  date: string
  appreciation: AppreciationCopie
}
export interface SuiviCritereVue {
  critere: Critere
  appreciations: AppreciationVue[]
}
export interface RepartitionCritereVue {
  critere: Critere
  a_revoir: number
  assez_bien: number
  bien: number
}

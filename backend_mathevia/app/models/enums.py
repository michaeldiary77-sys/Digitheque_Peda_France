"""Domaines fermés de la zone 1 (ADR-03)."""

from __future__ import annotations

from enum import Enum


class RoleUtilisateur(str, Enum):
    """L'enseignant est aussi le tuteur de ses élèves : le rôle TUTEUR a été fusionné avec
    ENSEIGNANT_FORMATEUR (migration 0019). La valeur reste dans l'ENUM PostgreSQL, inutilisée."""

    APPRENANT = "APPRENANT"
    PARENT = "PARENT"
    ENSEIGNANT_FORMATEUR = "ENSEIGNANT_FORMATEUR"
    CONCEPTEUR = "CONCEPTEUR"
    RELECTEUR = "RELECTEUR"
    ADMINISTRATEUR = "ADMINISTRATEUR"
    ADMINISTRATEUR_ETABLISSEMENT = "ADMINISTRATEUR_ETABLISSEMENT"


class StatutCompte(str, Enum):
    EN_ATTENTE_ACTIVATION = "EN_ATTENTE_ACTIVATION"
    ACTIF = "ACTIF"
    SUSPENDU = "SUSPENDU"
    ABONNEMENT_SUSPENDU = "ABONNEMENT_SUSPENDU"


class StatutConsentementParental(str, Enum):
    EN_ATTENTE = "EN_ATTENTE"
    CONFIRME = "CONFIRME"
    REFUSE = "REFUSE"


class TypeDroit(str, Enum):
    ACCES = "ACCES"
    RECTIFICATION = "RECTIFICATION"
    EFFACEMENT = "EFFACEMENT"
    AUTRE_DROIT_RGPD = "AUTRE_DROIT_RGPD"


class StatutDemandeRGPD(str, Enum):
    ENREGISTREE = "ENREGISTREE"
    TRAITEE = "TRAITEE"


class TypeEvenementAudit(str, Enum):
    MODIFICATION_COMPTE = "MODIFICATION_COMPTE"
    DROIT_RGPD = "DROIT_RGPD"
    OFFRE = "OFFRE"
    SOUSCRIPTION = "SOUSCRIPTION"
    PAIEMENT = "PAIEMENT"
    ECHEC_PAIEMENT = "ECHEC_PAIEMENT"
    RESILIATION = "RESILIATION"
    REMBOURSEMENT = "REMBOURSEMENT"
    CONNEXION_ECHOUEE = "CONNEXION_ECHOUEE"
    CONTENU = "CONTENU"  # Sprint 8 : relecture, droits d'auteur, publication


# ---- Profils par rôle (Sprint 2, annexe A du livrable 1). Listes provisoires (Q-22, H14).


class NiveauScolaire(str, Enum):
    CP = "CP"
    CE1 = "CE1"
    CE2 = "CE2"
    CM1 = "CM1"
    CM2 = "CM2"
    SIXIEME = "6E"
    CINQUIEME = "5E"
    QUATRIEME = "4E"
    TROISIEME = "3E"
    SECONDE = "2NDE"
    PREMIERE = "1RE"
    TERMINALE = "TERMINALE"
    POST_BAC = "POST_BAC"


class ObjectifApprentissage(str, Enum):
    SOUTIEN = "SOUTIEN"
    REVISION_EXAMEN = "REVISION_EXAMEN"
    APPROFONDISSEMENT = "APPROFONDISSEMENT"
    REMISE_A_NIVEAU = "REMISE_A_NIVEAU"


class StatutEnseignant(str, Enum):
    PRIMAIRE = "PRIMAIRE"
    COLLEGE = "COLLEGE"
    LYCEE = "LYCEE"
    SUPERIEUR = "SUPERIEUR"
    FORMATEUR = "FORMATEUR"
    AUTRE = "AUTRE"


class TypeEtablissement(str, Enum):
    ECOLE = "ECOLE"
    COLLEGE = "COLLEGE"
    LYCEE = "LYCEE"
    SUPERIEUR = "SUPERIEUR"
    ORGANISME_FORMATION = "ORGANISME_FORMATION"
    AUTRE = "AUTRE"


class TypeAccompagnement(str, Enum):
    SOUTIEN_BENEVOLE = "SOUTIEN_BENEVOLE"
    TUTEUR_PARTICULIER = "TUTEUR_PARTICULIER"
    ASSOCIATION = "ASSOCIATION"
    ACCOMPAGNEMENT_FAMILIAL = "ACCOMPAGNEMENT_FAMILIAL"
    AUTRE = "AUTRE"


class MaitriseLatex(str, Enum):
    DEBUTANT = "DEBUTANT"
    INTERMEDIAIRE = "INTERMEDIAIRE"
    AVANCE = "AVANCE"


class QualificationRelecteur(str, Enum):
    AGREGATION = "AGREGATION"
    CAPES = "CAPES"
    DOCTORAT = "DOCTORAT"
    MASTER = "MASTER"
    AUTRE = "AUTRE"


class PerimetreAdministration(str, Enum):
    COMPTES_ROLES = "COMPTES_ROLES"
    JOURNAL_AUDIT = "JOURNAL_AUDIT"
    DROITS_RGPD = "DROITS_RGPD"
    OFFRES_ABONNEMENTS = "OFFRES_ABONNEMENTS"
    CONTENUS_INDEXATION = "CONTENUS_INDEXATION"


class FonctionEtablissement(str, Enum):
    CHEF_ETABLISSEMENT = "CHEF_ETABLISSEMENT"
    DIRECTEUR = "DIRECTEUR"
    GESTIONNAIRE = "GESTIONNAIRE"
    RESPONSABLE_NUMERIQUE = "RESPONSABLE_NUMERIQUE"
    AUTRE = "AUTRE"


class LienParente(str, Enum):
    MERE = "MERE"
    PERE = "PERE"
    TUTEUR_LEGAL = "TUTEUR_LEGAL"
    AUTRE_RESPONSABLE = "AUTRE_RESPONSABLE"


# ---- Ressources (Sprint 6, ADR-15).


class TypeRessource(str, Enum):
    LIVRE = "LIVRE"
    FICHE_METHODE = "FICHE_METHODE"
    QUIZ = "QUIZ"
    EXERCICE = "EXERCICE"
    COURS = "COURS"  # d'un enseignant pour ses classes (0019) ou du catalogue (ADR-30)


class NiveauAcces(str, Enum):
    """T-S6-07 : PUBLIC (visiteurs), CONNECTE (compte actif), ABONNE (abonnés, Sprint 13)."""

    PUBLIC = "PUBLIC"
    CONNECTE = "CONNECTE"
    ABONNE = "ABONNE"


class StatutRessource(str, Enum):
    """Cycle C31 (Sprint 8, ADR-17) : BROUILLON → COMPILE → EN_ATTENTE_RELECTURE →
    VALIDE | REFUSE → PUBLIE. Transitions : `app/services/cycle_ressource.py`.

    CLASSE (0019) : contenu d'un enseignant, visible seulement des classes à qui il est donné.
    Jamais au catalogue, ni en relecture, ni publiable."""

    BROUILLON = "BROUILLON"
    COMPILE = "COMPILE"
    EN_ATTENTE_RELECTURE = "EN_ATTENTE_RELECTURE"
    VALIDE = "VALIDE"
    REFUSE = "REFUSE"
    PUBLIE = "PUBLIE"
    CLASSE = "CLASSE"


class StatutCompilation(str, Enum):
    """Sprint 7 (T-S7-08) : la compilation est synchrone ; seul le résultat est enregistré."""

    COMPILE = "COMPILE"
    ERREUR = "ERREUR"


class DecisionRelecture(str, Enum):
    """Sprint 8 (C29) : un refus porte toujours un motif."""

    VALIDE = "VALIDE"
    REFUSE = "REFUSE"


class NatureDroits(str, Enum):
    """Sprint 8 (T-S8-07) : fondement de la diffusion, vérifié par un administrateur."""

    CREATION_ORIGINALE = "CREATION_ORIGINALE"
    CESSION_DROITS = "CESSION_DROITS"
    LICENCE_LIBRE = "LICENCE_LIBRE"


class TypeQuestion(str, Enum):
    """Sprint 9 : QCM et NUMERIQUE sont corrigés automatiquement ; TEXTE_LIBRE ne l'est pas
    (C61, correction au Sprint 10)."""

    QCM = "QCM"
    NUMERIQUE = "NUMERIQUE"
    TEXTE_LIBRE = "TEXTE_LIBRE"


class StatutTentative(str, Enum):
    EN_COURS = "EN_COURS"
    TERMINEE = "TERMINEE"


class AppreciationCopie(str, Enum):
    """0024 : avis de l'enseignant sur un critère d'une copie."""

    A_REVOIR = "A_REVOIR"
    ASSEZ_BIEN = "ASSEZ_BIEN"
    BIEN = "BIEN"


class FormatBattle(str, Enum):
    """0023 : duel entre deux élèves, ou Battle d'une classe (chacun pour soi, ou deux équipes)."""

    DUEL = "DUEL"
    CLASSE = "CLASSE"
    EQUIPES = "EQUIPES"


class ModeQuiz(str, Enum):
    """Sprint 10 : ENTRAINEMENT (retour après chaque réponse, auto-évaluation comptée) ou
    EVALUATION (aucun retour avant la fin, auto-évaluation non comptée)."""

    ENTRAINEMENT = "ENTRAINEMENT"
    EVALUATION = "EVALUATION"


# ---- Sprint 12 : liens parent-enfant et tuteur vérifiés (ADR-21).


class StatutLien(str, Enum):
    """Un lien déclaré ne donne accès à rien tant qu'il n'est pas vérifié (T-S12-05)."""

    EN_ATTENTE = "EN_ATTENTE"
    VERIFIE = "VERIFIE"


class MoyenVerificationLien(str, Enum):
    ACCORD_PARENTAL = "ACCORD_PARENTAL"  # accord parental confirmé depuis l'adresse du parent
    CONFIRMATION_APPRENANT = "CONFIRMATION_APPRENANT"  # l'apprenant de 15 ans ou plus
    CONFIRMATION_PARENT = "CONFIRMATION_PARENT"  # le parent vérifié (tuteur d'un mineur)


# ---- Sprint 13 : offres, CGV et souscription (ADR-22, conditionnel).


class TypeTitulaire(str, Enum):
    PARTICULIER = "PARTICULIER"  # un apprenant (lui-même s'il est majeur, ou par son parent)
    ETABLISSEMENT = "ETABLISSEMENT"  # un établissement, par son administrateur


class Periodicite(str, Enum):
    MENSUELLE = "MENSUELLE"
    ANNUELLE = "ANNUELLE"


class StatutAbonnement(str, Enum):
    """Transitions (Sprint 14, ADR-23) : `app.services.paiements.TRANSITIONS`."""

    EN_ATTENTE_PAIEMENT = "EN_ATTENTE_PAIEMENT"
    ACTIF = "ACTIF"
    SUSPENDU = "SUSPENDU"
    RESILIE = "RESILIE"
    ANNULE = "ANNULE"


# ---- Paiement et facturation (Sprint 14, ADR-23, conditionnel)


class TypeMoyenPaiement(str, Enum):
    CARTE = "CARTE"


class MotifPaiement(str, Enum):
    PREMIERE_PERIODE = "PREMIERE_PERIODE"  # après la souscription
    RENOUVELLEMENT = "RENOUVELLEMENT"  # échéance, ou régularisation pendant le délai de grâce
    REPRISE = "REPRISE"  # abonnement suspendu : nouvelle période à partir du paiement


class StatutPaiement(str, Enum):
    EN_COURS = "EN_COURS"  # demandé au prestataire, réponse pas encore connue
    REUSSI = "REUSSI"
    REFUSE = "REFUSE"
    NON_ABOUTI = "NON_ABOUTI"  # le prestataire confirme n'avoir rien débité


# ---- Gestion des abonnements (Sprint 15, ADR-24, conditionnel)


class MotifRemboursement(str, Enum):
    RETRACTATION = "RETRACTATION"  # demandée par l'abonné dans le délai légal
    GESTE_COMMERCIAL = "GESTE_COMMERCIAL"
    ERREUR = "ERREUR"
    LITIGE = "LITIGE"  # contestation perdue auprès de la banque


class StatutRemboursement(str, Enum):
    EN_COURS = "EN_COURS"
    REUSSI = "REUSSI"
    REFUSE = "REFUSE"
    NON_ABOUTI = "NON_ABOUTI"


class StatutLitige(str, Enum):
    OUVERT = "OUVERT"
    GAGNE = "GAGNE"
    PERDU = "PERDU"

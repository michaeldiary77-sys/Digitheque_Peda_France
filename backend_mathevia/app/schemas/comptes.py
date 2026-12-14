"""Formats de l'inscription, des profils (Sprint 2, H26 v2) et des consentements (Sprint 4)."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

import email_validator
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.config import parametres
from app.models import (
    FonctionEtablissement,
    LienParente,
    MaitriseLatex,
    NiveauScolaire,
    ObjectifApprentissage,
    QualificationRelecteur,
    RoleUtilisateur,
    StatutCompte,
    StatutConsentementParental,
    StatutEnseignant,
    TypeAccompagnement,
    TypeEtablissement,
)

# ADR-10 : les jeux d'essai et les tests utilisent des adresses en `.invalid`, domaine
# réservé que email-validator refuse par défaut. On ne l'autorise que hors production.
if parametres.environnement != "production" and (
    "invalid" in email_validator.SPECIAL_USE_DOMAIN_NAMES
):
    email_validator.SPECIAL_USE_DOMAIN_NAMES.remove("invalid")


class RoleInscription(StrEnum):
    """C65 : 4 rôles à choix libre ; tout autre rôle est refusé (422)."""

    APPRENANT = "APPRENANT"
    PARENT = "PARENT"
    ENSEIGNANT_FORMATEUR = "ENSEIGNANT_FORMATEUR"
    TUTEUR = "TUTEUR"


def _minuscules(valeur: str) -> str:
    return valeur.strip().lower()


Email = Annotated[EmailStr, AfterValidator(_minuscules)]  # ADR-09
TexteNonVide = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Telephone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+\d{6,15}$")]
Pays = Annotated[  # code ISO 3166 à 2 lettres, stocké en majuscules
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z]{2}$"),
    AfterValidator(str.upper),
]
Notions = Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=80)]], Field()]


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Inscription(Formulaire):
    """C63 : 5 champs, plus la décision RGPD demandée avant la création (C1, DS_02).

    `consentement_rgpd` doit être présent : faux enregistre un refus anonyme (H27) et
    aucun compte n'est créé.
    """

    email: Email
    mot_de_passe: str = Field(min_length=10, max_length=128)
    nom: TexteNonVide
    prenom: TexteNonVide
    role: RoleInscription
    consentement_rgpd: bool
    # Jeton reçu après confirmation du code envoyé par e-mail (`/auth/verification-email`).
    # Exigé quand VERIFICATION_EMAIL_OBLIGATOIRE=oui (défaut).
    jeton_verification_email: str | None = Field(default=None, min_length=20, max_length=100)


class DemandeCodeEmail(Formulaire):
    """Première étape de l'inscription : l'adresse à prouver."""

    email: Email


class ConfirmationCodeEmail(Formulaire):
    email: Email
    code: str = Field(pattern=r"^[0-9]{6}$", description="Code à 6 chiffres reçu par e-mail.")


class CodeEmailEnvoye(BaseModel):
    message: str
    validite_minutes: int


class EmailVerifie(BaseModel):
    email: str
    jeton_verification_email: str
    date_expiration: datetime


class EtapeSuivante(StrEnum):
    """DS_04 : où diriger l'utilisateur après la connexion (proposition H4, H26)."""

    CONSENTEMENT_RGPD = "CONSENTEMENT_RGPD"  # Sprint 4 : consentement retiré, à redonner
    COMPLETER_PROFIL = "COMPLETER_PROFIL"
    ATTENTE_CONSENTEMENT_PARENTAL = "ATTENTE_CONSENTEMENT_PARENTAL"
    ESPACE = "ESPACE"


class EtatCompte(BaseModel):
    id_utilisateur: UUID
    email: str
    nom: str
    prenom: str
    role: RoleUtilisateur
    statut_compte: StatutCompte
    profil_complet: bool
    consentement_rgpd: bool = True
    consentement_parental_requis: bool = False
    consentement_parental: StatutConsentementParental | None = None
    etape_suivante: EtapeSuivante = EtapeSuivante.ESPACE


class Connexion(Formulaire):
    email: Email
    mot_de_passe: str = Field(min_length=1, max_length=128)


class DemandeReinitialisation(Formulaire):
    email: Email


class Reinitialisation(Formulaire):
    jeton: str = Field(min_length=20, max_length=200)
    nouveau_mot_de_passe: str = Field(min_length=10, max_length=128)


class ProfilApprenantFormulaire(Formulaire):
    date_naissance: date
    niveau: NiveauScolaire
    etablissement_frequente: str | None = Field(default=None, min_length=2, max_length=120)
    objectif: ObjectifApprentissage | None = None
    notions_a_renforcer: Notions = Field(default_factory=list, max_length=10)
    # S4-4 : obligatoire si l'apprenant a moins de 15 ans et que l'accord n'est pas déjà donné.
    email_parent: Email | None = None


class EnfantRattache(Formulaire):
    email: Email
    lien_parente: LienParente
    attestation_autorite_parentale: bool

    @field_validator("attestation_autorite_parentale")
    @classmethod
    def _attestation_cochee(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("L'attestation d'autorité parentale est obligatoire.")
        return valeur


class ProfilParentFormulaire(Formulaire):
    enfants: list[EnfantRattache] = Field(min_length=1, max_length=10)
    telephone: Telephone | None = None


class UsagePrevu(StrEnum):
    SUIVRE_CLASSES = "SUIVRE_CLASSES"
    ASSIGNER_QUIZ = "ASSIGNER_QUIZ"
    CONSTRUIRE_PARCOURS = "CONSTRUIRE_PARCOURS"
    AUTRE = "AUTRE"


class ProfilEnseignantFormulaire(Formulaire):
    statut_enseignant: StatutEnseignant
    niveaux_enseignes: list[NiveauScolaire] = Field(min_length=1)
    etablissement_nom: str = Field(min_length=2, max_length=120)
    type_etablissement: TypeEtablissement
    ville: str | None = Field(default=None, min_length=2, max_length=80)
    pays: Pays | None = None
    annees_experience: int | None = Field(default=None, ge=0, le=50)
    usage_prevu: list[UsagePrevu] = Field(default_factory=list)


class ProfilTuteurFormulaire(Formulaire):
    type_accompagnement: TypeAccompagnement
    structure: str | None = Field(default=None, min_length=2, max_length=120)
    niveaux_accompagnes: list[NiveauScolaire] = Field(min_length=1)
    apprenants: list[Email] = Field(min_length=1, max_length=50)
    attestation_legitimite: bool

    @field_validator("attestation_legitimite")
    @classmethod
    def _attestation_cochee(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("L'attestation de légitimité est obligatoire.")
        return valeur


class ProfilConcepteurFormulaire(Formulaire):
    """Sprint 7 : profil du concepteur (rôle attribué par un administrateur, annexe A).

    L'engagement sur les droits d'auteur est obligatoire : le concepteur atteste que ses
    contenus sont originaux ou sous une licence qui en permet la diffusion (T-S6-10)."""

    qualification: str = Field(min_length=2, max_length=120)
    notions_maitrisees: Notions = Field(min_length=1, max_length=30)
    niveaux_vises: list[NiveauScolaire] = Field(min_length=1)
    maitrise_latex: MaitriseLatex
    organisation_origine: str | None = Field(default=None, min_length=2, max_length=120)
    presentation: str | None = Field(default=None, max_length=500)
    engagement_droits_auteur: bool

    @field_validator("engagement_droits_auteur")
    @classmethod
    def _engagement_coche(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("L'engagement sur les droits d'auteur est obligatoire.")
        return valeur


class ProfilRelecteurFormulaire(Formulaire):
    """Sprint 8 : profil du relecteur (rôle attribué par un administrateur, annexe A).

    La déclaration d'absence de conflit d'intérêts et l'engagement à respecter la charte
    de relecture sont obligatoires."""

    qualification: QualificationRelecteur
    domaines_relecture: Notions = Field(min_length=1, max_length=30)
    niveaux_relus: list[NiveauScolaire] = Field(min_length=1)
    annees_experience: int | None = Field(default=None, ge=0, le=50)
    disponibilite_heures_semaine: int | None = Field(default=None, ge=1, le=40)
    declaration_conflit_interets: bool
    engagement_charte: bool

    @field_validator("declaration_conflit_interets", "engagement_charte")
    @classmethod
    def _coche(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("Cette déclaration est obligatoire.")
        return valeur


# ---- consentements (Sprint 4)


class DecisionRGPD(BaseModel):
    decision: bool
    date_heure: datetime


class DemandeParentaleEtat(BaseModel):
    """Vue de l'apprenant sur sa demande la plus récente."""

    email_parent: str
    statut: StatutConsentementParental
    date_demande: datetime
    date_decision: datetime | None
    lien_valable_jusqu_au: datetime | None


class EtatConsentements(BaseModel):
    consentement_rgpd: bool
    historique_rgpd: list[DecisionRGPD]
    consentement_parental_requis: bool
    demande_parentale: DemandeParentaleEtat | None = None


class DemandeParentale(Formulaire):
    email_parent: Email


class LienParental(Formulaire):
    jeton: str = Field(min_length=20, max_length=200)


class ChoixParental(StrEnum):
    CONFIRME = "CONFIRME"
    REFUSE = "REFUSE"


class DecisionParentale(LienParental):
    decision: ChoixParental
    attestation_autorite_parentale: bool

    @field_validator("attestation_autorite_parentale")
    @classmethod
    def _attestation_cochee(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("L'attestation d'autorité parentale est obligatoire.")
        return valeur


class DemandeVueParParent(BaseModel):
    """Ce que voit le parent qui ouvre le lien : le minimum pour décider."""

    prenom_enfant: str
    nom_enfant: str
    date_demande: datetime
    lien_valable_jusqu_au: datetime


# ---- Sprint 13 : administrateur d'établissement (ADR-22)


class EtablissementFormulaire(Formulaire):
    nom: str = Field(min_length=2, max_length=200)
    type_etablissement: TypeEtablissement
    adresse: str = Field(min_length=3, max_length=300)
    code_postal: str | None = Field(default=None, min_length=2, max_length=12)
    ville: str = Field(min_length=2, max_length=120)
    pays: Pays
    identifiant_officiel: str | None = Field(default=None, min_length=2, max_length=40)
    nombre_apprenants_estime: int | None = Field(default=None, ge=1, le=100000)


class ProfilAdministrateurEtablissementFormulaire(Formulaire):
    """Le rôle est attribué par un administrateur ; le profil décrit l'établissement."""

    fonction: FonctionEtablissement
    etablissement: EtablissementFormulaire
    email_professionnel: Email | None = None
    telephone: Telephone | None = None
    attestation_habilitation: bool

    @field_validator("attestation_habilitation")
    @classmethod
    def _habilitation(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("Attestez être habilité à engager l'établissement.")
        return valeur

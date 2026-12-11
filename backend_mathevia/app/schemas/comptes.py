"""Formats de l'inscription et des profils (Sprint 2, formulaires H26 v2)."""

from __future__ import annotations

from datetime import date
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
    LienParente,
    NiveauScolaire,
    ObjectifApprentissage,
    RoleUtilisateur,
    StatutCompte,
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
    """C63 : 5 champs seulement."""

    email: Email
    mot_de_passe: str = Field(min_length=10, max_length=128)
    nom: TexteNonVide
    prenom: TexteNonVide
    role: RoleInscription


class EtapeSuivante(StrEnum):
    """DS_04 : où diriger l'utilisateur après la connexion (proposition H4, H26)."""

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
    consentement_parental_requis: bool = False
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

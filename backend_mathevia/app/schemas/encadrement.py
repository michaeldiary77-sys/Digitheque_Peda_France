"""Schémas du Sprint 12 : parcours, liens parent-enfant, tuteur et orientations (ADR-21)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import LienParente, MoyenVerificationLien, StatutLien, TypeRessource
from app.schemas.comptes import Email
from app.schemas.groupes import EtatAffectation, NotionProgression
from app.services.groupes import StatutAffectation


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _sans_blancs(valeur: str | None) -> str | None:
    if valeur is None:
        return None
    valeur = valeur.strip()
    if not valeur:
        raise ValueError("Le texte est vide.")
    return valeur


# ---- parcours (C27, C28)


class SaisieParcours(Formulaire):
    titre: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=2000)

    _titre = field_validator("titre", "description")(_sans_blancs)


class NouveauParcours(SaisieParcours):
    ressources: list[UUID] = Field(default_factory=list, max_length=50)


class Elements(Formulaire):
    """La liste complète, dans l'ordre voulu : elle remplace la précédente."""

    ressources: list[UUID] = Field(max_length=50)


class EtapeVue(BaseModel):
    ordre: int
    id_ressource: UUID
    titre: str
    type_ressource: TypeRessource
    statut: StatutAffectation | None = None  # vue de l'apprenant seulement


class ParcoursResume(BaseModel):
    id_parcours: UUID
    titre: str
    description: str | None
    date_creation: datetime
    nombre_etapes: int


class ParcoursDetail(ParcoursResume):
    etapes: list[EtapeVue]
    etape_courante: int | None = None  # apprenant : premier quiz non fait


# ---- liens parent-enfant


class NouvelEnfant(Formulaire):
    email: Email
    lien_parente: LienParente
    attestation_autorite_parentale: bool

    @field_validator("attestation_autorite_parentale")
    @classmethod
    def _attestation(cls, valeur: bool) -> bool:
        if not valeur:
            raise ValueError("L'attestation d'autorité parentale est obligatoire.")
        return valeur


class EnfantVue(BaseModel):
    id_lien: UUID
    id_enfant: UUID
    prenom: str
    nom: str
    lien_parente: LienParente
    statut: StatutLien
    moyen_verification: MoyenVerificationLien | None
    date_verification: datetime | None


class ProgressionEnfant(BaseModel):
    """C19 : la même progression que celle de l'enfant (C22), pour un lien vérifié."""

    id_enfant: UUID
    prenom: str
    quiz_termines: int
    pourcentage: int | None
    notions: list[NotionProgression]
    affectations: list[EtatAffectation]


class LienVue(BaseModel):
    """Vu par l'apprenant : qui demande à le suivre, et où en est la demande."""

    id: UUID
    prenom: str
    nom: str
    statut: StatutLien
    date_verification: datetime | None


class MesLiens(BaseModel):
    parents: list[LienVue]
    tuteurs: list[LienVue]


# ---- tuteur (H12)


class NouvelApprenantSuivi(Formulaire):
    email: Email


class ApprenantSuivi(BaseModel):
    id_rattachement: UUID
    id_apprenant: UUID
    prenom: str
    nom: str
    statut: StatutLien


class NotionMinimale(BaseModel):
    code: str
    notion: str
    pourcentage: int


class SuiviMinimal(BaseModel):
    """Strict nécessaire (proposition H12) : pourcentage par notion, rien d'autre."""

    id_apprenant: UUID
    prenom: str
    notions: list[NotionMinimale]


class NouvelleOrientation(Formulaire):
    message: str = Field(min_length=1, max_length=1000)
    id_ressource: UUID | None = None

    _message = field_validator("message")(_sans_blancs)


class OrientationVue(BaseModel):
    id_orientation: UUID
    tuteur: str  # prénom et nom
    message: str
    id_ressource: UUID | None
    titre_ressource: str | None
    date_orientation: datetime
    date_lecture: datetime | None

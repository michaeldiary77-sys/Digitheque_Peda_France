"""Schémas de l'espace enseignant : invitations, contenus de classe, copies (0019)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.models import AppreciationCopie, TypeRessource
from app.schemas.comptes import Email
from app.schemas.conception import Alignement, Formulaire
from app.schemas.groupes import InvitationVue, MonAffectation
from app.schemas.quiz import QuestionConception
from app.schemas.ressources import CodeLibelle, NiveauVue
from app.services.invitations import ResultatInvitation

Titre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Resume = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
TexteLong = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50000)]
Texte = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]
TexteCourt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


# ---- invitations


class NouvellesInvitations(Formulaire):
    emails: list[Email] = Field(min_length=1, max_length=40)


class InvitationResultat(BaseModel):
    email: str
    resultat: ResultatInvitation


class InvitationsEnvoyees(BaseModel):
    resultats: list[InvitationResultat]
    invitations: list[InvitationVue]  # état à jour de la classe


class InvitationRecue(BaseModel):
    id_invitation: UUID
    classe: str
    enseignant: str
    date_envoi: datetime


# ---- contenus


class TypeContenu(StrEnum):
    COURS = "COURS"
    EXERCICE = "EXERCICE"
    QUIZ = "QUIZ"


class SaisieContenu(Alignement):
    """`texte` : le cours ou l'énoncé de l'exercice (formules entre `$…$`)."""

    type_ressource: TypeContenu
    titre: Titre
    resume: Resume = ""
    texte: TexteLong | None = None
    indication: TexteCourt | None = None
    corrige: Texte | None = None
    duree_minutes: int | None = Field(default=None, ge=1, le=240)

    @model_validator(mode="after")
    def _champs_du_type(self) -> SaisieContenu:
        quiz = self.type_ressource is TypeContenu.QUIZ
        if quiz and self.texte is not None:
            raise ValueError("Un quiz se compose de questions, pas d'un texte.")
        if not quiz and self.texte is None:
            raise ValueError("Écrivez le texte du cours ou l'énoncé de l'exercice.")
        if not quiz and self.duree_minutes is not None:
            raise ValueError("La durée ne concerne que les quiz.")
        if self.type_ressource is not TypeContenu.EXERCICE and (self.indication or self.corrige):
            raise ValueError("L'indication et le corrigé ne concernent que les exercices.")
        return self


class ContenuResume(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource
    titre: str
    resume: str
    niveau: NiveauVue
    notions: list[CodeLibelle]
    date_creation: datetime
    nombre_questions: int | None  # quiz seulement
    classes: list[str]  # classes à qui il est donné


class ContenuDetail(ContenuResume):
    texte: str | None
    indication: str | None
    corrige: str | None
    duree_minutes: int | None
    questions: list[QuestionConception]
    questions_modifiables: bool


# ---- copies


class RenduCopie(Formulaire):
    """Texte vide accepté si la copie a au moins une photo."""

    texte: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20000)] = ""


class CorrectionCopie(Formulaire):
    note: Decimal | None = Field(default=None, ge=0, le=20, decimal_places=2)
    commentaire: TexteCourt | None = None
    raisonnement: AppreciationCopie | None = None
    redaction: AppreciationCopie | None = None
    calculs: AppreciationCopie | None = None

    @model_validator(mode="after")
    def _non_vide(self) -> CorrectionCopie:
        if not any(valeur is not None for valeur in self.model_dump().values()):
            raise ValueError("Donnez une note, un commentaire ou une appréciation.")
        return self


class Appreciations(BaseModel):
    """Avis de l'enseignant par critère (DG-02) ; None : pas apprécié."""

    raisonnement: AppreciationCopie | None
    redaction: AppreciationCopie | None
    calculs: AppreciationCopie | None


class CopieVue(Appreciations):
    texte: str
    date_rendu: datetime
    en_retard: bool
    note: Decimal | None
    commentaire: str | None
    date_correction: datetime | None


class TravailVue(MonAffectation):
    """Travail ouvert par l'élève. Le corrigé n'apparaît qu'une fois sa copie corrigée."""

    enseignant: str
    texte: str | None
    indication: str | None
    corrige: str | None
    copie: CopieVue | None
    pages: list[UUID]  # photos, même avant la remise


class CopieRecue(BaseModel):
    id_copie: UUID
    classe: str
    titre: str
    prenom: str
    nom: str
    date_rendu: datetime
    en_retard: bool
    note: Decimal | None
    date_correction: datetime | None


class CopieDetail(CopieRecue, Appreciations):
    enonce: str
    pages: list[UUID]
    corrige: str | None
    texte: str
    commentaire: str | None

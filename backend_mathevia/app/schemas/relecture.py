"""Formats de la relecture et de la publication (Sprint 8, contrat d'API de T-S8-02)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import (
    DecisionRelecture,
    NatureDroits,
    NiveauAcces,
    StatutRessource,
    TypeRessource,
)
from app.schemas.conception import RelectureVue
from app.schemas.quiz import QuestionConception
from app.schemas.ressources import CodeLibelle, DetailFicheMethode, NiveauVue

MOTIF_MIN = 10


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Decision(Formulaire):
    decision: DecisionRelecture
    motif: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _motif_si_refus(self) -> Decision:
        if self.decision is DecisionRelecture.REFUSE and (
            self.motif is None or len(self.motif.strip()) < MOTIF_MIN
        ):
            raise ValueError(f"Un refus doit être motivé ({MOTIF_MIN} caractères au moins).")
        return self


class RessourceARelire(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource
    titre: str
    niveau: NiveauVue
    notions: list[CodeLibelle]
    numero_version: int | None  # None pour un quiz
    date_soumission: datetime
    dans_mes_niveaux: bool


class RessourceARelireDetail(RessourceARelire):
    resume: str
    acces: NiveauAcces
    licence: str
    source: str | None
    detail: DetailFicheMethode | None
    contenu_latex: str | None  # documents LaTeX
    questions: list[QuestionConception] | None = None  # quiz (Sprint 9), avec les réponses
    url_pdf: str | None
    relectures: list[RelectureVue]


class DecisionVue(BaseModel):
    id_ressource: UUID
    statut: StatutRessource
    decision: DecisionRelecture
    motif: str | None


class SaisieDroits(Formulaire):
    nature: NatureDroits
    titulaire: str = Field(min_length=2, max_length=200)
    licence: str = Field(min_length=2, max_length=200)
    justificatif: str | None = Field(default=None, max_length=500)


class DroitsVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nature: NatureDroits
    titulaire: str
    licence: str
    justificatif: str | None
    date_verification: datetime


class RessourceAdmin(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource
    titre: str
    statut: StatutRessource
    acces: NiveauAcces
    licence: str
    indexable: bool
    date_publication: datetime | None
    droits: DroitsVue | None

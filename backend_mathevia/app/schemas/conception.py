"""Formats de l'espace concepteur (Sprint 7, contrat d'API de T-S7-02)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import (
    DecisionRelecture,
    NiveauAcces,
    NiveauScolaire,
    StatutCompilation,
    StatutRessource,
    TypeRessource,
)
from app.schemas.ressources import CodeLibelle, DetailFicheMethode, NiveauVue

LICENCE_PAR_DEFAUT = "CC BY-SA 4.0 — contenu original"
CONTENU_MAX = 1_000_000  # caractères ; la limite en Ko est LATEX_SOURCE_MAX_KO

CodeNotion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Etape = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TypeConception(StrEnum):
    """Types produits en LaTeX au Sprint 7 (quiz et exercices : sprints suivants)."""

    LIVRE = "LIVRE"
    FICHE_METHODE = "FICHE_METHODE"


class Alignement(Formulaire):
    niveau: NiveauScolaire
    notions: list[CodeNotion] = Field(min_length=1, max_length=20)


class NouvelleVersion(Formulaire):
    contenu_latex: str = Field(min_length=1, max_length=CONTENU_MAX)
    commentaire: str | None = Field(default=None, max_length=500)


class NouveauBrouillon(Alignement, NouvelleVersion):
    type_ressource: TypeConception
    titre: str = Field(min_length=1, max_length=200)
    resume: str = Field(min_length=1, max_length=1000)
    acces: NiveauAcces = NiveauAcces.CONNECTE
    licence: str = Field(default=LICENCE_PAR_DEFAUT, min_length=2, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    # fiche méthode uniquement
    objectif: str | None = Field(default=None, min_length=1, max_length=500)
    etapes: list[Etape] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _detail_selon_type(self) -> NouveauBrouillon:
        if self.type_ressource is TypeConception.FICHE_METHODE:
            if not self.objectif or not self.etapes:
                raise ValueError("Une fiche méthode demande un objectif et au moins une étape.")
        elif self.objectif is not None or self.etapes:
            raise ValueError("L'objectif et les étapes ne concernent que les fiches méthode.")
        return self


class CompilationVue(BaseModel):
    """Le journal brut de TeX n'est pas renvoyé : seules les erreurs utiles (ADR-16)."""

    id_compilation: UUID
    statut_ressource: StatutRessource | None = None  # après la compilation (C31, S8)
    numero_version: int
    statut: StatutCompilation
    date_compilation: datetime
    duree_ms: int
    erreurs: list[str]
    url_pdf: str | None


class VersionResume(BaseModel):
    numero: int
    commentaire: str | None
    date_creation: datetime
    derniere_compilation: CompilationVue | None


class VersionDetail(VersionResume):
    contenu_latex: str


class BrouillonResume(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource  # Sprint 9 : la liste inclut aussi les quiz
    titre: str
    statut: StatutRessource
    niveau: NiveauVue
    notions: list[CodeLibelle]
    nombre_versions: int
    date_creation: datetime


class RelectureVue(BaseModel):
    """Sprint 8 : le relecteur n'est pas nommé au concepteur. Quiz : pas de version."""

    numero_version: int | None
    date_soumission: datetime
    decision: DecisionRelecture | None
    motif: str | None
    date_decision: datetime | None


class BrouillonDetail(BrouillonResume):
    resume: str
    acces: NiveauAcces
    licence: str
    source: str | None
    detail: DetailFicheMethode | None
    versions: list[VersionResume]
    relectures: list[RelectureVue] = []

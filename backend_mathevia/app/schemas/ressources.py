"""Formats du référentiel et du catalogue (Sprint 6, contrat d'API de T-S6-02)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import NiveauAcces, NiveauScolaire, TypeRessource
from app.services.acces import Mention


class Lecture(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- référentiel


class CodeLibelle(Lecture):
    code: str
    libelle: str


class NiveauVue(Lecture):
    code: NiveauScolaire
    libelle: str


class CycleVue(CodeLibelle):
    niveaux: list[NiveauVue]


class NotionVue(CodeLibelle):
    theme: str
    cycle: str
    discipline: str


class TypeRaisonnementVue(CodeLibelle):
    description: str


class Referentiel(BaseModel):
    source: str
    cycles: list[CycleVue]
    disciplines: list[CodeLibelle]
    notions: list[NotionVue]
    types_raisonnement: list[TypeRaisonnementVue]


# ---- catalogue


class RessourceResume(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource
    titre: str
    resume: str
    discipline: CodeLibelle
    niveau: NiveauVue
    cycle: CodeLibelle
    notions: list[CodeLibelle]
    acces: NiveauAcces
    mention: Mention
    accessible: bool
    date_publication: datetime | None


class PageRessources(BaseModel):
    total: int
    ressources: list[RessourceResume]
    message: str | None = None


class DetailLivre(BaseModel):
    nombre_chapitres: int | None
    isbn: str | None


class DetailFicheMethode(BaseModel):
    objectif: str
    etapes: list[str]


class DetailQuiz(BaseModel):
    duree_minutes: int | None
    nombre_questions: int | None


class DetailExercice(BaseModel):
    enonce: str
    difficulte: int
    indication: str | None
    type_raisonnement: CodeLibelle | None
    corrige: str | None = None
    # Exercice donné par sa classe : le corrigé attend la correction de sa copie.
    corrige_apres_copie: bool = False


class DetailCours(BaseModel):
    contenu: str


class RessourceDetail(RessourceResume):
    indexable: bool = False  # Sprint 8 : marqueur posé à la publication
    licence: str
    source: str | None
    detail: DetailLivre | DetailFicheMethode | DetailQuiz | DetailExercice | DetailCours | None

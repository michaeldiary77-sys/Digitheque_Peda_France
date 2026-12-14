"""Formats des quiz : conception, passation, résultat (Sprint 9, contrat d'API de T-S9-02).

Sprint 10 (ADR-19) : modes, retour immédiat en entraînement, correction détaillée,
auto-évaluation du texte libre, liste et reprise des tentatives."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import (
    ModeQuiz,
    NiveauAcces,
    StatutRessource,
    StatutTentative,
    TypeQuestion,
)
from app.schemas.conception import LICENCE_PAR_DEFAUT, Alignement, RelectureVue
from app.schemas.ressources import CodeLibelle, NiveauVue
from app.services.acces import Mention

Option = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
OPTIONS_MAX = 10


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- conception (rôle CONCEPTEUR)


class NouveauQuiz(Alignement):
    titre: str = Field(min_length=1, max_length=200)
    resume: str = Field(min_length=1, max_length=1000)
    acces: NiveauAcces = NiveauAcces.CONNECTE
    licence: str = Field(default=LICENCE_PAR_DEFAUT, min_length=2, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    duree_minutes: int | None = Field(default=None, ge=1, le=240)


class SaisieQuestion(Formulaire):
    """Champs propres au type : QCM (`options`, `bonnes_reponses` numérotées à partir de 1),
    NUMERIQUE (`valeur_attendue`, `tolerance`), TEXTE_LIBRE (`reponse_modele`)."""

    type_question: TypeQuestion
    enonce: str = Field(min_length=1, max_length=2000)
    options: list[Option] | None = Field(default=None, max_length=OPTIONS_MAX)
    bonnes_reponses: list[int] | None = None
    valeur_attendue: Decimal | None = Field(default=None, max_digits=18, decimal_places=6)
    tolerance: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=6)
    reponse_modele: str | None = Field(default=None, max_length=2000)
    explication: str | None = Field(default=None, max_length=2000)
    # Sprint 10 : correction détaillée (texte et formules LaTeX `$…$`), validée à la relecture.
    correction_latex: str | None = Field(default=None, min_length=1, max_length=10000)
    points: Decimal = Field(default=Decimal(1), gt=0, le=100, decimal_places=2)

    @model_validator(mode="after")
    def _champs_du_type(self) -> SaisieQuestion:
        qcm = (self.options, self.bonnes_reponses)
        numerique = (self.valeur_attendue, self.tolerance)
        if self.type_question is TypeQuestion.QCM:
            if not self.options or len(self.options) < 2:
                raise ValueError("Un QCM propose au moins deux réponses.")
            bonnes = self.bonnes_reponses or []
            if not bonnes or len(set(bonnes)) != len(bonnes):
                raise ValueError("Indiquez la ou les bonnes réponses, sans doublon.")
            if not all(1 <= b <= len(self.options) for b in bonnes):
                raise ValueError("Une bonne réponse désigne une option qui n'existe pas.")
            if any(v is not None for v in numerique) or self.reponse_modele is not None:
                raise ValueError("Un QCM n'a ni valeur attendue ni réponse modèle.")
        elif self.type_question is TypeQuestion.NUMERIQUE:
            if self.valeur_attendue is None:
                raise ValueError("Une question numérique demande une valeur attendue.")
            if self.tolerance is None:
                self.tolerance = Decimal(0)
            if any(v is not None for v in qcm) or self.reponse_modele is not None:
                raise ValueError("Une question numérique n'a ni options ni réponse modèle.")
        elif any(v is not None for v in (*qcm, *numerique)):
            raise ValueError("Une question à texte libre n'a ni options ni valeur attendue.")
        return self


class QuestionConception(SaisieQuestion):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id_question: UUID
    ordre: int
    correction_validee: bool = False  # validée par le relecteur avec le quiz (Sprint 10)


class Ordre(Formulaire):
    questions: list[UUID] = Field(min_length=1)


class QuizConception(BaseModel):
    id_ressource: UUID
    titre: str
    resume: str
    statut: StatutRessource
    niveau: NiveauVue
    notions: list[CodeLibelle]
    acces: NiveauAcces
    licence: str
    source: str | None
    duree_minutes: int | None
    points_total: Decimal
    questions: list[QuestionConception]
    relectures: list[RelectureVue] = []


# ---- passation (rôle APPRENANT)


class QuizDisponible(BaseModel):
    id_ressource: UUID
    titre: str
    niveau: NiveauVue
    nombre_questions: int
    duree_minutes: int | None
    mention: Mention
    accessible: bool


class QuestionPosee(BaseModel):
    """Ce que voit l'apprenant : jamais la bonne réponse avant la fin (C9)."""

    id_question: UUID
    ordre: int
    type_question: TypeQuestion
    enonce: str
    options: list[str] | None
    plusieurs_reponses: bool
    points: Decimal


class Demarrage(Formulaire):
    mode: ModeQuiz = ModeQuiz.ENTRAINEMENT


class Retour(BaseModel):
    """Entraînement seulement : correction de la question qui vient d'être répondue."""

    ordre: int
    est_correcte: bool | None
    bonne_reponse: str
    explication: str | None


class TentativeEtat(BaseModel):
    id_tentative: UUID
    mode: ModeQuiz
    date_debut: datetime
    id_ressource: UUID
    titre: str
    statut: StatutTentative
    total: int
    repondues: int
    question: QuestionPosee | None  # None une fois toutes les questions répondues
    retour: Retour | None = None


class Reponse(Formulaire):
    """Une seule forme selon le type : `choix` (QCM, numéros à partir de 1), `valeur`
    (NUMERIQUE, texte : « 3,5 », « 3/4 »), `texte` (TEXTE_LIBRE)."""

    id_question: UUID
    choix: list[int] | None = Field(default=None, min_length=1, max_length=OPTIONS_MAX)
    valeur: str | None = Field(default=None, min_length=1, max_length=40)
    texte: str | None = Field(default=None, min_length=1, max_length=5000)

    @model_validator(mode="after")
    def _une_seule_forme(self) -> Reponse:
        if sum(v is not None for v in (self.choix, self.valeur, self.texte)) != 1:
            raise ValueError("Donnez une seule réponse : choix, valeur ou texte.")
        return self


class ResultatQuestion(BaseModel):
    ordre: int
    type_question: TypeQuestion
    points: Decimal
    repondue: bool
    est_correcte: bool | None  # None : texte libre, corrigé plus tard
    points_obtenus: Decimal | None


class Resultat(BaseModel):
    """Score et juste / faux par question ; correction détaillée : `CorrectionDetaillee`."""

    id_tentative: UUID
    titre: str
    mode: ModeQuiz
    date_debut: datetime
    date_fin: datetime
    score: Decimal
    score_max: Decimal
    total: int
    repondues: int
    a_corriger: int
    questions: list[ResultatQuestion]


# ---- Sprint 10 : correction détaillée, auto-évaluation, liste des tentatives


class CorrectionQuestion(BaseModel):
    id_question: UUID
    ordre: int
    type_question: TypeQuestion
    enonce: str
    options: list[str] | None
    votre_reponse: str | None  # None : sans réponse
    bonne_reponse: str
    explication: str | None
    correction_latex: str | None
    correction_validee: bool
    points: Decimal
    est_correcte: bool | None
    points_obtenus: Decimal | None
    auto_evaluation: bool | None
    peut_s_auto_evaluer: bool


class CorrectionDetaillee(BaseModel):
    id_tentative: UUID
    titre: str
    mode: ModeQuiz
    score: Decimal
    score_max: Decimal
    auto_evaluation_comptee: bool
    questions: list[CorrectionQuestion]


class AutoEvaluation(Formulaire):
    id_question: UUID
    juste: bool


class TentativeResume(BaseModel):
    id_tentative: UUID
    id_ressource: UUID
    titre: str
    mode: ModeQuiz
    statut: StatutTentative
    date_debut: datetime
    date_fin: datetime | None
    score: Decimal | None
    score_max: Decimal

"""Erreurs qui reviennent (DG-03, ADR-33)."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.services.erreurs import NatureErreur


class Vue(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ExempleErreur(Vue):
    enonce: str
    reponse: str


class HabitudeErreur(Vue):
    nature: NatureErreur
    questions: int
    exemples: list[ExempleErreur]


class QuestionRateeVue(Vue):
    enonce: str
    quiz: str
    id_ressource: UUID | None  # None : quiz de classe
    reponse: str
    fautes: int
    meme_reponse: bool


class ErreursEleveVue(Vue):
    habitudes: list[HabitudeErreur]
    questions: list[QuestionRateeVue]


class HabitudeClasseVue(Vue):
    nature: NatureErreur
    eleves: int


class QuestionRateeClasseVue(Vue):
    enonce: str
    quiz: str
    eleves: int
    reponses: int
    reponse_frequente: str | None
    eleves_frequente: int


class ErreursClasseVue(Vue):
    habitudes: list[HabitudeClasseVue]
    questions: list[QuestionRateeClasseVue]

"""Rapport d'activité d'un établissement (ET-04)."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import NiveauScolaire


class MesuresRapport(BaseModel):
    """`null` : trop peu d'élèves concernés pour afficher la valeur."""

    model_config = ConfigDict(from_attributes=True)

    actifs: int | None
    quiz_termines: int | None
    copies_rendues: int | None
    copies_corrigees: int | None
    reussite: int | None
    reussite_precedente: int | None


class ClasseRapport(BaseModel):
    id_groupe: UUID
    nom: str
    niveau: NiveauScolaire | None
    enseignant: str
    eleves: int
    travaux_donnes: int
    mesures: MesuresRapport
    a_renforcer: list[str]


class RapportVue(BaseModel):
    etablissement: str
    debut: date
    fin: date
    effectif_min: int
    enseignants: int
    eleves: int
    places: int | None
    places_attribuees: int | None
    travaux_donnes: int
    mesures: MesuresRapport
    classes: list[ClasseRapport]

"""Rigueur des copies (DG-02, ADR-34)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import AppreciationCopie
from app.services.criteres import Critere


class Vue(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AppreciationVue(Vue):
    titre: str
    date: datetime
    appreciation: AppreciationCopie


class SuiviCritereVue(Vue):
    critere: Critere
    appreciations: list[AppreciationVue]  # de la plus ancienne à la plus récente


class RepartitionCritereVue(Vue):
    """Nombre d'élèves selon leur dernière appréciation."""

    critere: Critere
    a_revoir: int
    assez_bien: int
    bien: int

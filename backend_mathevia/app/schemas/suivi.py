"""Suivi d'un élève par son parent ou son enseignant, et suggestions d'exercices."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.models import NiveauScolaire, TypeRessource
from app.schemas.criteres import SuiviCritereVue
from app.schemas.encadrement import EnfantVue, OrientationVue
from app.schemas.erreurs import ErreursEleveVue
from app.schemas.groupes import NotionProgression, SemaineSuivi
from app.schemas.ressources import CodeLibelle
from app.services.groupes import StatutAffectation
from app.services.suivi_eleve import Raison


class TravailSuivi(BaseModel):
    id_affectation: UUID
    titre: str
    type_ressource: TypeRessource | None  # None : parcours
    classe: str
    enseignant: str
    consigne: str | None
    date_affectation: datetime
    date_echeance: datetime | None
    statut: StatutAffectation
    id_copie: UUID | None
    date_rendu: datetime | None
    date_correction: datetime | None
    note: Decimal | None
    commentaire: str | None


class ResultatQuiz(BaseModel):
    titre: str
    date_fin: datetime
    pourcentage: int


class SuiviEleve(BaseModel):
    id_apprenant: UUID
    prenom: str
    nom: str
    niveau: NiveauScolaire | None
    quiz_termines: int
    pourcentage: int | None
    derniere_activite: datetime | None
    activites_7_jours: int
    travaux: list[TravailSuivi]
    resultats: list[ResultatQuiz]
    evolution: list[SemaineSuivi]
    notions: list[NotionProgression]
    a_renforcer: list[str]  # codes de `notions`, la plus fragile d'abord
    criteres: list[SuiviCritereVue]  # rigueur des copies (DG-02)
    erreurs: ErreursEleveVue  # celles qui reviennent (DG-03)


class SuggestionVue(BaseModel):
    id_ressource: UUID
    type_ressource: TypeRessource
    titre: str
    resume: str
    notions: list[CodeLibelle]
    difficulte: int | None  # 1 à 5, exercices seulement
    raison: Raison


class SuiviEnfant(SuiviEleve):
    """Vue du parent : le suivi, les conseils reçus et de quoi aider l'enfant."""

    conseils: list[OrientationVue]
    suggestions: list[SuggestionVue]


class EnfantTableau(EnfantVue):
    """Carte d'un enfant sur l'accueil du parent. Chiffres absents sans lien vérifié."""

    a_faire: int | None = None
    en_retard: int | None = None
    prochaine_echeance: datetime | None = None
    pourcentage: int | None = None
    activites_7_jours: int | None = None
    derniere_note: Decimal | None = None
    derniere_note_titre: str | None = None
    a_renforcer: list[str] = []  # libellés
    tuteurs_en_attente: int = 0

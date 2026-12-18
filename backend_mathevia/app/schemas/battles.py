"""Schémas des Battles (0023, ADR-32)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models import FormatBattle, NiveauScolaire
from app.schemas.conception import Formulaire
from app.schemas.quiz import OPTIONS_MAX, QuestionPosee
from app.services.battles import EtatJoueur


class NouveauDuel(Formulaire):
    prive: bool = False  # vrai : un code à donner à un camarade


class CodeDuel(Formulaire):
    code: str = Field(max_length=20)

    @field_validator("code")
    @classmethod
    def _normaliser(cls, valeur: str) -> str:
        return valeur.replace(" ", "").upper()


class NouvelleBattleClasse(Formulaire):
    id_ressource: UUID
    equipes: bool = False
    jours: int = Field(default=7, ge=1, le=14)


class ReponseBattleFormulaire(Formulaire):
    """Ni choix ni valeur : question passée."""

    id_question: UUID
    choix: list[int] | None = Field(default=None, min_length=1, max_length=OPTIONS_MAX)
    valeur: str | None = Field(default=None, min_length=1, max_length=40)


class JoueurBattleVue(BaseModel):
    pseudonyme: str


class ParticipantBattle(BaseModel):
    rang: int | None  # None : n'a pas commencé
    pseudonyme: str
    nom: str | None  # pour l'enseignant de la classe seulement
    moi: bool
    equipe: int | None
    points: int
    justes: int
    duree_ms: int
    fini: bool


class EquipeBattle(BaseModel):
    equipe: int
    joueurs: int
    points_moyens: int


class CorrectionBattle(BaseModel):
    enonce: str
    bonne_reponse: str
    explication: str | None
    est_correcte: bool | None  # None : pas de réponse


class BattleVue(BaseModel):
    id_battle: UUID
    format: FormatBattle
    titre: str
    niveau: NiveauScolaire
    classe: str | None
    code: str | None
    date_limite: datetime
    terminee: bool
    questions: int
    joueurs: int
    etat: EtatJoueur | None  # None : pas inscrit
    mon_equipe: int | None
    victoire: bool | None  # None : pas terminée, ou personne n'a gagné
    # Vides tant que l'élève n'a pas fini : il ne joue pas en connaissant le score à battre.
    classement: list[ParticipantBattle]
    equipes: list[EquipeBattle]
    corrections: list[CorrectionBattle]  # une fois la Battle terminée


class BadgeVue(BaseModel):
    code: str
    titre: str
    description: str
    valeur: int
    objectif: int
    obtenu: bool


class BilanBattles(BaseModel):
    jouees: int
    victoires: int
    reussite: int | None


class EspaceBattles(BaseModel):
    pseudonyme: str | None  # None : ne participe pas
    niveau: NiveauScolaire
    duel_possible: bool  # assez de questions publiées à ce niveau
    bilan: BilanBattles
    badges: list[BadgeVue]
    a_rejoindre: list[BattleVue]
    en_cours: list[BattleVue]
    terminees: list[BattleVue]


class QuestionBattleVue(BaseModel):
    question: QuestionPosee | None  # None : c'est fini
    ordre: int
    total: int
    restant_ms: int


class RetourBattle(BaseModel):
    """La bonne réponse n'est montrée qu'à la fin de la Battle."""

    est_correcte: bool
    points: int
    total_points: int
    fini: bool


class LigneClassementVue(BaseModel):
    rang: int
    pseudonyme: str
    points: int
    victoires: int
    moi: bool


class ClassementNiveau(BaseModel):
    niveau: NiveauScolaire
    depuis: datetime
    joueurs: int
    lignes: list[LigneClassementVue]  # les premiers, puis la mienne si elle est plus loin

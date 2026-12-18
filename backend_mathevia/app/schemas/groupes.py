"""Schémas des groupes, affectations et progression (Sprint 11, ADR-20)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import NiveauScolaire, TypeRessource
from app.schemas.criteres import RepartitionCritereVue
from app.schemas.erreurs import ErreursClasseVue
from app.services.groupes import Maitrise, StatutAffectation


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- saisies de l'enseignant


class NouveauGroupe(Formulaire):
    nom: str = Field(min_length=1, max_length=120)
    niveau: NiveauScolaire | None = None

    @field_validator("nom")
    @classmethod
    def _nom(cls, valeur: str) -> str:
        valeur = valeur.strip()
        if not valeur:
            raise ValueError("Le nom du groupe est vide.")
        return valeur


class NouvelleAffectation(Formulaire):
    """Une ressource (quiz ou exercice) ou, depuis le Sprint 12, un parcours."""

    id_ressource: UUID | None = None
    id_parcours: UUID | None = None
    date_echeance: AwareDatetime | None = None  # facultative (H11)
    consigne: str | None = Field(default=None, min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _une_cible(self) -> NouvelleAffectation:
        if (self.id_ressource is None) == (self.id_parcours is None):
            raise ValueError("Indiquez une ressource ou un parcours (un seul).")
        return self


# ---- vues


class GroupeResume(BaseModel):
    id_groupe: UUID
    nom: str
    niveau: NiveauScolaire | None
    date_creation: datetime
    nombre_apprenants: int
    nombre_affectations: int
    # Sprint 15 (C24) : rattaché à l'abonnement d'un établissement (places pour ses membres).
    rattache_abonnement: bool = False


class ModificationAffectation(Formulaire):
    """Remplace l'échéance et la consigne (EN-03)."""

    date_echeance: AwareDatetime | None = None
    consigne: str | None = Field(default=None, max_length=500)

    @field_validator("consigne")
    @classmethod
    def _consigne(cls, valeur: str | None) -> str | None:
        return (valeur or "").strip() or None


class MembreVue(BaseModel):
    """Données minimales (nom, prénom) : l'adresse n'est pas renvoyée."""

    id_apprenant: UUID
    nom: str
    prenom: str
    date_ajout: datetime


class InvitationVue(BaseModel):
    """0019 : l'adresse est celle que l'enseignant a saisie ; rien ne dit si elle est inscrite."""

    id_invitation: UUID
    email: str
    date_envoi: datetime
    refusee: bool
    expiree: bool


class AffectationVue(BaseModel):
    id_affectation: UUID
    id_ressource: UUID | None
    id_parcours: UUID | None = None  # Sprint 12
    titre: str
    type_ressource: TypeRessource | None  # None : parcours
    consigne: str | None
    date_affectation: datetime
    date_echeance: datetime | None
    faits: int | None  # None : non suivi (aucun quiz à terminer)
    destinataires: int


class GroupeDetail(GroupeResume):
    apprenants: list[MembreVue]
    invitations: list[InvitationVue]
    affectations: list[AffectationVue]


class NotionProgression(BaseModel):
    """Aussi la forme attendue par le frontend (`notion`, `pourcentage`)."""

    code: str
    notion: str
    pourcentage: int
    score: Decimal
    score_max: Decimal
    quiz: int
    maitrise: Maitrise  # DG-01


class NotionGroupe(NotionProgression):
    apprenants: int  # apprenants ayant terminé au moins un quiz de la notion


class EtatAffectation(BaseModel):
    id_affectation: UUID
    titre: str
    statut: StatutAffectation


class SuiviApprenant(BaseModel):
    id_apprenant: UUID
    nom: str
    prenom: str
    donnees_visibles: bool  # faux : compte inactif, consentement retiré ou accord manquant
    quiz_termines: int | None = None
    pourcentage: int | None = None
    notions: list[NotionProgression] = []
    affectations: list[EtatAffectation] = []


class SemaineSuivi(BaseModel):
    debut: datetime
    quiz: int
    pourcentage: int


class SuiviGroupe(BaseModel):
    id_groupe: UUID
    nom: str
    apprenants: list[SuiviApprenant]
    notions: list[NotionGroupe]
    a_renforcer: list[str]  # codes de `notions` : difficultés communes (EN-08)
    evolution: list[SemaineSuivi]
    criteres: list[RepartitionCritereVue]  # rigueur des copies (DG-02)
    erreurs: ErreursClasseVue  # celles qui reviennent (DG-03)


class MonAffectation(BaseModel):
    id_affectation: UUID
    groupe: str
    id_ressource: UUID | None
    id_parcours: UUID | None = None
    titre: str
    type_ressource: TypeRessource | None
    consigne: str | None
    date_affectation: datetime
    date_echeance: datetime | None
    statut: StatutAffectation

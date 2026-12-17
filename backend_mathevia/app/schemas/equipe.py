"""Schémas de l'équipe d'un établissement (0021)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from app.models import NiveauScolaire
from app.schemas.classe import InvitationResultat
from app.schemas.conception import Formulaire
from app.services.equipe import StatutMembre


class MembreVueEquipe(BaseModel):
    id_membre: UUID
    email: str
    nom: str | None  # une fois l'invitation acceptée
    prenom: str | None
    statut: StatutMembre
    date_envoi: datetime


class ClasseEtablissement(BaseModel):
    id_groupe: UUID
    nom: str
    niveau: NiveauScolaire | None
    enseignant: str
    rattachee: bool  # ses élèves ont une place sur l'abonnement
    eleves: int
    travaux_donnes: int
    travail_fait: int | None
    reussite: int | None
    a_renforcer: list[str]


class EquipeVue(BaseModel):
    etablissement: str
    effectif_min: int  # en dessous, les résultats d'une classe ne sont pas montrés
    enseignants: int
    eleves: int
    equipe: list[MembreVueEquipe]
    classes: list[ClasseEtablissement]


class EquipeInvitee(BaseModel):
    resultats: list[InvitationResultat]


class ActiviteEtablissement(Formulaire):
    id_ressource: UUID
    date_echeance: AwareDatetime | None = None
    consigne: str | None = Field(default=None, max_length=250)


class EtablissementEnseignant(BaseModel):
    """Vu par l'enseignant : appartenance ou invitation en attente."""

    id_membre: UUID
    etablissement: str
    ville: str
    membre: bool
    date_envoi: datetime

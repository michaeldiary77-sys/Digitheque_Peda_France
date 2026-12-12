"""Formats des droits RGPD et de l'administration (Sprint 5)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import (
    RoleUtilisateur,
    StatutCompte,
    StatutDemandeRGPD,
    TypeDroit,
    TypeEvenementAudit,
)

Motif = str | None


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- droits RGPD (S5-1)


class DroitDemandable(StrEnum):
    """Le droit d'accès s'exerce par l'export immédiat (`POST /droits-rgpd/acces`)."""

    RECTIFICATION = "RECTIFICATION"
    EFFACEMENT = "EFFACEMENT"
    AUTRE_DROIT_RGPD = "AUTRE_DROIT_RGPD"


class NouvelleDemandeDroit(Formulaire):
    type_droit: DroitDemandable


class DemandeDroitVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_demande_droit_rgpd: UUID
    type_droit: TypeDroit
    statut: StatutDemandeRGPD
    date_demande: datetime
    date_traitement: datetime | None
    echeance: datetime


class DemandeDroitAdmin(DemandeDroitVue):
    id_utilisateur: UUID
    email: str
    en_retard: bool


# ---- comptes (S5-3, C70)


class CompteVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_utilisateur: UUID
    email: str
    nom: str
    prenom: str
    role: RoleUtilisateur
    statut_compte: StatutCompte
    date_creation: datetime


class PageComptes(BaseModel):
    total: int
    comptes: list[CompteVue]


class RoleAttribuable(StrEnum):
    """ADMINISTRATEUR ne s'attribue pas par l'API : script `scripts/creer_admin.py`."""

    APPRENANT = "APPRENANT"
    PARENT = "PARENT"
    ENSEIGNANT_FORMATEUR = "ENSEIGNANT_FORMATEUR"
    TUTEUR = "TUTEUR"
    CONCEPTEUR = "CONCEPTEUR"
    RELECTEUR = "RELECTEUR"
    ADMINISTRATEUR_ETABLISSEMENT = "ADMINISTRATEUR_ETABLISSEMENT"


class ChangementRole(Formulaire):
    role: RoleAttribuable
    motif: Motif = Field(default=None, min_length=3, max_length=200)


class ActionStatut(StrEnum):
    SUSPENDRE = "SUSPENDRE"
    REACTIVER = "REACTIVER"


class ChangementStatut(Formulaire):
    action: ActionStatut
    motif: Motif = Field(default=None, min_length=3, max_length=200)


# ---- journal d'audit (S5-2)


class EvenementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_evenement_audit: UUID
    date_heure: datetime
    type_evenement: TypeEvenementAudit
    action: str
    details: str | None
    id_utilisateur: UUID | None
    id_utilisateur_auteur: UUID | None


class PageJournal(BaseModel):
    total: int
    evenements: list[EvenementVue]

"""Schémas des offres, des CGV et de la souscription (Sprint 13, ADR-22)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import Periodicite, StatutAbonnement, TypeTitulaire


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


CodeOffre = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v),
    StringConstraints(pattern=r"^[A-Z0-9_]{3,40}$"),
]


# ---- offres


class SaisieOffre(Formulaire):
    libelle: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, min_length=2, max_length=2000)
    periodicite: Periodicite
    prix_ht_centimes: int = Field(gt=0, le=10_000_000)
    taux_tva: Decimal = Field(ge=0, le=100, decimal_places=2)
    nombre_places: int = Field(default=1, ge=1, le=10000)


class NouvelleOffre(SaisieOffre):
    code: CodeOffre
    type_titulaire: TypeTitulaire


class OffrePublique(BaseModel):
    """Prix TTC affichés (T-S13-04) ; le HT et la TVA sont donnés pour le détail."""

    id_offre: UUID
    code: str
    libelle: str
    description: str | None
    type_titulaire: TypeTitulaire
    periodicite: Periodicite
    nombre_places: int
    prix_ht_centimes: int
    taux_tva: Decimal
    prix_ttc_centimes: int
    prix_affiche: str  # « 11,99 € TTC / mois »


class OffreAdministration(OffrePublique):
    active: bool
    date_creation: datetime
    date_modification: datetime


class Catalogue(BaseModel):
    souscription_ouverte: bool  # drapeau ABONNEMENTS_OUVERTS (conditionnel)
    cgv_version: str | None
    offres: list[OffrePublique]


# ---- CGV


class NouvellesCGV(Formulaire):
    version: str = Field(min_length=1, max_length=40)
    contenu: str = Field(min_length=100, max_length=200_000)
    juriste: str = Field(min_length=2, max_length=120)
    date_validation_juridique: AwareDatetime

    @field_validator("version", "juriste")
    @classmethod
    def _sans_blancs(cls, valeur: str) -> str:
        valeur = valeur.strip()
        if not valeur:
            raise ValueError("Champ vide.")
        return valeur


class CGVVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: str
    contenu: str
    date_publication: datetime
    date_validation_juridique: datetime


class CGVResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_cgv: UUID
    version: str
    juriste: str
    date_validation_juridique: datetime
    date_publication: datetime


# ---- souscription


class Souscription(Formulaire):
    id_offre: UUID
    id_beneficiaire: UUID | None = None  # parent : l'enfant au lien vérifié
    cgv_acceptees: bool
    version_cgv: str | None = None


class AbonnementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_abonnement: UUID
    id_offre: UUID
    libelle_offre: str
    statut: StatutAbonnement
    id_souscripteur: UUID
    id_beneficiaire: UUID | None
    id_etablissement: UUID | None
    periodicite: Periodicite
    prix_ht_centimes: int
    taux_tva: Decimal
    prix_ttc_centimes: int
    prix_affiche: str
    nombre_places: int
    places_attribuees: int
    version_cgv: str
    date_acceptation_cgv: datetime
    date_souscription: datetime
    # Sprint 14 : période payée, délai de grâce, renouvellement.
    date_debut: datetime | None = None
    fin_periode: datetime | None = None
    date_fin_grace: datetime | None = None
    date_fin: datetime | None = None
    renouvellement_auto: bool = True
    # Sprint 15 : offre appliquée à la prochaine échéance.
    id_offre_suivante: UUID | None = None

"""Schémas de la gestion des abonnements (Sprint 15, ADR-24)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import MotifRemboursement, StatutAbonnement, StatutLitige, StatutRemboursement


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChoixOffre(Formulaire):
    id_offre: UUID


class ChoixMoyen(Formulaire):
    id_moyen_paiement: UUID


class AttributionPlace(Formulaire):
    email: EmailStr


class RattachementGroupe(Formulaire):
    id_groupe: UUID


class DemandeRemboursement(Formulaire):
    """`montant_centimes` absent : tout ce qui reste remboursable."""

    montant_centimes: int | None = Field(default=None, gt=0)
    motif: MotifRemboursement = MotifRemboursement.GESTE_COMMERCIAL
    commentaire: str | None = Field(default=None, max_length=1000)


class NouveauLitige(Formulaire):
    id_paiement: UUID
    reference_prestataire: str = Field(min_length=3, max_length=200)
    motif: str = Field(min_length=2, max_length=500)
    montant_centimes: int = Field(gt=0)


class ClotureLitige(Formulaire):
    issue: StatutLitige


class PlaceVue(BaseModel):
    numero: int
    id_utilisateur: UUID | None
    nom: str | None = None
    prenom: str | None = None
    id_groupe: UUID | None
    date_attribution: datetime | None


class PlacesVue(BaseModel):
    id_abonnement: UUID
    statut: StatutAbonnement
    nombre_places: int
    attribuees: int
    places: list[PlaceVue]


class BilanPlaces(BaseModel):
    places: int  # attribuées ou libérées


class RemboursementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_remboursement: UUID
    id_paiement: UUID
    reference: str
    motif: MotifRemboursement
    statut: StatutRemboursement
    montant_centimes: int
    code_refus: str | None
    commentaire: str | None
    date_creation: datetime
    date_reglement: datetime | None
    id_avoir: UUID | None = None


class AvoirVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_avoir: UUID
    numero: str
    id_facture: UUID
    id_remboursement: UUID
    date_emission: datetime
    emetteur: str
    client: str
    designation: str
    montant_ht_centimes: int
    taux_tva: Decimal
    montant_tva_centimes: int
    montant_ttc_centimes: int
    mentions: str


class LitigeVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_litige: UUID
    id_paiement: UUID
    reference_prestataire: str
    motif: str
    montant_centimes: int
    statut: StatutLitige
    date_ouverture: datetime
    date_cloture: datetime | None


class EvenementVue(BaseModel):
    date_evenement: datetime
    type_evenement: str
    action: str
    details: str | None


class TableauDeBord(BaseModel):
    abonnements_par_statut: dict[str, int]
    encaisse_mois_centimes: int
    rembourse_mois_centimes: int
    encaisse_total_centimes: int
    rembourse_total_centimes: int
    paiements_refuses_30_jours: int
    paiements_en_suspens: int
    renouvellements_7_jours: int
    resiliations_en_attente: int
    litiges_ouverts: int
    places_attribuees: int
    places_total: int
    derniers_evenements: list[EvenementVue]

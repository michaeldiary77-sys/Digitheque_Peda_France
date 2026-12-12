"""Schémas des moyens de paiement, paiements et factures (Sprint 14, ADR-23)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import MotifPaiement, StatutPaiement, TypeMoyenPaiement


class Formulaire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NouveauMoyen(Formulaire):
    """`jeton` : rendu au frontend par le prestataire. **Jamais un numéro de carte.**"""

    jeton: str = Field(min_length=6, max_length=200, pattern=r"^[A-Za-z0-9_-]+$")

    @field_validator("jeton")
    @classmethod
    def pas_un_numero_de_carte(cls, valeur: str) -> str:
        chiffres = valeur.replace("-", "")
        if chiffres.isdigit() and len(chiffres) >= 12:
            raise ValueError("Ne transmettez jamais de numéro de carte : seulement le jeton.")
        return valeur


class DemandePaiement(Formulaire):
    id_moyen_paiement: UUID


class MoyenPaiementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_moyen_paiement: UUID
    type_moyen: TypeMoyenPaiement
    marque: str
    derniers_chiffres: str
    mois_expiration: int
    annee_expiration: int
    actif: bool
    date_creation: datetime


class PaiementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_paiement: UUID
    id_abonnement: UUID
    reference: str
    motif: MotifPaiement
    statut: StatutPaiement
    montant_ttc_centimes: int
    periode_debut: datetime
    periode_fin: datetime
    code_refus: str | None
    date_creation: datetime
    date_reglement: datetime | None
    id_facture: UUID | None = None


class FactureVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_facture: UUID
    numero: str
    id_abonnement: UUID
    id_paiement: UUID
    date_emission: datetime
    emetteur: str
    client: str
    designation: str
    quantite: int
    montant_ht_centimes: int
    taux_tva: Decimal
    montant_tva_centimes: int
    montant_ttc_centimes: int
    mentions: str


class BilanEcheancesVue(BaseModel):
    renouveles: int
    echecs: int
    suspendus: int
    resilies: int
    injoignables: int

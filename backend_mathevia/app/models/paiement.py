"""Moyens de paiement, paiements et factures (Sprint 14, migration 0016, ADR-23).

- `moyen_paiement` : **aucun numéro de carte**. Le frontend confie la carte au prestataire,
  qui rend un jeton ; on garde ce jeton réutilisable, la marque, les 4 derniers chiffres et
  l'échéance de la carte (`ck_moyen_paiement_jeton_pas_un_numero`).
- `paiement` : une tentative de débit. Sa `reference` (unique) est envoyée au prestataire :
  la rejouer ne débite jamais deux fois. Au plus un paiement EN_COURS par abonnement et un
  paiement REUSSI par période (index uniques partiels) : **pas de double débit**.
- `facture` : émise pour chaque paiement réussi, numérotée sans trou par année
  (`F-2027-000001`), contenu figé. Un déclencheur refuse toute modification ou suppression
  (`facture_immuable`) : le PDF est recalculé à l'identique depuis ces colonnes.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .abonnement import TAUX, uuid_pk
from .base import Base
from .enums import MotifPaiement, StatutPaiement, TypeMoyenPaiement
from .profil import type_enum


class MoyenPaiement(Base):
    __tablename__ = "moyen_paiement"
    __table_args__ = (
        UniqueConstraint("prestataire", "jeton_prestataire", name="uq_moyen_paiement_jeton"),
        CheckConstraint("length(btrim(prestataire)) > 0", name="prestataire_non_vide"),
        CheckConstraint("jeton_prestataire !~ '^[0-9 .-]{12,}$'", name="jeton_pas_un_numero"),
        CheckConstraint("derniers_chiffres ~ '^[0-9]{4}$'", name="derniers_chiffres"),
        CheckConstraint("mois_expiration BETWEEN 1 AND 12", name="mois_expiration"),
        CheckConstraint("annee_expiration BETWEEN 2000 AND 2100", name="annee_expiration"),
        CheckConstraint("actif OR date_desactivation IS NOT NULL", name="desactivation_datee"),
        ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_moyen_paiement_utilisateur",
            ondelete="RESTRICT",
        ),
    )

    id_moyen_paiement: Mapped[PyUUID] = uuid_pk("id_moyen_paiement")
    id_utilisateur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    prestataire: Mapped[str] = mapped_column(Text, nullable=False)
    jeton_prestataire: Mapped[str] = mapped_column(Text, nullable=False)
    type_moyen: Mapped[TypeMoyenPaiement] = mapped_column(
        type_enum(TypeMoyenPaiement, "type_moyen_paiement"), nullable=False
    )
    marque: Mapped[str] = mapped_column(Text, nullable=False)
    derniers_chiffres: Mapped[str] = mapped_column(CHAR(4), nullable=False)
    mois_expiration: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    annee_expiration: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    actif: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_desactivation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Paiement(Base):
    __tablename__ = "paiement"
    __table_args__ = (
        UniqueConstraint("reference", name="uq_paiement_reference"),
        UniqueConstraint("reference_prestataire", name="uq_paiement_reference_prestataire"),
        CheckConstraint("montant_ttc_centimes > 0", name="montant_positif"),
        CheckConstraint("periode_fin > periode_debut", name="periode"),
        CheckConstraint("(statut = 'REUSSI') = (date_reglement IS NOT NULL)", name="reglement"),
        CheckConstraint("statut <> 'REFUSE' OR code_refus IS NOT NULL", name="refus_motive"),
        ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_paiement_abonnement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_moyen_paiement"],
            ["moyen_paiement.id_moyen_paiement"],
            name="fk_paiement_moyen_paiement",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_paiement_un_en_cours",
            "id_abonnement",
            unique=True,
            postgresql_where=text("statut = 'EN_COURS'"),
        ),
        Index(
            "uq_paiement_periode_reussie",
            "id_abonnement",
            "periode_debut",
            unique=True,
            postgresql_where=text("statut = 'REUSSI'"),
        ),
    )

    id_paiement: Mapped[PyUUID] = uuid_pk("id_paiement")
    id_abonnement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_moyen_paiement: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), nullable=False, index=True
    )
    reference: Mapped[str] = mapped_column(Text, nullable=False)
    reference_prestataire: Mapped[str | None] = mapped_column(Text, nullable=True)
    motif: Mapped[MotifPaiement] = mapped_column(
        type_enum(MotifPaiement, "motif_paiement"), nullable=False
    )
    statut: Mapped[StatutPaiement] = mapped_column(
        type_enum(StatutPaiement, "statut_paiement"),
        nullable=False,
        default=StatutPaiement.EN_COURS,
        server_default=StatutPaiement.EN_COURS.value,
    )
    montant_ttc_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    periode_debut: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periode_fin: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    code_refus: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_reglement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Facture(Base):
    __tablename__ = "facture"
    __table_args__ = (
        UniqueConstraint("numero", name="uq_facture_numero"),
        UniqueConstraint("annee", "rang", name="uq_facture_annee_rang"),
        UniqueConstraint("id_paiement", name="uq_facture_id_paiement"),
        CheckConstraint("rang >= 1", name="rang_positif"),
        CheckConstraint("quantite >= 1", name="quantite_positive"),
        CheckConstraint(
            "montant_ht_centimes > 0 AND montant_tva_centimes >= 0 "
            "AND montant_ht_centimes + montant_tva_centimes = montant_ttc_centimes",
            name="montants",
        ),
        ForeignKeyConstraint(
            ["id_paiement"],
            ["paiement.id_paiement"],
            name="fk_facture_paiement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_facture_abonnement",
            ondelete="RESTRICT",
        ),
    )

    id_facture: Mapped[PyUUID] = uuid_pk("id_facture")
    numero: Mapped[str] = mapped_column(Text, nullable=False)
    annee: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rang: Mapped[int] = mapped_column(Integer, nullable=False)
    id_paiement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    id_abonnement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    date_emission: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    emetteur: Mapped[str] = mapped_column(Text, nullable=False)  # bloc figé à l'émission
    client: Mapped[str] = mapped_column(Text, nullable=False)  # bloc figé à l'émission
    designation: Mapped[str] = mapped_column(Text, nullable=False)
    quantite: Mapped[int] = mapped_column(Integer, nullable=False)
    montant_ht_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    taux_tva: Mapped[Decimal] = mapped_column(TAUX, nullable=False)
    montant_tva_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    montant_ttc_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    mentions: Mapped[str] = mapped_column(Text, nullable=False)

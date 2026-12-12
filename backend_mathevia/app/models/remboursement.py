"""Remboursements, avoirs et litiges (Sprint 15, migration 0017, ADR-24).

- `remboursement` : rend tout ou partie d'un paiement réussi, comme un paiement à l'envers.
  Sa référence unique est envoyée au prestataire, qui ne rembourse jamais deux fois. Un seul
  remboursement EN_COURS par paiement (index unique partiel). Le total remboursé ne dépasse
  pas le montant payé (vérifié sous verrou).
- `avoir` : émis pour chaque remboursement réussi. La **facture d'origine reste inchangée**
  (immuable) ; l'avoir la référence, numéroté sans trou par année (`A-2027-000001`), et il est
  lui-même immuable (déclencheur `avoir_immuable`).
- `litige` : contestation d'un paiement auprès de la banque, signalée par le prestataire.
  Perdu, il donne un remboursement (motif LITIGE, déjà rendu par la banque) et un avoir.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID as PyUUID

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .abonnement import TAUX, uuid_pk
from .base import Base
from .enums import MotifRemboursement, StatutLitige, StatutRemboursement
from .profil import type_enum


class Remboursement(Base):
    __tablename__ = "remboursement"
    __table_args__ = (
        UniqueConstraint("reference", name="uq_remboursement_reference"),
        UniqueConstraint("reference_prestataire", name="uq_remboursement_reference_prestataire"),
        CheckConstraint("montant_centimes > 0", name="montant_positif"),
        CheckConstraint("(statut = 'REUSSI') = (date_reglement IS NOT NULL)", name="reglement"),
        CheckConstraint("statut <> 'REFUSE' OR code_refus IS NOT NULL", name="refus_motive"),
        ForeignKeyConstraint(
            ["id_paiement"],
            ["paiement.id_paiement"],
            name="fk_remboursement_paiement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_remboursement_auteur",
            ondelete="SET NULL",
        ),
        Index(
            "uq_remboursement_un_en_cours",
            "id_paiement",
            unique=True,
            postgresql_where=text("statut = 'EN_COURS'"),
        ),
    )

    id_remboursement: Mapped[PyUUID] = uuid_pk("id_remboursement")
    id_paiement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    reference: Mapped[str] = mapped_column(Text, nullable=False)
    reference_prestataire: Mapped[str | None] = mapped_column(Text, nullable=True)
    motif: Mapped[MotifRemboursement] = mapped_column(
        type_enum(MotifRemboursement, "motif_remboursement"), nullable=False
    )
    statut: Mapped[StatutRemboursement] = mapped_column(
        type_enum(StatutRemboursement, "statut_remboursement"),
        nullable=False,
        default=StatutRemboursement.EN_COURS,
        server_default=StatutRemboursement.EN_COURS.value,
    )
    montant_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    code_refus: Mapped[str | None] = mapped_column(Text, nullable=True)
    commentaire: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_auteur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_reglement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Avoir(Base):
    __tablename__ = "avoir"
    __table_args__ = (
        UniqueConstraint("numero", name="uq_avoir_numero"),
        UniqueConstraint("annee", "rang", name="uq_avoir_annee_rang"),
        UniqueConstraint("id_remboursement", name="uq_avoir_id_remboursement"),
        CheckConstraint("rang >= 1", name="rang_positif"),
        CheckConstraint(
            "montant_ht_centimes >= 0 AND montant_tva_centimes >= 0 "
            "AND montant_ht_centimes + montant_tva_centimes = montant_ttc_centimes "
            "AND montant_ttc_centimes > 0",
            name="montants",
        ),
        ForeignKeyConstraint(
            ["id_facture"], ["facture.id_facture"], name="fk_avoir_facture", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["id_remboursement"],
            ["remboursement.id_remboursement"],
            name="fk_avoir_remboursement",
            ondelete="RESTRICT",
        ),
    )

    id_avoir: Mapped[PyUUID] = uuid_pk("id_avoir")
    numero: Mapped[str] = mapped_column(Text, nullable=False)
    annee: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rang: Mapped[int] = mapped_column(Integer, nullable=False)
    id_facture: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_remboursement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    date_emission: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    emetteur: Mapped[str] = mapped_column(Text, nullable=False)
    client: Mapped[str] = mapped_column(Text, nullable=False)
    designation: Mapped[str] = mapped_column(Text, nullable=False)
    montant_ht_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    taux_tva: Mapped[Decimal] = mapped_column(TAUX, nullable=False)
    montant_tva_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    montant_ttc_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    mentions: Mapped[str] = mapped_column(Text, nullable=False)


class Litige(Base):
    __tablename__ = "litige"
    __table_args__ = (
        UniqueConstraint("reference_prestataire", name="uq_litige_reference_prestataire"),
        CheckConstraint("montant_centimes > 0", name="montant_positif"),
        CheckConstraint("length(btrim(motif)) > 0", name="motif_non_vide"),
        CheckConstraint("(statut = 'OUVERT') = (date_cloture IS NULL)", name="cloture_datee"),
        ForeignKeyConstraint(
            ["id_paiement"],
            ["paiement.id_paiement"],
            name="fk_litige_paiement",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_litige_auteur",
            ondelete="SET NULL",
        ),
    )

    id_litige: Mapped[PyUUID] = uuid_pk("id_litige")
    id_paiement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    reference_prestataire: Mapped[str] = mapped_column(Text, nullable=False)
    motif: Mapped[str] = mapped_column(Text, nullable=False)
    montant_centimes: Mapped[int] = mapped_column(Integer, nullable=False)
    statut: Mapped[StatutLitige] = mapped_column(
        type_enum(StatutLitige, "statut_litige"),
        nullable=False,
        default=StatutLitige.OUVERT,
        server_default=StatutLitige.OUVERT.value,
    )
    id_auteur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_ouverture: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_cloture: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

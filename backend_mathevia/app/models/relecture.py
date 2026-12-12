"""Relecture et droits d'auteur (Sprint 8, US-S8-02, migration 0010, ADR-17).

`relecture` : une ligne par soumission. Elle est créée en attente (sans relecteur ni
décision) puis reçoit la décision ; un refus porte toujours un motif (C29). Une seule
relecture en attente par ressource.

`droits_auteur` : vérification des droits par un administrateur, obligatoire avant la
publication (T-S8-08). Une ligne par ressource, mise à jour si les droits changent.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .document import VersionDocument
from .enums import DecisionRelecture, NatureDroits
from .profil import type_enum


class Relecture(Base):
    __tablename__ = "relecture"
    __table_args__ = (
        CheckConstraint(
            "(decision IS NULL) = (id_relecteur IS NULL) "
            "AND (decision IS NULL) = (date_decision IS NULL)",
            name="decision_complete",
        ),
        CheckConstraint(
            "decision IS DISTINCT FROM 'REFUSE' OR coalesce(length(btrim(motif)), 0) >= 10",
            name="motif_si_refus",
        ),
        CheckConstraint("motif IS NULL OR char_length(motif) <= 2000", name="motif_taille"),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_relecture_ressource",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_version_document"],
            ["version_document.id_version_document"],
            name="fk_relecture_version_document",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_relecteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_relecture_relecteur",
            ondelete="SET NULL",
        ),
        Index(
            "uq_relecture_en_attente",
            "id_ressource",
            unique=True,
            postgresql_where=text("decision IS NULL"),
        ),
    )

    id_relecture: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    # NULL pour un quiz (Sprint 9) : ses questions ne sont pas versionnées.
    id_version_document: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_soumission: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    id_relecteur: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    decision: Mapped[DecisionRelecture | None] = mapped_column(
        type_enum(DecisionRelecture, "decision_relecture"), nullable=True
    )
    motif: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_decision: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    version: Mapped[VersionDocument | None] = relationship()


class DroitsAuteur(Base):
    __tablename__ = "droits_auteur"
    __table_args__ = (
        CheckConstraint("length(btrim(titulaire)) > 0", name="titulaire_non_vide"),
        CheckConstraint("length(btrim(licence)) > 0", name="licence_non_vide"),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_droits_auteur_ressource",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_administrateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_droits_auteur_administrateur",
            ondelete="SET NULL",
        ),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    nature: Mapped[NatureDroits] = mapped_column(
        type_enum(NatureDroits, "nature_droits"), nullable=False
    )
    titulaire: Mapped[str] = mapped_column(Text, nullable=False)
    licence: Mapped[str] = mapped_column(Text, nullable=False)
    justificatif: Mapped[str | None] = mapped_column(Text, nullable=True)
    # NULL : droits du catalogue de départ, enregistrés par script.
    id_administrateur: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    date_verification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

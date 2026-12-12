"""Groupes d'apprenants, appartenances et affectations (Sprint 11, migration 0013, ADR-20).

- `groupe` : une classe ou une cohorte (H10), gérée par un seul enseignant ou formateur.
- `appartenance_groupe` : un apprenant dans un groupe (une fois). Un apprenant de moins de
  15 ans n'y entre qu'avec l'accord parental confirmé (C23, contrôlé par le service).
- `affectation` : un quiz ou un exercice publié donné à un groupe, échéance facultative
  (H11) ; une ressource n'est affectée qu'une fois au même groupe. Sprint 12 : ou un
  parcours (C28), une fois par groupe.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .enums import NiveauScolaire
from .profil import NIVEAU


class Groupe(Base):
    __tablename__ = "groupe"
    __table_args__ = (
        CheckConstraint("length(btrim(nom)) > 0", name="nom_non_vide"),
        CheckConstraint("char_length(nom) <= 120", name="nom_taille"),
        ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_groupe_enseignant",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["niveau"], ["niveau.code"], name="fk_groupe_niveau", ondelete="RESTRICT"
        ),
        UniqueConstraint("id_enseignant", "nom", name="uq_groupe_enseignant_nom"),
        ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_groupe_abonnement",
            ondelete="SET NULL",
        ),
    )

    id_groupe: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_enseignant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    nom: Mapped[str] = mapped_column(Text, nullable=False)
    niveau: Mapped[NiveauScolaire | None] = mapped_column(NIVEAU, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # Sprint 15 (C24) : groupe rattaché à l'abonnement d'un établissement ; ses membres
    # reçoivent une place tant qu'il en reste.
    id_abonnement: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )


class AppartenanceGroupe(Base):
    __tablename__ = "appartenance_groupe"
    __table_args__ = (
        PrimaryKeyConstraint("id_groupe", "id_apprenant", name="pk_appartenance_groupe"),
        ForeignKeyConstraint(
            ["id_groupe"],
            ["groupe.id_groupe"],
            name="fk_appartenance_groupe_groupe",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_appartenance_groupe_apprenant",
            ondelete="CASCADE",
        ),
    )

    id_groupe: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True))
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), index=True)
    date_ajout: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Affectation(Base):
    __tablename__ = "affectation"
    __table_args__ = (
        CheckConstraint(
            "date_echeance IS NULL OR date_echeance > date_affectation", name="echeance_future"
        ),
        CheckConstraint(
            "consigne IS NULL OR char_length(consigne) <= 2000", name="consigne_taille"
        ),
        ForeignKeyConstraint(
            ["id_groupe"],
            ["groupe.id_groupe"],
            name="fk_affectation_groupe",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_affectation_ressource",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id_groupe", "id_ressource", name="uq_affectation_groupe_ressource"),
        # Sprint 12 (migration 0014) : une ressource ou un parcours, jamais les deux.
        CheckConstraint("num_nonnulls(id_ressource, id_parcours) = 1", name="une_cible"),
        ForeignKeyConstraint(
            ["id_parcours"],
            ["parcours.id_parcours"],
            name="fk_affectation_parcours",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id_groupe", "id_parcours", name="uq_affectation_groupe_parcours"),
    )

    id_affectation: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_groupe: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_ressource: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    id_parcours: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    consigne: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_affectation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_echeance: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

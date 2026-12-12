"""Parcours ordonnés et orientations (Sprint 12, migration 0014, ADR-21).

- `parcours` : suite ordonnée de ressources publiées, construite par un enseignant
  (C27) et affectée à un groupe comme une ressource (C28).
- `element_parcours` : une ressource à une place ; ordre unique par parcours (différé
  à la fin de la transaction pour réordonner), une ressource une seule fois.
- `orientation` : conseil d'un tuteur vérifié à un apprenant (message, ressource
  facultative), marqué lu par l'apprenant.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


def uuid_pk(nom: str) -> Mapped[PyUUID]:
    return mapped_column(
        nom, PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


class Parcours(Base):
    __tablename__ = "parcours"
    __table_args__ = (
        CheckConstraint("length(btrim(titre)) > 0", name="titre_non_vide"),
        CheckConstraint("char_length(titre) <= 200", name="titre_taille"),
        CheckConstraint(
            "description IS NULL OR char_length(description) <= 2000", name="description_taille"
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_parcours_auteur",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id_auteur", "titre", name="uq_parcours_auteur_titre"),
    )

    id_parcours: Mapped[PyUUID] = uuid_pk("id_parcours")
    id_auteur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    titre: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ElementParcours(Base):
    __tablename__ = "element_parcours"
    __table_args__ = (
        CheckConstraint("ordre >= 1", name="ordre_positif"),
        ForeignKeyConstraint(
            ["id_parcours"],
            ["parcours.id_parcours"],
            name="fk_element_parcours_parcours",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_element_parcours_ressource",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "id_parcours",
            "ordre",
            name="uq_element_parcours_parcours_ordre",
            deferrable=True,
            initially="DEFERRED",
        ),
        UniqueConstraint(
            "id_parcours", "id_ressource", name="uq_element_parcours_parcours_ressource"
        ),
    )

    id_element: Mapped[PyUUID] = uuid_pk("id_element")
    id_parcours: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    ordre: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class Orientation(Base):
    __tablename__ = "orientation"
    __table_args__ = (
        CheckConstraint("length(btrim(message)) > 0", name="message_non_vide"),
        CheckConstraint("char_length(message) <= 1000", name="message_taille"),
        CheckConstraint("id_tuteur <> id_apprenant", name="tuteur_different"),
        ForeignKeyConstraint(
            ["id_tuteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_orientation_tuteur",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_orientation_apprenant",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_orientation_ressource",
            ondelete="SET NULL",
        ),
    )

    id_orientation: Mapped[PyUUID] = uuid_pk("id_orientation")
    id_tuteur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    id_ressource: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_orientation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_lecture: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

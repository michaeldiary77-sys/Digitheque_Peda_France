"""Référentiel pédagogique (Sprint 6, US-S6-02, migration 0008, ADR-15).

Cycle, niveau, discipline, notion et type de raisonnement. Les données sont chargées par
la migration (source notée dans `docs/README_S6.md`) et ne changent que par migration.

`niveau.code` reprend l'ENUM `niveau_scolaire` du Sprint 2 : `profil_apprenant.niveau`
devient une clé étrangère vers lui, sans reprise de données (T-S6-05, aucune valeur perdue).
"""

from __future__ import annotations

from uuid import UUID as PyUUID

from sqlalchemy import ForeignKeyConstraint, SmallInteger, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import NiveauScolaire
from .profil import NIVEAU


def pk(nom: str) -> Mapped[PyUUID]:
    return mapped_column(
        nom, PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


class Cycle(Base):
    __tablename__ = "cycle"
    __table_args__ = (
        UniqueConstraint("code", name="uq_cycle_code"),
        UniqueConstraint("ordre", name="uq_cycle_ordre"),
    )

    id_cycle: Mapped[PyUUID] = pk("id_cycle")
    code: Mapped[str] = mapped_column(Text, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)
    ordre: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    niveaux: Mapped[list["Niveau"]] = relationship(back_populates="cycle", order_by="Niveau.ordre")


class Niveau(Base):
    __tablename__ = "niveau"
    __table_args__ = (
        UniqueConstraint("code", name="uq_niveau_code"),
        UniqueConstraint("ordre", name="uq_niveau_ordre"),
        ForeignKeyConstraint(
            ["id_cycle"], ["cycle.id_cycle"], name="fk_niveau_cycle", ondelete="RESTRICT"
        ),
    )

    id_niveau: Mapped[PyUUID] = pk("id_niveau")
    code: Mapped[NiveauScolaire] = mapped_column(NIVEAU, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)
    ordre: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    id_cycle: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)

    cycle: Mapped[Cycle] = relationship(back_populates="niveaux")


class Discipline(Base):
    __tablename__ = "discipline"
    __table_args__ = (UniqueConstraint("code", name="uq_discipline_code"),)

    id_discipline: Mapped[PyUUID] = pk("id_discipline")
    code: Mapped[str] = mapped_column(Text, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)


class Notion(Base):
    __tablename__ = "notion"
    __table_args__ = (
        UniqueConstraint("code", name="uq_notion_code"),
        ForeignKeyConstraint(
            ["id_discipline"],
            ["discipline.id_discipline"],
            name="fk_notion_discipline",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_cycle"], ["cycle.id_cycle"], name="fk_notion_cycle", ondelete="RESTRICT"
        ),
    )

    id_notion: Mapped[PyUUID] = pk("id_notion")
    id_discipline: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_cycle: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)
    theme: Mapped[str] = mapped_column(Text, nullable=False)

    cycle: Mapped[Cycle] = relationship()
    discipline: Mapped[Discipline] = relationship()


class TypeRaisonnement(Base):
    __tablename__ = "type_raisonnement"
    __table_args__ = (UniqueConstraint("code", name="uq_type_raisonnement_code"),)

    id_type_raisonnement: Mapped[PyUUID] = pk("id_type_raisonnement")
    code: Mapped[str] = mapped_column(Text, nullable=False)
    libelle: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

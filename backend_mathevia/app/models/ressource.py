"""Ressources pédagogiques (Sprint 6, US-S6-02, migration 0008, ADR-15).

Table commune `ressource` et une table 1-1 par type (livre, fiche méthode, quiz,
exercice), sur le modèle des profils (ADR-01). La conformité « type de la ressource =
table de détail » est contrôlée par l'application.

Recherche plein texte : colonne générée `recherche` (configuration `french`) et index GIN.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKeyConstraint,
    Index,
    PrimaryKeyConstraint,
    SmallInteger,
    Text,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import NiveauAcces, StatutRessource, TypeRessource
from .profil import type_enum
from .referentiel import Discipline, Niveau, Notion, TypeRaisonnement

EXPRESSION_RECHERCHE = "to_tsvector('french'::regconfig, titre || ' ' || resume)"


class Ressource(Base):
    __tablename__ = "ressource"
    __table_args__ = (
        CheckConstraint("length(btrim(titre)) > 0", name="titre_non_vide"),
        CheckConstraint("length(btrim(licence)) > 0", name="licence_non_vide"),
        CheckConstraint(
            "statut <> 'PUBLIE' OR date_publication IS NOT NULL", name="publication_datee"
        ),
        ForeignKeyConstraint(
            ["id_discipline"],
            ["discipline.id_discipline"],
            name="fk_ressource_discipline",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id_niveau"], ["niveau.id_niveau"], name="fk_ressource_niveau", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_ressource_auteur",
            ondelete="SET NULL",
        ),
        Index("ix_ressource_recherche", "recherche", postgresql_using="gin"),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    type_ressource: Mapped[TypeRessource] = mapped_column(
        type_enum(TypeRessource, "type_ressource"), nullable=False, index=True
    )
    titre: Mapped[str] = mapped_column(Text, nullable=False)
    resume: Mapped[str] = mapped_column(Text, nullable=False)
    id_discipline: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_niveau: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    acces: Mapped[NiveauAcces] = mapped_column(
        type_enum(NiveauAcces, "niveau_acces"),
        nullable=False,
        default=NiveauAcces.CONNECTE,
        server_default=NiveauAcces.CONNECTE.value,
    )
    statut: Mapped[StatutRessource] = mapped_column(
        type_enum(StatutRessource, "statut_ressource"),
        nullable=False,
        default=StatutRessource.BROUILLON,
        server_default=StatutRessource.BROUILLON.value,
        index=True,
    )
    # T-S6-10 : licence obligatoire (contenu original ou sous licence, aucun manuel d'éditeur).
    licence: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Sprint 8 (0010) : marqueur indexable par les moteurs de recherche, posé à la publication.
    indexable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Sprint 7 (0009) : concepteur qui a créé le brouillon ; NULL pour le catalogue de départ.
    id_auteur: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_publication: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recherche: Mapped[str] = mapped_column(
        TSVECTOR, Computed(EXPRESSION_RECHERCHE, persisted=True), nullable=True
    )

    discipline: Mapped[Discipline] = relationship()
    niveau: Mapped[Niveau] = relationship()
    notions: Mapped[list[Notion]] = relationship(
        secondary="ressource_notion", order_by="Notion.libelle"
    )


class RessourceNotion(Base):
    __tablename__ = "ressource_notion"
    __table_args__ = (
        PrimaryKeyConstraint("id_ressource", "id_notion", name="pk_ressource_notion"),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_ressource_notion_ressource",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_notion"],
            ["notion.id_notion"],
            name="fk_ressource_notion_notion",
            ondelete="RESTRICT",
        ),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True))
    id_notion: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), index=True)


def fk_ressource(table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["id_ressource"],
        ["ressource.id_ressource"],
        name=f"fk_{table}_ressource",
        ondelete="CASCADE",
    )


class Livre(Base):
    __tablename__ = "livre"
    __table_args__ = (
        fk_ressource("livre"),
        CheckConstraint(
            "nombre_chapitres IS NULL OR nombre_chapitres >= 1", name="nombre_chapitres"
        ),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    nombre_chapitres: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    isbn: Mapped[str | None] = mapped_column(Text, nullable=True)


class FicheMethode(Base):
    __tablename__ = "fiche_methode"
    __table_args__ = (
        fk_ressource("fiche_methode"),
        CheckConstraint("cardinality(etapes) >= 1", name="etapes_non_vide"),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    objectif: Mapped[str] = mapped_column(Text, nullable=False)
    etapes: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)


class Quiz(Base):
    __tablename__ = "quiz"
    __table_args__ = (
        fk_ressource("quiz"),
        CheckConstraint(
            "duree_minutes IS NULL OR duree_minutes BETWEEN 1 AND 240", name="duree_minutes"
        ),
        CheckConstraint(
            "nombre_questions IS NULL OR nombre_questions >= 1", name="nombre_questions"
        ),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    duree_minutes: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    nombre_questions: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)


class Exercice(Base):
    __tablename__ = "exercice"
    __table_args__ = (
        fk_ressource("exercice"),
        ForeignKeyConstraint(
            ["id_type_raisonnement"],
            ["type_raisonnement.id_type_raisonnement"],
            name="fk_exercice_type_raisonnement",
            ondelete="RESTRICT",
        ),
        CheckConstraint("difficulte BETWEEN 1 AND 5", name="difficulte"),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    enonce: Mapped[str] = mapped_column(Text, nullable=False)
    difficulte: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    indication: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_type_raisonnement: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )

    # 0019 : corrigé. Travail donné : montré une fois la copie corrigée ; catalogue : à la demande.
    corrige: Mapped[str | None] = mapped_column(Text, nullable=True)

    type_raisonnement: Mapped[TypeRaisonnement | None] = relationship()


class Cours(Base):
    """Cours : texte et formules `$…$`. Rédigé par un enseignant pour ses classes (0019) ou
    publié au catalogue (ADR-29)."""

    __tablename__ = "cours"
    __table_args__ = (
        fk_ressource("cours"),
        CheckConstraint("length(btrim(contenu)) > 0", name="contenu_non_vide"),
    )

    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    contenu: Mapped[str] = mapped_column(Text, nullable=False)


DETAIL_PAR_TYPE = {
    TypeRessource.LIVRE: Livre,
    TypeRessource.FICHE_METHODE: FicheMethode,
    TypeRessource.QUIZ: Quiz,
    TypeRessource.EXERCICE: Exercice,
    TypeRessource.COURS: Cours,
}

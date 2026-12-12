"""Versions LaTeX et compilations (Sprint 7, US-S7-02, migration 0009, ADR-16).

Chaque enregistrement d'un brouillon crée une ligne `version_document` (numéro 1, 2, …) ;
aucune version n'est modifiée. Le concepteur écrit le **corps** du document ; le préambule
vient du modèle choisi par le serveur (livre ou fiche méthode).

`compilation` garde le résultat de chaque compilation : le PDF (statut COMPILE) ou la
liste des erreurs (statut ERREUR), avec un extrait du journal de TeX.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    LargeBinary,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import StatutCompilation
from .profil import type_enum

PDF_MAX_OCTETS = 20 * 1024 * 1024


class VersionDocument(Base):
    __tablename__ = "version_document"
    __table_args__ = (
        UniqueConstraint("id_ressource", "numero", name="uq_version_document_ressource_numero"),
        CheckConstraint("numero >= 1", name="numero_positif"),
        CheckConstraint("char_length(contenu_latex) <= 1000000", name="contenu_taille"),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_version_document_ressource",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_version_document_auteur",
            ondelete="RESTRICT",
        ),
    )

    id_version_document: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    contenu_latex: Mapped[str] = mapped_column(Text, nullable=False)
    commentaire: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_auteur: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    compilations: Mapped[list["Compilation"]] = relationship(
        back_populates="version", order_by="Compilation.date_compilation.desc()"
    )


class Compilation(Base):
    __tablename__ = "compilation"
    __table_args__ = (
        CheckConstraint("statut <> 'COMPILE' OR pdf IS NOT NULL", name="pdf_si_compile"),
        CheckConstraint(
            "statut <> 'ERREUR' OR cardinality(erreurs) >= 1", name="erreurs_si_erreur"
        ),
        CheckConstraint(f"pdf IS NULL OR octet_length(pdf) <= {PDF_MAX_OCTETS}", name="pdf_taille"),
        CheckConstraint("duree_ms >= 0", name="duree_positive"),
        ForeignKeyConstraint(
            ["id_version_document"],
            ["version_document.id_version_document"],
            name="fk_compilation_version_document",
            ondelete="CASCADE",
        ),
    )

    id_compilation: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_version_document: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), nullable=False, index=True
    )
    statut: Mapped[StatutCompilation] = mapped_column(
        type_enum(StatutCompilation, "statut_compilation"), nullable=False
    )
    date_compilation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    duree_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    pdf: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    erreurs: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    journal: Mapped[str | None] = mapped_column(Text, nullable=True)

    version: Mapped[VersionDocument] = relationship(back_populates="compilations")

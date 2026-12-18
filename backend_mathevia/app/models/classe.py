"""Espace de l'enseignant : invitations dans une classe et copies des élèves (migration 0019).

- `invitation_classe` : un élève est invité par son adresse ; il rejoint la classe quand il
  accepte depuis son espace. Une invitation annulée perd son groupe : la ligne reste jusqu'à
  la purge pour compter dans la limite quotidienne d'envois de l'enseignant.
- `page_copie` (0020) : photo d'une page manuscrite ; brouillon tant que la copie n'est pas rendue.
- `copie` : réponse rédigée d'un élève à un exercice donné à sa classe, puis correction de
  l'enseignant (note sur 20, commentaire, ou les deux).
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
    LargeBinary,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .enums import AppreciationCopie
from .profil import type_enum


class InvitationClasse(Base):
    __tablename__ = "invitation_classe"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minuscule"),
        ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_invitation_classe_enseignant",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_groupe"],
            ["groupe.id_groupe"],
            name="fk_invitation_classe_groupe",
            ondelete="SET NULL",
        ),
        UniqueConstraint("id_groupe", "email", name="uq_invitation_classe_groupe_email"),
    )

    id_invitation: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_enseignant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_groupe: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    email: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    date_envoi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_refus: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


APPRECIATION = type_enum(AppreciationCopie, "appreciation_copie")


class Copie(Base):
    __tablename__ = "copie"
    __table_args__ = (
        CheckConstraint("note IS NULL OR note BETWEEN 0 AND 20", name="note_sur_20"),
        CheckConstraint(
            "(date_correction IS NOT NULL) = "
            "(num_nonnulls(note, commentaire, raisonnement, redaction, calculs) > 0)",
            name="correction_complete",
        ),
        ForeignKeyConstraint(
            ["id_affectation"],
            ["affectation.id_affectation"],
            name="fk_copie_affectation",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_copie_apprenant",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id_affectation", "id_apprenant", name="uq_copie_affectation_apprenant"),
    )

    id_copie: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_affectation: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    # Vide si la copie n'a que des photos ; l'application refuse une copie sans rien.
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    date_rendu: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    note: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    commentaire: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 0024 : appréciations facultatives de l'enseignant (DG-02).
    raisonnement: Mapped[AppreciationCopie | None] = mapped_column(APPRECIATION, nullable=True)
    redaction: Mapped[AppreciationCopie | None] = mapped_column(APPRECIATION, nullable=True)
    calculs: Mapped[AppreciationCopie | None] = mapped_column(APPRECIATION, nullable=True)
    date_correction: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PageCopie(Base):
    __tablename__ = "page_copie"
    __table_args__ = (
        CheckConstraint("octet_length(image) > 0", name="image_non_vide"),
        ForeignKeyConstraint(
            ["id_affectation"],
            ["affectation.id_affectation"],
            name="fk_page_copie_affectation",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_page_copie_apprenant",
            ondelete="CASCADE",
        ),
        Index("ix_page_copie_affectation_apprenant", "id_affectation", "id_apprenant"),
    )

    id_page: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_affectation: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    image: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    date_ajout: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MembreEtablissement(Base):
    """Enseignant invité par un établissement (0021) ; membre une fois qu'il a accepté.

    Un membre retiré garde sa ligne jusqu'à la purge : l'envoi compte toujours dans la limite
    quotidienne."""

    __tablename__ = "membre_etablissement"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minuscule"),
        CheckConstraint(
            "date_acceptation IS NULL OR id_enseignant IS NOT NULL", name="acceptation_signee"
        ),
        ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_membre_etablissement_etablissement",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_membre_etablissement_enseignant",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "id_etablissement", "email", name="uq_membre_etablissement_etablissement_email"
        ),
    )

    id_membre: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_etablissement: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    id_enseignant: Mapped[PyUUID | None] = mapped_column(
        PGUUID(as_uuid=True), nullable=True, index=True
    )
    date_envoi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_acceptation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    date_refus: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_retrait: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

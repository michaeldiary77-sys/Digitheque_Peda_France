"""Consentement RGPD, refus anonyme et consentement parental (dictionnaire v2, ADR-13)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID as PyUUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import StatutConsentementParental

if TYPE_CHECKING:
    from .utilisateur import Utilisateur


class ConsentementRGPD(Base):
    """Historique des décisions (ADR-13) : vrai = acceptation, faux = retrait.

    La décision en vigueur est la plus récente. Aucune ligne n'est modifiée ni supprimée.
    """

    __tablename__ = "consentement_rgpd"

    id_consentement_rgpd: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=False, index=True
    )
    decision: Mapped[bool] = mapped_column(Boolean, nullable=False)
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    utilisateur: Mapped["Utilisateur"] = relationship(back_populates="consentements_rgpd")


class RefusConsentementRGPD(Base):
    """Refus anonyme (H27) : 2 colonnes, aucune FK, aucune donnée personnelle."""

    __tablename__ = "refus_consentement_rgpd"

    id_refus_consentement_rgpd: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ConsentementParental(Base):
    __tablename__ = "consentement_parental"

    __table_args__ = (
        CheckConstraint(
            "id_parent IS NULL OR id_parent <> id_utilisateur",
            name="ck_consentement_parental_parent_different",
        ),
        CheckConstraint(
            "email_parent = lower(email_parent)",
            name="ck_consentement_parental_email_minuscule",
        ),
        CheckConstraint(
            "statut = 'EN_ATTENTE' OR date_decision IS NOT NULL",
            name="ck_consentement_parental_date_si_decision",
        ),
    )

    id_consentement_parental: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=False, index=True
    )
    id_parent: Mapped[PyUUID | None] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=True, index=True
    )
    email_parent: Mapped[str] = mapped_column(Text, nullable=False)
    statut: Mapped[StatutConsentementParental] = mapped_column(
        Enum(
            StatutConsentementParental,
            name="statut_consentement_parental",
            create_type=False,
        ),
        nullable=False,
        default=StatutConsentementParental.EN_ATTENTE,
        server_default=StatutConsentementParental.EN_ATTENTE.value,
    )
    date_decision: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    moyen_verification: Mapped[str] = mapped_column(
        Text, nullable=False, default="EMAIL_LIEN", server_default="EMAIL_LIEN"
    )
    # Sprint 4 (migration 0006) : empreinte SHA-256 du lien envoyé au parent (ADR-05), effacée
    # après la décision ou quand une nouvelle demande remplace celle-ci.
    jeton_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    date_demande: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    apprenant: Mapped["Utilisateur"] = relationship(
        back_populates="consentements_parentaux", foreign_keys=[id_utilisateur]
    )
    parent: Mapped["Utilisateur | None"] = relationship(
        back_populates="consentements_donnes", foreign_keys=[id_parent]
    )

"""Sessions et jetons de réinitialisation : empreintes SHA-256 (ADR-05)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID as PyUUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .utilisateur import Utilisateur


class SessionUtilisateur(Base):
    __tablename__ = "session"

    __table_args__ = (
        CheckConstraint(
            "date_expiration > date_ouverture",
            name="ck_session_expiration_apres_ouverture",
        ),
        CheckConstraint(
            "date_fermeture IS NULL OR date_fermeture >= date_ouverture",
            name="ck_session_fermeture_apres_ouverture",
        ),
    )

    id_session: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="CASCADE"), nullable=False, index=True
    )
    jeton_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    date_ouverture: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_expiration: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    date_fermeture: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    utilisateur: Mapped["Utilisateur"] = relationship(back_populates="sessions")


class JetonReinitialisation(Base):
    __tablename__ = "jeton_reinitialisation"

    id_jeton_reinitialisation: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="CASCADE"), nullable=False, index=True
    )
    valeur_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    date_expiration: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    utilise: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    utilisateur: Mapped["Utilisateur"] = relationship(back_populates="jetons_reinitialisation")

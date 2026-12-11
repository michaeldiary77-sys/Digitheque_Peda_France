"""Journal d'audit : compte concerné et auteur tous deux nullable (Q-07)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID as PyUUID

from sqlalchemy import DateTime, Enum, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import TypeEvenementAudit

if TYPE_CHECKING:
    from .utilisateur import Utilisateur


class EvenementAudit(Base):
    __tablename__ = "evenement_audit"

    id_evenement_audit: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID | None] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=True, index=True
    )
    id_utilisateur_auteur: Mapped[PyUUID | None] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=True, index=True
    )
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    type_evenement: Mapped[TypeEvenementAudit] = mapped_column(
        Enum(TypeEvenementAudit, name="type_evenement_audit", create_type=False), nullable=False
    )
    action: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)

    utilisateur: Mapped["Utilisateur | None"] = relationship(
        back_populates="evenements_audit", foreign_keys=[id_utilisateur]
    )
    auteur: Mapped["Utilisateur | None"] = relationship(
        back_populates="evenements_audit_auteur", foreign_keys=[id_utilisateur_auteur]
    )

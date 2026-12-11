"""Demandes d'exercice des droits RGPD (dictionnaire v2)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID as PyUUID

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import StatutDemandeRGPD, TypeDroit

if TYPE_CHECKING:
    from .utilisateur import Utilisateur


class DemandeDroitRGPD(Base):
    __tablename__ = "demande_droit_rgpd"

    __table_args__ = (
        CheckConstraint(
            "(statut <> 'TRAITEE' OR date_traitement IS NOT NULL) "
            "AND (date_traitement IS NULL OR date_traitement >= date_demande)",
            name="ck_demande_droit_rgpd_traitement",
        ),
    )

    id_demande_droit_rgpd: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_utilisateur: Mapped[PyUUID] = mapped_column(
        ForeignKey("utilisateur.id_utilisateur", ondelete="RESTRICT"), nullable=False, index=True
    )
    type_droit: Mapped[TypeDroit] = mapped_column(
        Enum(TypeDroit, name="type_droit", create_type=False), nullable=False
    )
    date_demande: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    statut: Mapped[StatutDemandeRGPD] = mapped_column(
        Enum(StatutDemandeRGPD, name="statut_demande_rgpd", create_type=False),
        nullable=False,
        default=StatutDemandeRGPD.ENREGISTREE,
        server_default=StatutDemandeRGPD.ENREGISTREE.value,
    )
    date_traitement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    utilisateur: Mapped["Utilisateur"] = relationship(back_populates="demandes_droit")

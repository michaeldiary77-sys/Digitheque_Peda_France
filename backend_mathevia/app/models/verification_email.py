"""Vérification de l'adresse e-mail avant l'inscription.

Un code à 6 chiffres est envoyé à l'adresse ; s'il est confirmé à temps, un jeton à usage
unique permet de créer le compte avec cette adresse. Le code et le jeton ne sont stockés
que sous forme d'empreinte SHA-256 (comme les jetons de session, ADR-12).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class VerificationEmail(Base):
    __tablename__ = "verification_email"
    __table_args__ = (CheckConstraint("tentatives >= 0", name="ck_verification_email_tentatives"),)

    id_verification_email: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    email: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_expiration: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    tentatives: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jeton_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    date_expiration_jeton: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    utilise: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

"""Table `utilisateur` : 9 colonnes et 4 CHECK (dictionnaire v2)."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID as PyUUID

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, Text, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import RoleUtilisateur, StatutCompte

if TYPE_CHECKING:
    from .audit import EvenementAudit
    from .consentement import ConsentementParental, ConsentementRGPD
    from .rgpd import DemandeDroitRGPD
    from .session import JetonReinitialisation, SessionUtilisateur


class Utilisateur(Base):
    __tablename__ = "utilisateur"

    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_utilisateur_email_minuscule"),
        CheckConstraint("length(btrim(nom)) > 0", name="ck_utilisateur_nom_non_vide"),
        CheckConstraint("length(btrim(prenom)) > 0", name="ck_utilisateur_prenom_non_vide"),
        CheckConstraint(
            "date_naissance IS NULL OR role = 'APPRENANT'",
            name="ck_utilisateur_naissance_apprenant",
        ),
    )

    id_utilisateur: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(Text, nullable=False)
    nom: Mapped[str] = mapped_column(Text, nullable=False)
    prenom: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[RoleUtilisateur] = mapped_column(
        Enum(RoleUtilisateur, name="role_utilisateur", create_type=False), nullable=False
    )
    date_naissance: Mapped[date | None] = mapped_column(Date, nullable=True)
    statut_compte: Mapped[StatutCompte] = mapped_column(
        Enum(StatutCompte, name="statut_compte", create_type=False),
        nullable=False,
        default=StatutCompte.EN_ATTENTE_ACTIVATION,
        server_default=StatutCompte.EN_ATTENTE_ACTIVATION.value,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    consentements_rgpd: Mapped[list["ConsentementRGPD"]] = relationship(
        back_populates="utilisateur"
    )
    consentements_parentaux: Mapped[list["ConsentementParental"]] = relationship(
        back_populates="apprenant",
        foreign_keys="ConsentementParental.id_utilisateur",
    )
    consentements_donnes: Mapped[list["ConsentementParental"]] = relationship(
        back_populates="parent", foreign_keys="ConsentementParental.id_parent"
    )
    sessions: Mapped[list["SessionUtilisateur"]] = relationship(back_populates="utilisateur")
    jetons_reinitialisation: Mapped[list["JetonReinitialisation"]] = relationship(
        back_populates="utilisateur"
    )
    demandes_droit: Mapped[list["DemandeDroitRGPD"]] = relationship(back_populates="utilisateur")
    evenements_audit: Mapped[list["EvenementAudit"]] = relationship(
        back_populates="utilisateur", foreign_keys="EvenementAudit.id_utilisateur"
    )
    evenements_audit_auteur: Mapped[list["EvenementAudit"]] = relationship(
        back_populates="auteur", foreign_keys="EvenementAudit.id_utilisateur_auteur"
    )

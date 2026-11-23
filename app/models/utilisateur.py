import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import Role, StatutCompte


class Utilisateur(Base):
    """Table commune des comptes (ADR-01). Inscription minimale : C63 ; profil : C64."""

    __tablename__ = "utilisateur"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minuscule"),  # ADR-09
        CheckConstraint("length(trim(nom)) > 0 AND length(trim(prenom)) > 0", name="nom_prenom_non_vides"),
    )

    id_utilisateur: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    email: Mapped[str] = mapped_column(String(255), unique=True)  # H3
    mot_de_passe_hash: Mapped[str] = mapped_column(Text)  # jamais le mot de passe
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(Enum(Role, name="role_utilisateur", create_type=False))
    date_naissance: Mapped[date | None] = mapped_column(Date)  # C64 : vide jusqu'au formulaire
    statut_compte: Mapped[StatutCompte] = mapped_column(
        Enum(StatutCompte, name="statut_compte", create_type=False),
        server_default="EN_ATTENTE_ACTIVATION",
    )
    date_creation: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

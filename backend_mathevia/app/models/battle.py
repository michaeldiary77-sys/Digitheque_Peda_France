"""Battles de mathématiques (0023, ADR-32).

- `joueur_battle` : l'élève a choisi de participer ; il n'apparaît que sous ce pseudonyme.
- `battle` : un duel (public, ou privé avec un code) ou une Battle de classe, avec une limite.
- `question_battle` : les mêmes questions, dans le même ordre, pour tous.
- `participation_battle` : points, réponses justes et temps de réponse, tenus à jour.
- `reponse_battle` : juste ou faux par question ; la réponse elle-même n'est pas gardée.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .enums import FormatBattle
from .profil import type_enum

UUID = PGUUID(as_uuid=True)
DATE = DateTime(timezone=True)


def cle(table: str, colonne: str, cible: str, nom: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint([colonne], [cible], name=f"fk_{table}_{nom}", ondelete="CASCADE")


class JoueurBattle(Base):
    __tablename__ = "joueur_battle"
    __table_args__ = (
        cle("joueur_battle", "id_apprenant", "utilisateur.id_utilisateur", "apprenant"),
        UniqueConstraint("pseudonyme", name="uq_joueur_battle_pseudonyme"),
    )

    id_apprenant: Mapped[PyUUID] = mapped_column(UUID, primary_key=True)
    pseudonyme: Mapped[str] = mapped_column(Text, nullable=False)
    date_inscription: Mapped[datetime] = mapped_column(
        DATE, nullable=False, server_default=func.now()
    )


class Battle(Base):
    __tablename__ = "battle"
    __table_args__ = (
        CheckConstraint("(format = 'DUEL') = (id_groupe IS NULL)", name="classe_hors_duel"),
        ForeignKeyConstraint(
            ["id_niveau"], ["niveau.id_niveau"], name="fk_battle_niveau", ondelete="RESTRICT"
        ),
        cle("battle", "id_groupe", "groupe.id_groupe", "groupe"),
        UniqueConstraint("code", name="uq_battle_code"),
        Index("ix_battle_ouvertes", "date_limite", postgresql_where=text("date_cloture IS NULL")),
    )

    id_battle: Mapped[PyUUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    format: Mapped[FormatBattle] = mapped_column(
        type_enum(FormatBattle, "format_battle"), nullable=False
    )
    titre: Mapped[str] = mapped_column(Text, nullable=False)
    id_niveau: Mapped[PyUUID] = mapped_column(UUID, nullable=False)
    id_groupe: Mapped[PyUUID | None] = mapped_column(UUID, nullable=True, index=True)
    # Duel privé : code à donner à un camarade. NULL : duel public ou Battle de classe.
    code: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(DATE, nullable=False, server_default=func.now())
    date_limite: Mapped[datetime] = mapped_column(DATE, nullable=False)
    date_cloture: Mapped[datetime | None] = mapped_column(DATE, nullable=True)


class QuestionBattle(Base):
    __tablename__ = "question_battle"
    __table_args__ = (
        cle("question_battle", "id_battle", "battle.id_battle", "battle"),
        cle("question_battle", "id_question", "question.id_question", "question"),
        UniqueConstraint("id_battle", "ordre", name="uq_question_battle_battle_ordre"),
    )

    id_battle: Mapped[PyUUID] = mapped_column(UUID, primary_key=True)
    id_question: Mapped[PyUUID] = mapped_column(UUID, primary_key=True, index=True)
    ordre: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class ParticipationBattle(Base):
    __tablename__ = "participation_battle"
    __table_args__ = (
        CheckConstraint("equipe IN (1, 2)", name="equipe"),
        CheckConstraint("points >= 0 AND justes >= 0 AND duree_ms >= 0", name="positifs"),
        cle("participation_battle", "id_battle", "battle.id_battle", "battle"),
        cle("participation_battle", "id_apprenant", "joueur_battle.id_apprenant", "joueur"),
        UniqueConstraint(
            "id_battle", "id_apprenant", name="uq_participation_battle_battle_apprenant"
        ),
    )

    id_participation: Mapped[PyUUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    id_battle: Mapped[PyUUID] = mapped_column(UUID, nullable=False)
    id_apprenant: Mapped[PyUUID] = mapped_column(UUID, nullable=False, index=True)
    equipe: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    date_inscription: Mapped[datetime] = mapped_column(
        DATE, nullable=False, server_default=func.now()
    )
    date_debut: Mapped[datetime | None] = mapped_column(DATE, nullable=True)
    date_fin: Mapped[datetime | None] = mapped_column(DATE, nullable=True)
    # Moment où la question en cours a été affichée : le temps est mesuré par le serveur.
    question_debut: Mapped[datetime | None] = mapped_column(DATE, nullable=True)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    justes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    duree_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    victoire: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )


class ReponseBattle(Base):
    __tablename__ = "reponse_battle"
    __table_args__ = (
        cle(
            "reponse_battle",
            "id_participation",
            "participation_battle.id_participation",
            "participation",
        ),
        cle("reponse_battle", "id_question", "question.id_question", "question"),
    )

    id_participation: Mapped[PyUUID] = mapped_column(UUID, primary_key=True)
    id_question: Mapped[PyUUID] = mapped_column(UUID, primary_key=True, index=True)
    est_correcte: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    duree_ms: Mapped[int] = mapped_column(Integer, nullable=False)

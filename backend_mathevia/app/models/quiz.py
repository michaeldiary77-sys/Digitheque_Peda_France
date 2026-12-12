"""Questions de quiz, tentatives et réponses (Sprint 9, US-S9-02, migration 0011, ADR-18).

- `question` : questions d'un quiz (`ressource` de type QUIZ), dans un ordre unique
  (1, 2, …) ; chaque type a ses champs obligatoires (CHECK).
- `tentative_quiz` : une passation par un apprenant ; une seule EN_COURS par quiz et par
  apprenant ; le score est figé à la fin.
- `reponse_apprenant` : une réponse par question et par tentative, corrigée à l'envoi pour
  QCM et NUMERIQUE (TEXTE_LIBRE : `est_correcte` NULL, auto-évaluation au Sprint 10).

Sprint 10 (migration 0012, ADR-19) : `tentative_quiz.mode`, `reponse_apprenant.auto_evaluation`
et la table `correction` (correction détaillée en LaTeX, une par question).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID as PyUUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import ModeQuiz, StatutTentative, TypeQuestion
from .profil import type_enum

POINTS = Numeric(5, 2)
VALEUR = Numeric(18, 6)


class Question(Base):
    __tablename__ = "question"
    __table_args__ = (
        UniqueConstraint(
            "id_ressource",
            "ordre",
            name="uq_question_ressource_ordre",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("ordre >= 1", name="ordre_positif"),
        CheckConstraint("length(btrim(enonce)) > 0", name="enonce_non_vide"),
        CheckConstraint("points > 0", name="points_positifs"),
        CheckConstraint(
            "type_question <> 'QCM' OR (cardinality(options) >= 2 "
            "AND cardinality(bonnes_reponses) >= 1)",
            name="qcm_complet",
        ),
        CheckConstraint(
            "type_question <> 'NUMERIQUE' OR (valeur_attendue IS NOT NULL "
            "AND tolerance IS NOT NULL AND tolerance >= 0)",
            name="numerique_complet",
        ),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_question_ressource",
            ondelete="CASCADE",
        ),
    )

    id_question: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    ordre: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    type_question: Mapped[TypeQuestion] = mapped_column(
        type_enum(TypeQuestion, "type_question"), nullable=False
    )
    enonce: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str] | None] = mapped_column(ARRAY(Text), nullable=True)
    bonnes_reponses: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger), nullable=True)
    valeur_attendue: Mapped[Decimal | None] = mapped_column(VALEUR, nullable=True)
    tolerance: Mapped[Decimal | None] = mapped_column(VALEUR, nullable=True)
    reponse_modele: Mapped[str | None] = mapped_column(Text, nullable=True)
    explication: Mapped[str | None] = mapped_column(Text, nullable=True)
    points: Mapped[Decimal] = mapped_column(
        POINTS, nullable=False, default=Decimal(1), server_default=text("1")
    )

    correction: Mapped[Correction | None] = relationship(
        back_populates="question", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def correction_latex(self) -> str | None:
        return self.correction.contenu_latex if self.correction else None

    @property
    def correction_validee(self) -> bool:
        return bool(self.correction and self.correction.id_validateur)


class Correction(Base):
    """Correction détaillée d'une question (texte avec formules LaTeX `$…$`, rendu par le
    frontend). Validée quand le relecteur valide le quiz (T-S10-08)."""

    __tablename__ = "correction"
    __table_args__ = (
        CheckConstraint("length(btrim(contenu_latex)) > 0", name="contenu_non_vide"),
        CheckConstraint("char_length(contenu_latex) <= 10000", name="contenu_taille"),
        CheckConstraint(
            "(id_validateur IS NULL) OR (date_validation IS NOT NULL)", name="validation_datee"
        ),
        ForeignKeyConstraint(
            ["id_question"],
            ["question.id_question"],
            name="fk_correction_question",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_correction_auteur",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["id_validateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_correction_validateur",
            ondelete="SET NULL",
        ),
        UniqueConstraint("id_question", name="uq_correction_id_question"),
    )

    id_correction: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_question: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    contenu_latex: Mapped[str] = mapped_column(Text, nullable=False)
    id_auteur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_redaction: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    id_validateur: Mapped[PyUUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    date_validation: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    question: Mapped[Question] = relationship(back_populates="correction")


class TentativeQuiz(Base):
    __tablename__ = "tentative_quiz"
    __table_args__ = (
        CheckConstraint(
            "(statut = 'TERMINEE') = (date_fin IS NOT NULL AND score IS NOT NULL)",
            name="fin_complete",
        ),
        CheckConstraint("score IS NULL OR (score >= 0 AND score <= score_max)", name="score"),
        ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_tentative_quiz_ressource",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_tentative_quiz_apprenant",
            ondelete="CASCADE",
        ),
        Index(
            "uq_tentative_quiz_en_cours",
            "id_ressource",
            "id_apprenant",
            unique=True,
            postgresql_where=text("statut = 'EN_COURS'"),
        ),
    )

    id_tentative: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_ressource: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    id_apprenant: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    statut: Mapped[StatutTentative] = mapped_column(
        type_enum(StatutTentative, "statut_tentative"),
        nullable=False,
        default=StatutTentative.EN_COURS,
        server_default=StatutTentative.EN_COURS.value,
    )
    date_debut: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    date_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score: Mapped[Decimal | None] = mapped_column(POINTS, nullable=True)
    score_max: Mapped[Decimal] = mapped_column(POINTS, nullable=False)
    mode: Mapped[ModeQuiz] = mapped_column(
        type_enum(ModeQuiz, "mode_quiz"),
        nullable=False,
        default=ModeQuiz.ENTRAINEMENT,
        server_default=ModeQuiz.ENTRAINEMENT.value,
    )


class ReponseApprenant(Base):
    __tablename__ = "reponse_apprenant"
    __table_args__ = (
        UniqueConstraint(
            "id_tentative", "id_question", name="uq_reponse_apprenant_tentative_question"
        ),
        CheckConstraint("num_nonnulls(choix, valeur_numerique, texte) = 1", name="une_seule_forme"),
        CheckConstraint("points_obtenus IS NULL OR points_obtenus >= 0", name="points_positifs"),
        CheckConstraint(
            "auto_evaluation IS NULL OR texte IS NOT NULL", name="auto_evaluation_texte_libre"
        ),
        ForeignKeyConstraint(
            ["id_tentative"],
            ["tentative_quiz.id_tentative"],
            name="fk_reponse_apprenant_tentative",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_question"],
            ["question.id_question"],
            name="fk_reponse_apprenant_question",
            ondelete="CASCADE",
        ),
    )

    id_reponse: Mapped[PyUUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    id_tentative: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    id_question: Mapped[PyUUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)
    choix: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger), nullable=True)
    valeur_numerique: Mapped[Decimal | None] = mapped_column(VALEUR, nullable=True)
    texte: Mapped[str | None] = mapped_column(Text, nullable=True)
    est_correcte: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    points_obtenus: Mapped[Decimal | None] = mapped_column(POINTS, nullable=True)
    # Sprint 10 (C61) : l'apprenant juge sa réponse à texte libre une fois le quiz terminé.
    auto_evaluation: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    date_reponse: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

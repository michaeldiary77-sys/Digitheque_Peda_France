"""0011 — questions de quiz, tentatives et réponses (Sprint 9, US-S9-02, ADR-18).

Révision : 0011_quiz_tentatives. Chaînée après 0010 (ADR-08).

1. ENUM `type_question` (QCM, NUMERIQUE, TEXTE_LIBRE) et `statut_tentative`.
2. Tables `question` (ordre unique par quiz, contrainte différée pour permettre de
   réordonner), `tentative_quiz` (une seule EN_COURS par quiz et par apprenant) et
   `reponse_apprenant` (une réponse par question et par tentative).
3. `relecture.id_version_document` devient facultatif : un quiz est relu sans version
   LaTeX.

Noms identiques aux modèles (`app/models/quiz.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011_quiz_tentatives"
down_revision = "0010_relecture_publication"
branch_labels = None
depends_on = None

POINTS = sa.Numeric(5, 2)
VALEUR = sa.Numeric(18, 6)


def uuid_pk(nom: str) -> sa.Column:
    return sa.Column(
        nom,
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        nullable=False,
    )


def uuid(nom: str) -> sa.Column:
    return sa.Column(nom, postgresql.UUID(as_uuid=True), nullable=False)


def enum(nom: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=nom, create_type=False)


def maintenant(nom: str) -> sa.Column:
    return sa.Column(nom, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.execute("CREATE TYPE type_question AS ENUM ('QCM', 'NUMERIQUE', 'TEXTE_LIBRE')")
    op.execute("CREATE TYPE statut_tentative AS ENUM ('EN_COURS', 'TERMINEE')")

    op.create_table(
        "question",
        uuid_pk("id_question"),
        uuid("id_ressource"),
        sa.Column("ordre", sa.SmallInteger(), nullable=False),
        sa.Column("type_question", enum("type_question"), nullable=False),
        sa.Column("enonce", sa.Text(), nullable=False),
        sa.Column("options", postgresql.ARRAY(sa.Text()), nullable=True),
        sa.Column("bonnes_reponses", postgresql.ARRAY(sa.SmallInteger()), nullable=True),
        sa.Column("valeur_attendue", VALEUR, nullable=True),
        sa.Column("tolerance", VALEUR, nullable=True),
        sa.Column("reponse_modele", sa.Text(), nullable=True),
        sa.Column("explication", sa.Text(), nullable=True),
        sa.Column("points", POINTS, server_default=sa.text("1"), nullable=False),
        sa.CheckConstraint("ordre >= 1", name="ck_question_ordre_positif"),
        sa.CheckConstraint("length(btrim(enonce)) > 0", name="ck_question_enonce_non_vide"),
        sa.CheckConstraint("points > 0", name="ck_question_points_positifs"),
        sa.CheckConstraint(
            "type_question <> 'QCM' OR (cardinality(options) >= 2 "
            "AND cardinality(bonnes_reponses) >= 1)",
            name="ck_question_qcm_complet",
        ),
        sa.CheckConstraint(
            "type_question <> 'NUMERIQUE' OR (valeur_attendue IS NOT NULL "
            "AND tolerance IS NOT NULL AND tolerance >= 0)",
            name="ck_question_numerique_complet",
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_question_ressource",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_question", name="pk_question"),
        sa.UniqueConstraint(
            "id_ressource",
            "ordre",
            name="uq_question_ressource_ordre",
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    op.create_index("ix_question_id_ressource", "question", ["id_ressource"])

    op.create_table(
        "tentative_quiz",
        uuid_pk("id_tentative"),
        uuid("id_ressource"),
        uuid("id_apprenant"),
        sa.Column(
            "statut", enum("statut_tentative"), server_default="EN_COURS", nullable=False
        ),
        maintenant("date_debut"),
        sa.Column("date_fin", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score", POINTS, nullable=True),
        sa.Column("score_max", POINTS, nullable=False),
        sa.CheckConstraint(
            "(statut = 'TERMINEE') = (date_fin IS NOT NULL AND score IS NOT NULL)",
            name="ck_tentative_quiz_fin_complete",
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= score_max)", name="ck_tentative_quiz_score"
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_tentative_quiz_ressource",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_tentative_quiz_apprenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_tentative", name="pk_tentative_quiz"),
    )
    op.create_index("ix_tentative_quiz_id_ressource", "tentative_quiz", ["id_ressource"])
    op.create_index("ix_tentative_quiz_id_apprenant", "tentative_quiz", ["id_apprenant"])
    op.create_index(
        "uq_tentative_quiz_en_cours",
        "tentative_quiz",
        ["id_ressource", "id_apprenant"],
        unique=True,
        postgresql_where=sa.text("statut = 'EN_COURS'"),
    )

    op.create_table(
        "reponse_apprenant",
        uuid_pk("id_reponse"),
        uuid("id_tentative"),
        uuid("id_question"),
        sa.Column("choix", postgresql.ARRAY(sa.SmallInteger()), nullable=True),
        sa.Column("valeur_numerique", VALEUR, nullable=True),
        sa.Column("texte", sa.Text(), nullable=True),
        sa.Column("est_correcte", sa.Boolean(), nullable=True),
        sa.Column("points_obtenus", POINTS, nullable=True),
        maintenant("date_reponse"),
        sa.CheckConstraint(
            "num_nonnulls(choix, valeur_numerique, texte) = 1",
            name="ck_reponse_apprenant_une_seule_forme",
        ),
        sa.CheckConstraint(
            "points_obtenus IS NULL OR points_obtenus >= 0",
            name="ck_reponse_apprenant_points_positifs",
        ),
        sa.ForeignKeyConstraint(
            ["id_tentative"],
            ["tentative_quiz.id_tentative"],
            name="fk_reponse_apprenant_tentative",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_question"],
            ["question.id_question"],
            name="fk_reponse_apprenant_question",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_reponse", name="pk_reponse_apprenant"),
        sa.UniqueConstraint(
            "id_tentative", "id_question", name="uq_reponse_apprenant_tentative_question"
        ),
    )
    op.create_index("ix_reponse_apprenant_id_question", "reponse_apprenant", ["id_question"])

    op.alter_column("relecture", "id_version_document", nullable=True)


def downgrade() -> None:
    op.execute(
        "DELETE FROM relecture WHERE id_version_document IS NULL"
    )  # relectures de quiz : sans objet avant le Sprint 9
    op.alter_column("relecture", "id_version_document", nullable=False)
    op.drop_table("reponse_apprenant")
    op.drop_table("tentative_quiz")
    op.drop_table("question")
    op.execute("DROP TYPE statut_tentative")
    op.execute("DROP TYPE type_question")

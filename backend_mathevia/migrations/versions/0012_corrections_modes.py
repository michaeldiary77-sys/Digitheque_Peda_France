"""0012 — corrections détaillées, modes des tentatives, auto-évaluation (Sprint 10, ADR-19).

Révision : 0012_corrections_modes. Chaînée après 0011 (ADR-08).

1. ENUM `mode_quiz` et colonne `tentative_quiz.mode` (défaut ENTRAINEMENT : les
   tentatives du Sprint 9 n'avaient pas de mode et donnaient le score seul).
2. `reponse_apprenant.auto_evaluation` (texte libre, C61).
3. Table `correction` : correction détaillée en LaTeX d'une question (une au plus).

Noms identiques aux modèles (`app/models/quiz.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012_corrections_modes"
down_revision = "0011_quiz_tentatives"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE mode_quiz AS ENUM ('ENTRAINEMENT', 'EVALUATION')")
    op.add_column(
        "tentative_quiz",
        sa.Column(
            "mode",
            postgresql.ENUM(name="mode_quiz", create_type=False),
            server_default="ENTRAINEMENT",
            nullable=False,
        ),
    )
    op.add_column("reponse_apprenant", sa.Column("auto_evaluation", sa.Boolean(), nullable=True))
    op.create_check_constraint(
        "ck_reponse_apprenant_auto_evaluation_texte_libre",
        "reponse_apprenant",
        "auto_evaluation IS NULL OR texte IS NOT NULL",
    )

    op.create_table(
        "correction",
        sa.Column(
            "id_correction",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_question", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contenu_latex", sa.Text(), nullable=False),
        sa.Column("id_auteur", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "date_redaction",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id_validateur", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("date_validation", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "length(btrim(contenu_latex)) > 0", name="ck_correction_contenu_non_vide"
        ),
        sa.CheckConstraint(
            "char_length(contenu_latex) <= 10000", name="ck_correction_contenu_taille"
        ),
        sa.CheckConstraint(
            "(id_validateur IS NULL) OR (date_validation IS NOT NULL)",
            name="ck_correction_validation_datee",
        ),
        sa.ForeignKeyConstraint(
            ["id_question"],
            ["question.id_question"],
            name="fk_correction_question",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_correction_auteur",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["id_validateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_correction_validateur",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id_correction", name="pk_correction"),
        sa.UniqueConstraint("id_question", name="uq_correction_id_question"),
    )


def downgrade() -> None:
    op.drop_table("correction")
    op.drop_constraint(
        "ck_reponse_apprenant_auto_evaluation_texte_libre", "reponse_apprenant", type_="check"
    )
    op.drop_column("reponse_apprenant", "auto_evaluation")
    op.drop_column("tentative_quiz", "mode")
    op.execute("DROP TYPE mode_quiz")

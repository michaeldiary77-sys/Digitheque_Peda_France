"""0003 — session et jeton_reinitialisation (empreintes SHA-256).

Révision : 0003_session_jeton (P4, J5). Chaînée après 0002 (ADR-08).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_session_jeton"
down_revision = "0002_consentements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "session",
        sa.Column(
            "id_session",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("jeton_hash", sa.String(64), nullable=False),
        sa.Column(
            "date_ouverture", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("date_expiration", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_fermeture", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "date_expiration > date_ouverture", name="ck_session_expiration_apres_ouverture"
        ),
        sa.CheckConstraint(
            "date_fermeture IS NULL OR date_fermeture >= date_ouverture",
            name="ck_session_fermeture_apres_ouverture",
        ),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_session_utilisateur",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_session", name="pk_session"),
        sa.UniqueConstraint("jeton_hash", name="uq_session_jeton_hash"),
    )
    op.create_index("ix_session_id_utilisateur", "session", ["id_utilisateur"], unique=False)

    op.create_table(
        "jeton_reinitialisation",
        sa.Column(
            "id_jeton_reinitialisation",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("valeur_hash", sa.String(64), nullable=False),
        sa.Column("date_expiration", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utilise", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_jeton_reinitialisation_utilisateur",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_jeton_reinitialisation", name="pk_jeton_reinitialisation"),
        sa.UniqueConstraint("valeur_hash", name="uq_jeton_reinitialisation_valeur_hash"),
    )
    op.create_index(
        "ix_jeton_reinitialisation_id_utilisateur",
        "jeton_reinitialisation",
        ["id_utilisateur"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_jeton_reinitialisation_id_utilisateur", table_name="jeton_reinitialisation"
    )
    op.drop_table("jeton_reinitialisation")
    op.drop_index("ix_session_id_utilisateur", table_name="session")
    op.drop_table("session")

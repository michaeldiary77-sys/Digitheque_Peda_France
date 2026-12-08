"""0003 : session et jeton_reinitialisation (maillon 3)

Revision ID: 0003_session_jeton
Revises: 0002_consentements
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "0003_session_jeton"
down_revision = "0002_consentements"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "session",
        sa.Column("id_session", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("jeton_hash", sa.String(64), nullable=False),
        sa.Column("date_ouverture", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("date_expiration", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_fermeture", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id_session"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"],
                                ondelete="CASCADE"),
        sa.UniqueConstraint("jeton_hash"),
        sa.CheckConstraint("date_expiration > date_ouverture",
                           name="expiration_apres_ouverture"),
        sa.CheckConstraint("date_fermeture IS NULL OR date_fermeture >= date_ouverture",
                           name="fermeture_apres_ouverture"),
    )
    op.create_index("ix_session_id_utilisateur", "session", ["id_utilisateur"])

    op.create_table(
        "jeton_reinitialisation",
        sa.Column("id_jeton_reinitialisation", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("valeur_hash", sa.String(64), nullable=False),
        sa.Column("date_expiration", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utilise", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("id_jeton_reinitialisation"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"],
                                ondelete="CASCADE"),
        sa.UniqueConstraint("valeur_hash"),
    )
    op.create_index("ix_jeton_reinitialisation_id_utilisateur", "jeton_reinitialisation",
                    ["id_utilisateur"])


def downgrade():
    op.drop_index("ix_jeton_reinitialisation_id_utilisateur", table_name="jeton_reinitialisation")
    op.drop_table("jeton_reinitialisation")
    op.drop_index("ix_session_id_utilisateur", table_name="session")
    op.drop_table("session")

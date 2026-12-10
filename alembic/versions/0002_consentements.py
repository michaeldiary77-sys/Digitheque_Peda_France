"""0002 : consentement_rgpd, refus_consentement_rgpd, consentement_parental (maillon 2)

Revision ID: 0002_consentements
Revises: 0001_utilisateur
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "0002_consentements"
down_revision = "0001_utilisateur"
branch_labels = None
depends_on = None

STATUT_PARENTAL = pg.ENUM(
    "EN_ATTENTE", "CONFIRME", "REFUSE",
    name="statut_consentement_parental",
    create_type=False,
)


def upgrade():
    bind = op.get_bind()
    STATUT_PARENTAL.create(bind, checkfirst=True)

    op.create_table(
        "consentement_rgpd",
        sa.Column("id_consentement_rgpd", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.Boolean(), nullable=False),
        sa.Column("date_heure", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id_consentement_rgpd"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"],
                                ondelete="RESTRICT"),
        sa.CheckConstraint("decision", name="decision_vraie"),
    )
    op.create_index("ix_consentement_rgpd_id_utilisateur", "consentement_rgpd", ["id_utilisateur"])

    op.create_table(
        "refus_consentement_rgpd",
        sa.Column("id_refus_consentement_rgpd", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("date_heure", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id_refus_consentement_rgpd"),
    )

    op.create_table(
        "consentement_parental",
        sa.Column("id_consentement_parental", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("id_parent", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("email_parent", sa.Text(), nullable=False),
        sa.Column("statut", STATUT_PARENTAL, server_default="EN_ATTENTE", nullable=False),
        sa.Column("date_decision", sa.DateTime(timezone=True), nullable=True),
        sa.Column("moyen_verification", sa.Text(), server_default="EMAIL_LIEN", nullable=False),
        sa.PrimaryKeyConstraint("id_consentement_parental"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"],
                                ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["id_parent"], ["utilisateur.id_utilisateur"],
                                ondelete="RESTRICT"),
        sa.CheckConstraint("id_parent IS NULL OR id_parent <> id_utilisateur",
                           name="parent_different"),
        sa.CheckConstraint("email_parent = lower(email_parent)",
                           name="email_parent_minuscule"),
        sa.CheckConstraint("statut = 'EN_ATTENTE' OR date_decision IS NOT NULL",
                           name="date_si_decision"),
    )
    op.create_index("ix_consentement_parental_id_utilisateur", "consentement_parental", ["id_utilisateur"])
    op.create_index("ix_consentement_parental_id_parent", "consentement_parental", ["id_parent"])


def downgrade():
    op.drop_index("ix_consentement_parental_id_parent", table_name="consentement_parental")
    op.drop_index("ix_consentement_parental_id_utilisateur", table_name="consentement_parental")
    op.drop_table("consentement_parental")
    op.drop_table("refus_consentement_rgpd")
    op.drop_index("ix_consentement_rgpd_id_utilisateur", table_name="consentement_rgpd")
    op.drop_table("consentement_rgpd")
    bind = op.get_bind()
    STATUT_PARENTAL.drop(bind, checkfirst=True)

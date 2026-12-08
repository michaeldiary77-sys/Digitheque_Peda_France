"""0002 — consentement_rgpd, refus_consentement_rgpd, consentement_parental.

Révision : 0002_consentements (P3, J4). Chaînée après 0001 (ADR-08).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_consentements"
down_revision = "0001_utilisateur"
branch_labels = None
depends_on = None

STATUTS_PARENTAUX = ("EN_ATTENTE", "CONFIRME", "REFUSE")


def upgrade() -> None:
    op.execute(
        "CREATE TYPE statut_consentement_parental AS ENUM ("
        + ", ".join(f"'{v}'" for v in STATUTS_PARENTAUX)
        + ")"
    )

    op.create_table(
        "consentement_rgpd",
        sa.Column(
            "id_consentement_rgpd",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.Boolean(), nullable=False),
        sa.Column(
            "date_heure", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("decision", name="ck_consentement_rgpd_decision_vraie"),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_consentement_rgpd_utilisateur",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_consentement_rgpd", name="pk_consentement_rgpd"),
    )
    op.create_index(
        "ix_consentement_rgpd_id_utilisateur",
        "consentement_rgpd",
        ["id_utilisateur"],
        unique=False,
    )

    op.create_table(
        "refus_consentement_rgpd",
        sa.Column(
            "id_refus_consentement_rgpd",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "date_heure", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint(
            "id_refus_consentement_rgpd", name="pk_refus_consentement_rgpd"
        ),
    )

    op.create_table(
        "consentement_parental",
        sa.Column(
            "id_consentement_parental",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_parent", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("email_parent", sa.Text(), nullable=False),
        sa.Column(
            "statut",
            postgresql.ENUM(
                *STATUTS_PARENTAUX, name="statut_consentement_parental", create_type=False
            ),
            server_default="EN_ATTENTE",
            nullable=False,
        ),
        sa.Column("date_decision", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "moyen_verification", sa.Text(), server_default="EMAIL_LIEN", nullable=False
        ),
        sa.CheckConstraint(
            "id_parent IS NULL OR id_parent <> id_utilisateur",
            name="ck_consentement_parental_parent_different",
        ),
        sa.CheckConstraint(
            "email_parent = lower(email_parent)",
            name="ck_consentement_parental_email_minuscule",
        ),
        sa.CheckConstraint(
            "statut = 'EN_ATTENTE' OR date_decision IS NOT NULL",
            name="ck_consentement_parental_date_si_decision",
        ),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_consentement_parental_utilisateur",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_parent"],
            ["utilisateur.id_utilisateur"],
            name="fk_consentement_parental_parent",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_consentement_parental", name="pk_consentement_parental"),
    )
    op.create_index(
        "ix_consentement_parental_id_utilisateur",
        "consentement_parental",
        ["id_utilisateur"],
        unique=False,
    )
    op.create_index(
        "ix_consentement_parental_id_parent",
        "consentement_parental",
        ["id_parent"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_consentement_parental_id_parent", table_name="consentement_parental")
    op.drop_index("ix_consentement_parental_id_utilisateur", table_name="consentement_parental")
    op.drop_table("consentement_parental")
    op.drop_table("refus_consentement_rgpd")
    op.drop_index("ix_consentement_rgpd_id_utilisateur", table_name="consentement_rgpd")
    op.drop_table("consentement_rgpd")
    op.execute("DROP TYPE IF EXISTS statut_consentement_parental")

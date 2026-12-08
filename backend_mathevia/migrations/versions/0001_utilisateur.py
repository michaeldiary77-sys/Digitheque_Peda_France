"""0001 — table utilisateur, ENUM role/statut et 4 CHECK.

Révision : 0001_utilisateur (P1, J3). down_revision = None (premier maillon, ADR-08).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_utilisateur"
down_revision = None
branch_labels = None
depends_on = None

ROLES = (
    "APPRENANT",
    "PARENT",
    "ENSEIGNANT_FORMATEUR",
    "TUTEUR",
    "CONCEPTEUR",
    "RELECTEUR",
    "ADMINISTRATEUR",
    "ADMINISTRATEUR_ETABLISSEMENT",
)
STATUTS = ("EN_ATTENTE_ACTIVATION", "ACTIF", "SUSPENDU", "ABONNEMENT_SUSPENDU")


def upgrade() -> None:
    op.execute("CREATE TYPE role_utilisateur AS ENUM (" + ", ".join(f"'{v}'" for v in ROLES) + ")")
    op.execute(
        "CREATE TYPE statut_compte AS ENUM (" + ", ".join(f"'{v}'" for v in STATUTS) + ")"
    )

    op.create_table(
        "utilisateur",
        sa.Column(
            "id_utilisateur",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("mot_de_passe_hash", sa.Text(), nullable=False),
        sa.Column("nom", sa.Text(), nullable=False),
        sa.Column("prenom", sa.Text(), nullable=False),
        sa.Column(
            "role",
            postgresql.ENUM(*ROLES, name="role_utilisateur", create_type=False),
            nullable=False,
        ),
        sa.Column("date_naissance", sa.Date(), nullable=True),
        sa.Column(
            "statut_compte",
            postgresql.ENUM(*STATUTS, name="statut_compte", create_type=False),
            server_default="EN_ATTENTE_ACTIVATION",
            nullable=False,
        ),
        sa.Column(
            "date_creation",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("email = lower(email)", name="ck_utilisateur_email_minuscule"),
        sa.CheckConstraint("length(btrim(nom)) > 0", name="ck_utilisateur_nom_non_vide"),
        sa.CheckConstraint("length(btrim(prenom)) > 0", name="ck_utilisateur_prenom_non_vide"),
        sa.CheckConstraint(
            "date_naissance IS NULL OR role = 'APPRENANT'",
            name="ck_utilisateur_naissance_apprenant",
        ),
        sa.PrimaryKeyConstraint("id_utilisateur", name="pk_utilisateur"),
        sa.UniqueConstraint("email", name="uq_utilisateur_email"),
    )


def downgrade() -> None:
    op.drop_table("utilisateur")
    op.execute("DROP TYPE IF EXISTS statut_compte")
    op.execute("DROP TYPE IF EXISTS role_utilisateur")

"""0001 : types role_utilisateur et statut_compte, table utilisateur (brouillon, T-S1-08)

Revision ID: 0001_utilisateur
Revises:
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "0001_utilisateur"
down_revision = None
branch_labels = None
depends_on = None

ROLE = pg.ENUM(
    "APPRENANT", "PARENT", "ENSEIGNANT_FORMATEUR", "TUTEUR", "CONCEPTEUR", "RELECTEUR",
    "ADMINISTRATEUR", "ADMINISTRATEUR_ETABLISSEMENT", name="role_utilisateur", create_type=False,
)
STATUT = pg.ENUM(
    "EN_ATTENTE_ACTIVATION", "ACTIF", "SUSPENDU", "ABONNEMENT_SUSPENDU",
    name="statut_compte", create_type=False,
)


def upgrade():
    bind = op.get_bind()
    ROLE.create(bind, checkfirst=True)
    STATUT.create(bind, checkfirst=True)
    op.create_table(
        "utilisateur",
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True),
                  server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("mot_de_passe_hash", sa.Text(), nullable=False),
        sa.Column("nom", sa.String(100), nullable=False),
        sa.Column("prenom", sa.String(100), nullable=False),
        sa.Column("role", ROLE, nullable=False),
        sa.Column("date_naissance", sa.Date(), nullable=True),
        sa.Column("statut_compte", STATUT, server_default="EN_ATTENTE_ACTIVATION", nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id_utilisateur"),
        sa.UniqueConstraint("email"),
        sa.CheckConstraint("email = lower(email)", name="email_minuscule"),
        sa.CheckConstraint(
            "length(trim(nom)) > 0 AND length(trim(prenom)) > 0", name="nom_prenom_non_vides"
        ),
    )


def downgrade():
    op.drop_table("utilisateur")
    bind = op.get_bind()
    STATUT.drop(bind, checkfirst=True)
    ROLE.drop(bind, checkfirst=True)

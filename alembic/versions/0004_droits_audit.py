"""0004 : demande_droit_rgpd et evenement_audit (maillon 4)

Revision ID: 0004_droits_audit
Revises: 0003_session_jeton
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "0004_droits_audit"
down_revision = "0003_session_jeton"
branch_labels = None
depends_on = None

TYPES_DROIT = ("ACCES", "RECTIFICATION", "EFFACEMENT", "AUTRE_DROIT_RGPD")
STATUTS_DEMANDE = ("ENREGISTREE", "TRAITEE")
TYPES_EVENEMENT = (
    "MODIFICATION_COMPTE",
    "DROIT_RGPD",
    "OFFRE",
    "SOUSCRIPTION",
    "PAIEMENT",
    "ECHEC_PAIEMENT",
    "RESILIATION",
    "REMBOURSEMENT",
    "CONNEXION_ECHOUEE",
)


def _creer_type(nom: str, valeurs: tuple[str, ...]) -> None:
    op.execute("CREATE TYPE " + nom + " AS ENUM (" + ", ".join(f"'{v}'" for v in valeurs) + ")")


def upgrade() -> None:
    _creer_type("type_droit", TYPES_DROIT)
    _creer_type("statut_demande_rgpd", STATUTS_DEMANDE)
    _creer_type("type_evenement_audit", TYPES_EVENEMENT)

    op.create_table(
        "demande_droit_rgpd",
        sa.Column(
            "id_demande_droit_rgpd",
            pg.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("type_droit", pg.ENUM(*TYPES_DROIT, name="type_droit", create_type=False), nullable=False),
        sa.Column(
            "date_demande", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "statut",
            pg.ENUM(*STATUTS_DEMANDE, name="statut_demande_rgpd", create_type=False),
            server_default="ENREGISTREE",
            nullable=False,
        ),
        sa.Column("date_traitement", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id_demande_droit_rgpd"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "(statut <> 'TRAITEE' OR date_traitement IS NOT NULL) "
            "AND (date_traitement IS NULL OR date_traitement >= date_demande)",
            name="traitement_coherent",
        ),
    )
    op.create_index("ix_demande_droit_rgpd_id_utilisateur", "demande_droit_rgpd", ["id_utilisateur"])

    op.create_table(
        "evenement_audit",
        sa.Column(
            "id_evenement_audit",
            pg.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("id_utilisateur_auteur", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("date_heure", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "type_evenement",
            pg.ENUM(*TYPES_EVENEMENT, name="type_evenement_audit", create_type=False),
            nullable=False,
        ),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id_evenement_audit"),
        sa.ForeignKeyConstraint(["id_utilisateur"], ["utilisateur.id_utilisateur"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["id_utilisateur_auteur"], ["utilisateur.id_utilisateur"], ondelete="RESTRICT"
        ),
    )
    op.create_index("ix_evenement_audit_date_heure", "evenement_audit", ["date_heure"])
    op.create_index("ix_evenement_audit_id_utilisateur", "evenement_audit", ["id_utilisateur"])
    op.create_index("ix_evenement_audit_id_utilisateur_auteur", "evenement_audit", ["id_utilisateur_auteur"])
    op.create_index("ix_evenement_audit_action", "evenement_audit", ["action"])


def downgrade() -> None:
    op.drop_index("ix_evenement_audit_action", table_name="evenement_audit")
    op.drop_index("ix_evenement_audit_id_utilisateur_auteur", table_name="evenement_audit")
    op.drop_index("ix_evenement_audit_id_utilisateur", table_name="evenement_audit")
    op.drop_index("ix_evenement_audit_date_heure", table_name="evenement_audit")
    op.drop_table("evenement_audit")
    op.drop_index("ix_demande_droit_rgpd_id_utilisateur", table_name="demande_droit_rgpd")
    op.drop_table("demande_droit_rgpd")
    op.execute("DROP TYPE IF EXISTS type_evenement_audit")
    op.execute("DROP TYPE IF EXISTS statut_demande_rgpd")
    op.execute("DROP TYPE IF EXISTS type_droit")

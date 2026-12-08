"""0004 — demande_droit_rgpd et evenement_audit (auteur nullable, 9 valeurs).

Révision : 0004_droits_audit (P2, J6). Chaînée après 0003 (ADR-08). Une seule tête Alembic.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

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
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "type_droit",
            postgresql.ENUM(*TYPES_DROIT, name="type_droit", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "date_demande", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "statut",
            postgresql.ENUM(
                *STATUTS_DEMANDE, name="statut_demande_rgpd", create_type=False
            ),
            server_default="ENREGISTREE",
            nullable=False,
        ),
        sa.Column("date_traitement", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(statut <> 'TRAITEE' OR date_traitement IS NOT NULL) "
            "AND (date_traitement IS NULL OR date_traitement >= date_demande)",
            name="ck_demande_droit_rgpd_traitement",
        ),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_demande_droit_rgpd_utilisateur",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_demande_droit_rgpd", name="pk_demande_droit_rgpd"),
    )
    op.create_index(
        "ix_demande_droit_rgpd_id_utilisateur",
        "demande_droit_rgpd",
        ["id_utilisateur"],
        unique=False,
    )

    op.create_table(
        "evenement_audit",
        sa.Column(
            "id_evenement_audit",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("id_utilisateur_auteur", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "date_heure", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "type_evenement",
            postgresql.ENUM(*TYPES_EVENEMENT, name="type_evenement_audit", create_type=False),
            nullable=False,
        ),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["id_utilisateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_evenement_audit_utilisateur",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_utilisateur_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_evenement_audit_auteur",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_evenement_audit", name="pk_evenement_audit"),
    )
    for colonne in ("date_heure", "id_utilisateur", "id_utilisateur_auteur", "action"):
        op.create_index(
            f"ix_evenement_audit_{colonne}", "evenement_audit", [colonne], unique=False
        )


def downgrade() -> None:
    for colonne in ("action", "id_utilisateur_auteur", "id_utilisateur", "date_heure"):
        op.drop_index(f"ix_evenement_audit_{colonne}", table_name="evenement_audit")
    op.drop_table("evenement_audit")
    op.drop_index(
        "ix_demande_droit_rgpd_id_utilisateur", table_name="demande_droit_rgpd"
    )
    op.drop_table("demande_droit_rgpd")
    op.execute("DROP TYPE IF EXISTS type_evenement_audit")
    op.execute("DROP TYPE IF EXISTS statut_demande_rgpd")
    op.execute("DROP TYPE IF EXISTS type_droit")

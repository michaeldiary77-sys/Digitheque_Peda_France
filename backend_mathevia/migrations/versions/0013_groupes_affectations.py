"""0013 — groupes, appartenances et affectations (Sprint 11, US-S11-02, ADR-20).

Révision : 0013_groupes_affectations. Chaînée après 0012 (ADR-08).

1. `groupe` : classe ou cohorte gérée par un enseignant ou formateur (H10).
2. `appartenance_groupe` : apprenants du groupe (clé primaire composée).
3. `affectation` : quiz ou exercice donné à un groupe, échéance facultative (H11).

Noms identiques aux modèles (`app/models/groupe.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013_groupes_affectations"
down_revision = "0012_corrections_modes"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
MAINTENANT = sa.func.now()


def upgrade() -> None:
    op.create_table(
        "groupe",
        sa.Column("id_groupe", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_enseignant", UUID, nullable=False),
        sa.Column("nom", sa.Text(), nullable=False),
        sa.Column(
            "niveau", postgresql.ENUM(name="niveau_scolaire", create_type=False), nullable=True
        ),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), server_default=MAINTENANT, nullable=False
        ),
        sa.CheckConstraint("length(btrim(nom)) > 0", name="ck_groupe_nom_non_vide"),
        sa.CheckConstraint("char_length(nom) <= 120", name="ck_groupe_nom_taille"),
        sa.ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_groupe_enseignant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["niveau"], ["niveau.code"], name="fk_groupe_niveau", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id_groupe", name="pk_groupe"),
        sa.UniqueConstraint("id_enseignant", "nom", name="uq_groupe_enseignant_nom"),
    )
    op.create_index("ix_groupe_id_enseignant", "groupe", ["id_enseignant"])

    op.create_table(
        "appartenance_groupe",
        sa.Column("id_groupe", UUID, nullable=False),
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column(
            "date_ajout", sa.DateTime(timezone=True), server_default=MAINTENANT, nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["id_groupe"],
            ["groupe.id_groupe"],
            name="fk_appartenance_groupe_groupe",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_appartenance_groupe_apprenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_groupe", "id_apprenant", name="pk_appartenance_groupe"),
    )
    op.create_index(
        "ix_appartenance_groupe_id_apprenant", "appartenance_groupe", ["id_apprenant"]
    )

    op.create_table(
        "affectation",
        sa.Column(
            "id_affectation", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("id_groupe", UUID, nullable=False),
        sa.Column("id_ressource", UUID, nullable=False),
        sa.Column("consigne", sa.Text(), nullable=True),
        sa.Column(
            "date_affectation",
            sa.DateTime(timezone=True),
            server_default=MAINTENANT,
            nullable=False,
        ),
        sa.Column("date_echeance", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "date_echeance IS NULL OR date_echeance > date_affectation",
            name="ck_affectation_echeance_future",
        ),
        sa.CheckConstraint(
            "consigne IS NULL OR char_length(consigne) <= 2000",
            name="ck_affectation_consigne_taille",
        ),
        sa.ForeignKeyConstraint(
            ["id_groupe"], ["groupe.id_groupe"], name="fk_affectation_groupe", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_affectation_ressource",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_affectation", name="pk_affectation"),
        sa.UniqueConstraint("id_groupe", "id_ressource", name="uq_affectation_groupe_ressource"),
    )
    op.create_index("ix_affectation_id_groupe", "affectation", ["id_groupe"])
    op.create_index("ix_affectation_id_ressource", "affectation", ["id_ressource"])


def downgrade() -> None:
    op.drop_table("affectation")
    op.drop_table("appartenance_groupe")
    op.drop_table("groupe")

"""0021 — équipe d'un établissement : enseignants invités, avec leur accord (ET-01).

Révision : 0021_equipe_etablissement. Chaînée après 0020 (ADR-08).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0021_equipe_etablissement"
down_revision = "0020_copies_photo"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)


def date(nom: str) -> sa.Column:
    return sa.Column(nom, sa.DateTime(timezone=True), nullable=True)


def upgrade() -> None:
    op.create_table(
        "membre_etablissement",
        sa.Column("id_membre", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_etablissement", UUID, nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("id_enseignant", UUID, nullable=True),
        sa.Column(
            "date_envoi",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        date("date_acceptation"),
        date("date_refus"),
        date("date_retrait"),
        sa.CheckConstraint("email = lower(email)", name="ck_membre_etablissement_email_minuscule"),
        sa.CheckConstraint(
            "date_acceptation IS NULL OR id_enseignant IS NOT NULL",
            name="ck_membre_etablissement_acceptation_signee",
        ),
        sa.ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_membre_etablissement_etablissement",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_enseignant"],
            ["utilisateur.id_utilisateur"],
            name="fk_membre_etablissement_enseignant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_membre", name="pk_membre_etablissement"),
        sa.UniqueConstraint(
            "id_etablissement", "email", name="uq_membre_etablissement_etablissement_email"
        ),
    )
    op.create_index("ix_membre_etablissement_email", "membre_etablissement", ["email"])
    op.create_index(
        "ix_membre_etablissement_id_enseignant", "membre_etablissement", ["id_enseignant"]
    )


def downgrade() -> None:
    op.drop_table("membre_etablissement")

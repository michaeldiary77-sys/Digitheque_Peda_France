"""0018 — vérification de l'adresse e-mail par code avant l'inscription.

Révision : 0018_verification_email. Chaînée après 0017 (ADR-08).

Table `verification_email` : empreinte du code à 6 chiffres (15 min, 5 essais), puis
empreinte du jeton à usage unique qui autorise l'inscription avec cette adresse.
Noms identiques au modèle (`app/models/verification_email.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0018_verification_email"
down_revision = "0017_remboursements_places"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "verification_email",
        sa.Column(
            "id_verification_email",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.func.gen_random_uuid(),
        ),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("date_expiration", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tentatives", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("jeton_hash", sa.String(64), unique=True),
        sa.Column("date_expiration_jeton", sa.DateTime(timezone=True)),
        sa.Column("utilise", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("tentatives >= 0", name="ck_verification_email_tentatives"),
    )
    op.create_index("ix_verification_email_email", "verification_email", ["email"])


def downgrade() -> None:
    op.drop_index("ix_verification_email_email", table_name="verification_email")
    op.drop_table("verification_email")

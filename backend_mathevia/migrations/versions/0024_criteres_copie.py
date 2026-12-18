"""0024 — correction d'une copie par critère : raisonnement, rédaction, calculs (DG-02, ADR-34).

Révision : 0024_criteres_copie. Chaînée après 0023 (ADR-08). Trois colonnes facultatives dans
`copie` ; une copie corrigée porte au moins une note, un commentaire ou une appréciation.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0024_criteres_copie"
down_revision = "0023_battles"
branch_labels = None
depends_on = None

CRITERES = ("raisonnement", "redaction", "calculs")
CONTRAINTE = "ck_copie_correction_complete"
# Nom réel posé par 0019 : la convention de nommage y a doublé le préfixe.
ANCIENNE = "ck_copie_ck_copie_correction_complete"


def upgrade() -> None:
    op.execute("CREATE TYPE appreciation_copie AS ENUM ('A_REVOIR', 'ASSEZ_BIEN', 'BIEN')")
    for critere in CRITERES:
        op.add_column(
            "copie",
            sa.Column(
                critere,
                postgresql.ENUM(name="appreciation_copie", create_type=False),
                nullable=True,
            ),
        )
    op.drop_constraint(op.f(ANCIENNE), "copie", type_="check")
    op.create_check_constraint(
        op.f(CONTRAINTE),
        "copie",
        "(date_correction IS NOT NULL) = "
        "(num_nonnulls(note, commentaire, raisonnement, redaction, calculs) > 0)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f(CONTRAINTE), "copie", type_="check")
    # Une copie appréciée sans note ni commentaire reste une copie corrigée.
    op.execute(
        "UPDATE copie SET commentaire = 'Copie corrigée.' "
        "WHERE date_correction IS NOT NULL AND num_nonnulls(note, commentaire) = 0"
    )
    op.create_check_constraint(
        op.f(ANCIENNE),
        "copie",
        "(date_correction IS NOT NULL) = (note IS NOT NULL OR commentaire IS NOT NULL)",
    )
    for critere in reversed(CRITERES):
        op.drop_column("copie", critere)
    op.execute("DROP TYPE appreciation_copie")

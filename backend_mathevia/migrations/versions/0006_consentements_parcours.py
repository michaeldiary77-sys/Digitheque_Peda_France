"""0006 — parcours des consentements (Sprint 4, ADR-13).

Révision : 0006_consentements_parcours. Chaînée après 0005 (ADR-08).

1. `consentement_rgpd` devient l'historique des décisions : acceptation (`decision = vrai`)
   et retrait (`decision = faux`). Le CHECK `ck_consentement_rgpd_decision_vraie` (Q-08,
   « proposé ») est supprimé. Le refus avant inscription reste anonyme (H27).
2. `consentement_parental` reçoit l'empreinte du lien envoyé au parent (`jeton_hash`,
   SHA-256, ADR-05) et la date de la demande (`date_demande`) qui fixe l'expiration du lien
   (7 jours, Q-26, calculée par l'application).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_consentements_parcours"
down_revision = "0005_profils"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_consentement_rgpd_decision_vraie", "consentement_rgpd", type_="check")

    op.add_column("consentement_parental", sa.Column("jeton_hash", sa.String(64), nullable=True))
    op.add_column(
        "consentement_parental",
        sa.Column(
            "date_demande",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_unique_constraint(
        "uq_consentement_parental_jeton_hash", "consentement_parental", ["jeton_hash"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_consentement_parental_jeton_hash", "consentement_parental", type_="unique")
    op.drop_column("consentement_parental", "date_demande")
    op.drop_column("consentement_parental", "jeton_hash")
    # Les retraits (decision = faux) empêcheraient de remettre le CHECK : ils sont supprimés.
    op.execute("DELETE FROM consentement_rgpd WHERE NOT decision")
    op.create_check_constraint(
        "ck_consentement_rgpd_decision_vraie", "consentement_rgpd", "decision"
    )

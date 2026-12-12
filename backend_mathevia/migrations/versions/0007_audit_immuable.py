"""0007 — journal d'audit non modifiable (Sprint 5, H16, ADR-14).

Révision : 0007_audit_immuable. Chaînée après 0006 (ADR-08).

Un déclencheur refuse tout UPDATE et tout DELETE sur `evenement_audit`, même hors de
l'API : on ne peut qu'ajouter des événements. La durée de conservation (H16) reste à
décider ; une purge passera par une migration ou une fonction de maintenance dédiée.
"""

from __future__ import annotations

from alembic import op

revision = "0007_audit_immuable"
down_revision = "0006_consentements_parcours"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION interdire_modification_audit() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Le journal d''audit ne peut pas être modifié (H16)'
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER tr_evenement_audit_immuable "
        "BEFORE UPDATE OR DELETE ON evenement_audit "
        "FOR EACH ROW EXECUTE FUNCTION interdire_modification_audit()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER tr_evenement_audit_immuable ON evenement_audit")
    op.execute("DROP FUNCTION interdire_modification_audit()")

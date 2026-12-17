"""0020 — copies manuscrites : pages photographiées d'une copie (EV-03, IA-07, EN-05).

Révision : 0020_copies_photo. Chaînée après 0019 (ADR-08).

Une copie peut n'avoir que des photos : `copie.texte` peut donc être vide, et c'est
l'application qui refuse une copie sans texte ni page. Au retour arrière, ces copies reçoivent
un texte qui signale la perte des photos.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0020_copies_photo"
down_revision = "0019_espace_enseignant"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "page_copie",
        sa.Column("id_page", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("id_affectation", UUID, nullable=False),
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column("image", sa.LargeBinary(), nullable=False),
        sa.Column(
            "date_ajout",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("octet_length(image) > 0", name="ck_page_copie_image_non_vide"),
        sa.ForeignKeyConstraint(
            ["id_affectation"],
            ["affectation.id_affectation"],
            name="fk_page_copie_affectation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_page_copie_apprenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_page", name="pk_page_copie"),
    )
    op.create_index(
        "ix_page_copie_affectation_apprenant", "page_copie", ["id_affectation", "id_apprenant"]
    )
    op.create_index("ix_page_copie_id_apprenant", "page_copie", ["id_apprenant"])
    op.drop_constraint("ck_copie_texte_non_vide", "copie", type_="check")


def downgrade() -> None:
    op.execute("UPDATE copie SET texte = '(copie en photo)' WHERE length(btrim(texte)) = 0")
    op.create_check_constraint("ck_copie_texte_non_vide", "copie", "length(btrim(texte)) > 0")
    op.drop_table("page_copie")

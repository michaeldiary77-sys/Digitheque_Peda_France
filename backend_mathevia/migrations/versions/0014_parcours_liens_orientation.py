"""0014 — parcours ordonnés, liens vérifiés, orientations (Sprint 12, US-S12-02, ADR-21).

Révision : 0014_parcours_liens_orientation. Chaînée après 0013 (ADR-08).

1. ENUM `statut_lien` et `moyen_verification_lien` ; colonnes `statut`,
   `moyen_verification` et `date_verification` sur `lien_parent_enfant` et
   `rattachement_tuteur_apprenant`. Les liens existants, déclarés au Sprint 2 sans
   vérification, passent EN_ATTENTE : aucun accès sans vérification (T-S12-05).
2. Tables `parcours` et `element_parcours` (ordre unique, différé).
3. `affectation` cible une ressource **ou** un parcours (`ck_affectation_une_cible`).
4. Table `orientation` (conseils d'un tuteur).

Noms identiques aux modèles (`app/models/profil.py`, `parcours.py`, `groupe.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014_parcours_liens_orientation"
down_revision = "0013_groupes_affectations"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
MAINTENANT = sa.func.now()
LIENS = ("lien_parent_enfant", "rattachement_tuteur_apprenant")
VERIFICATION = (
    "(statut = 'VERIFIE') = (date_verification IS NOT NULL AND moyen_verification IS NOT NULL)"
)


def nouvel_uuid(nom: str) -> sa.Column:
    return sa.Column(nom, UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


def upgrade() -> None:
    op.execute("CREATE TYPE statut_lien AS ENUM ('EN_ATTENTE', 'VERIFIE')")
    op.execute(
        "CREATE TYPE moyen_verification_lien AS ENUM "
        "('ACCORD_PARENTAL', 'CONFIRMATION_APPRENANT', 'CONFIRMATION_PARENT')"
    )
    for table in LIENS:
        op.add_column(
            table,
            sa.Column(
                "statut",
                postgresql.ENUM(name="statut_lien", create_type=False),
                server_default="EN_ATTENTE",
                nullable=False,
            ),
        )
        op.add_column(
            table,
            sa.Column(
                "moyen_verification",
                postgresql.ENUM(name="moyen_verification_lien", create_type=False),
                nullable=True,
            ),
        )
        op.add_column(
            table, sa.Column("date_verification", sa.DateTime(timezone=True), nullable=True)
        )
        op.create_check_constraint(f"ck_{table}_verification_complete", table, VERIFICATION)

    op.create_table(
        "parcours",
        nouvel_uuid("id_parcours"),
        sa.Column("id_auteur", UUID, nullable=False),
        sa.Column("titre", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), server_default=MAINTENANT, nullable=False
        ),
        sa.CheckConstraint("length(btrim(titre)) > 0", name="ck_parcours_titre_non_vide"),
        sa.CheckConstraint("char_length(titre) <= 200", name="ck_parcours_titre_taille"),
        sa.CheckConstraint(
            "description IS NULL OR char_length(description) <= 2000",
            name="ck_parcours_description_taille",
        ),
        sa.ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_parcours_auteur",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_parcours", name="pk_parcours"),
        sa.UniqueConstraint("id_auteur", "titre", name="uq_parcours_auteur_titre"),
    )
    op.create_index("ix_parcours_id_auteur", "parcours", ["id_auteur"])

    op.create_table(
        "element_parcours",
        nouvel_uuid("id_element"),
        sa.Column("id_parcours", UUID, nullable=False),
        sa.Column("id_ressource", UUID, nullable=False),
        sa.Column("ordre", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("ordre >= 1", name="ck_element_parcours_ordre_positif"),
        sa.ForeignKeyConstraint(
            ["id_parcours"],
            ["parcours.id_parcours"],
            name="fk_element_parcours_parcours",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_element_parcours_ressource",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_element", name="pk_element_parcours"),
        sa.UniqueConstraint(
            "id_parcours",
            "ordre",
            name="uq_element_parcours_parcours_ordre",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.UniqueConstraint(
            "id_parcours", "id_ressource", name="uq_element_parcours_parcours_ressource"
        ),
    )
    op.create_index("ix_element_parcours_id_parcours", "element_parcours", ["id_parcours"])
    op.create_index("ix_element_parcours_id_ressource", "element_parcours", ["id_ressource"])

    op.alter_column("affectation", "id_ressource", nullable=True)
    op.add_column("affectation", sa.Column("id_parcours", UUID, nullable=True))
    op.create_foreign_key(
        "fk_affectation_parcours",
        "affectation",
        "parcours",
        ["id_parcours"],
        ["id_parcours"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_affectation_une_cible", "affectation", "num_nonnulls(id_ressource, id_parcours) = 1"
    )
    op.create_unique_constraint(
        "uq_affectation_groupe_parcours", "affectation", ["id_groupe", "id_parcours"]
    )
    op.create_index("ix_affectation_id_parcours", "affectation", ["id_parcours"])

    op.create_table(
        "orientation",
        nouvel_uuid("id_orientation"),
        sa.Column("id_tuteur", UUID, nullable=False),
        sa.Column("id_apprenant", UUID, nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("id_ressource", UUID, nullable=True),
        sa.Column(
            "date_orientation",
            sa.DateTime(timezone=True),
            server_default=MAINTENANT,
            nullable=False,
        ),
        sa.Column("date_lecture", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("length(btrim(message)) > 0", name="ck_orientation_message_non_vide"),
        sa.CheckConstraint("char_length(message) <= 1000", name="ck_orientation_message_taille"),
        sa.CheckConstraint("id_tuteur <> id_apprenant", name="ck_orientation_tuteur_different"),
        sa.ForeignKeyConstraint(
            ["id_tuteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_orientation_tuteur",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["utilisateur.id_utilisateur"],
            name="fk_orientation_apprenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_orientation_ressource",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id_orientation", name="pk_orientation"),
    )
    op.create_index("ix_orientation_id_tuteur", "orientation", ["id_tuteur"])
    op.create_index("ix_orientation_id_apprenant", "orientation", ["id_apprenant"])


def downgrade() -> None:
    op.drop_table("orientation")
    op.execute("DELETE FROM affectation WHERE id_parcours IS NOT NULL")
    op.drop_index("ix_affectation_id_parcours", table_name="affectation")
    op.drop_constraint("uq_affectation_groupe_parcours", "affectation", type_="unique")
    op.drop_constraint("ck_affectation_une_cible", "affectation", type_="check")
    op.drop_constraint("fk_affectation_parcours", "affectation", type_="foreignkey")
    op.drop_column("affectation", "id_parcours")
    op.alter_column("affectation", "id_ressource", nullable=False)
    op.drop_table("element_parcours")
    op.drop_table("parcours")
    for table in LIENS:
        op.drop_constraint(f"ck_{table}_verification_complete", table, type_="check")
        op.drop_column(table, "date_verification")
        op.drop_column(table, "moyen_verification")
        op.drop_column(table, "statut")
    op.execute("DROP TYPE moyen_verification_lien")
    op.execute("DROP TYPE statut_lien")

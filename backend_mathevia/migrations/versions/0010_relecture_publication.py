"""0010 — relecture, droits d'auteur et publication (Sprint 8, US-S8-02, ADR-17).

Révision : 0010_relecture_publication. Chaînée après 0009 (ADR-08).

1. `statut_ressource` suit le cycle C31 : ajout de `COMPILE`, `EN_RELECTURE` renommé
   `EN_ATTENTE_RELECTURE` (aucune ligne n'avait ce statut : rien n'y menait avant S8).
2. `ressource.indexable` : marqueur posé à la publication (ressources publiques).
3. Tables `relecture` (ENUM `decision_relecture`) et `droits_auteur` (ENUM `nature_droits`).
4. `type_evenement_audit` reçoit `CONTENU`. Le retour arrière laisse cette valeur : le
   journal est non modifiable (0007), on ne peut pas réécrire les événements qui l'utilisent.

Noms identiques aux modèles (`app/models/relecture.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010_relecture_publication"
down_revision = "0009_versions_compilation"
branch_labels = None
depends_on = None

STATUTS_S6 = ("BROUILLON", "EN_RELECTURE", "VALIDE", "REFUSE", "PUBLIE")
CHECK_PUBLICATION = "statut <> 'PUBLIE' OR date_publication IS NOT NULL"


def uuid(nom: str, nullable: bool = False) -> sa.Column:
    return sa.Column(nom, postgresql.UUID(as_uuid=True), nullable=nullable)


def enum(nom: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=nom, create_type=False)


def upgrade() -> None:
    op.execute("ALTER TYPE statut_ressource RENAME VALUE 'EN_RELECTURE' TO 'EN_ATTENTE_RELECTURE'")
    op.execute("ALTER TYPE statut_ressource ADD VALUE IF NOT EXISTS 'COMPILE' AFTER 'BROUILLON'")
    op.execute("ALTER TYPE type_evenement_audit ADD VALUE IF NOT EXISTS 'CONTENU'")

    op.add_column(
        "ressource",
        sa.Column("indexable", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.execute(
        "UPDATE ressource SET indexable = true WHERE statut = 'PUBLIE' AND acces = 'PUBLIC'"
    )

    op.execute("CREATE TYPE decision_relecture AS ENUM ('VALIDE', 'REFUSE')")
    op.execute(
        "CREATE TYPE nature_droits AS ENUM "
        "('CREATION_ORIGINALE', 'CESSION_DROITS', 'LICENCE_LIBRE')"
    )

    op.create_table(
        "relecture",
        sa.Column(
            "id_relecture",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        uuid("id_ressource"),
        uuid("id_version_document"),
        sa.Column(
            "date_soumission",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        uuid("id_relecteur", nullable=True),
        sa.Column("decision", enum("decision_relecture"), nullable=True),
        sa.Column("motif", sa.Text(), nullable=True),
        sa.Column("date_decision", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(decision IS NULL) = (id_relecteur IS NULL) "
            "AND (decision IS NULL) = (date_decision IS NULL)",
            name="ck_relecture_decision_complete",
        ),
        sa.CheckConstraint(
            "decision IS DISTINCT FROM 'REFUSE' OR coalesce(length(btrim(motif)), 0) >= 10",
            name="ck_relecture_motif_si_refus",
        ),
        sa.CheckConstraint(
            "motif IS NULL OR char_length(motif) <= 2000", name="ck_relecture_motif_taille"
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_relecture_ressource",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_version_document"],
            ["version_document.id_version_document"],
            name="fk_relecture_version_document",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_relecteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_relecture_relecteur",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id_relecture", name="pk_relecture"),
    )
    op.create_index("ix_relecture_id_ressource", "relecture", ["id_ressource"])
    op.create_index("ix_relecture_id_relecteur", "relecture", ["id_relecteur"])
    op.create_index(
        "uq_relecture_en_attente",
        "relecture",
        ["id_ressource"],
        unique=True,
        postgresql_where=sa.text("decision IS NULL"),
    )

    op.create_table(
        "droits_auteur",
        uuid("id_ressource"),
        sa.Column("nature", enum("nature_droits"), nullable=False),
        sa.Column("titulaire", sa.Text(), nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.Column("justificatif", sa.Text(), nullable=True),
        uuid("id_administrateur", nullable=True),
        sa.Column(
            "date_verification",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("length(btrim(titulaire)) > 0", name="ck_droits_auteur_titulaire_non_vide"),
        sa.CheckConstraint("length(btrim(licence)) > 0", name="ck_droits_auteur_licence_non_vide"),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_droits_auteur_ressource",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_administrateur"],
            ["utilisateur.id_utilisateur"],
            name="fk_droits_auteur_administrateur",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id_ressource", name="pk_droits_auteur"),
    )
    op.create_index("ix_droits_auteur_id_administrateur", "droits_auteur", ["id_administrateur"])


def downgrade() -> None:
    op.drop_table("droits_auteur")
    op.drop_table("relecture")
    op.execute("DROP TYPE nature_droits")
    op.execute("DROP TYPE decision_relecture")
    op.drop_column("ressource", "indexable")

    # Un ENUM ne perd pas de valeur : on recrée `statut_ressource` dans son état du S6.
    op.execute("UPDATE ressource SET statut = 'BROUILLON' WHERE statut = 'COMPILE'")
    op.drop_constraint("ck_ressource_publication_datee", "ressource", type_="check")
    op.execute("ALTER TABLE ressource ALTER COLUMN statut DROP DEFAULT")
    op.execute("ALTER TYPE statut_ressource RENAME TO statut_ressource_s8")
    op.execute(
        "CREATE TYPE statut_ressource AS ENUM (" + ", ".join(f"'{v}'" for v in STATUTS_S6) + ")"
    )
    op.execute(
        "ALTER TABLE ressource ALTER COLUMN statut TYPE statut_ressource USING "
        "(CASE statut::text WHEN 'EN_ATTENTE_RELECTURE' THEN 'EN_RELECTURE' "
        "ELSE statut::text END)::statut_ressource"
    )
    op.execute("ALTER TABLE ressource ALTER COLUMN statut SET DEFAULT 'BROUILLON'")
    op.execute("DROP TYPE statut_ressource_s8")
    op.create_check_constraint("ck_ressource_publication_datee", "ressource", CHECK_PUBLICATION)

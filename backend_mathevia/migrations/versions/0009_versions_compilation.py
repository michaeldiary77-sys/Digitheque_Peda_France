"""0009 — versions LaTeX et compilations (Sprint 7, US-S7-02, ADR-16).

Révision : 0009_versions_compilation. Chaînée après 0008 (ADR-08).

1. `ressource.id_auteur` : concepteur propriétaire du brouillon (NULL pour le catalogue
   de départ ; SET NULL si le compte est supprimé, la ressource reste).
2. `version_document` : une ligne par enregistrement du brouillon, numérotée 1, 2, …
3. `compilation` : résultat de chaque compilation (PDF ou erreurs), ENUM
   `statut_compilation`.

L'alignement au référentiel réutilise `ressource.id_niveau` et `ressource_notion` (S6) :
aucune table `alignement_referentiel` séparée (ADR-16). Noms identiques aux modèles
(`app/models/document.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_versions_compilation"
down_revision = "0008_referentiel_ressources"
branch_labels = None
depends_on = None

PDF_MAX_OCTETS = 20 * 1024 * 1024


def uuid_pk(nom: str) -> sa.Column:
    return sa.Column(
        nom,
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        nullable=False,
    )


def uuid(nom: str, nullable: bool = False) -> sa.Column:
    return sa.Column(nom, postgresql.UUID(as_uuid=True), nullable=nullable)


def upgrade() -> None:
    op.add_column("ressource", uuid("id_auteur", nullable=True))
    op.create_foreign_key(
        "fk_ressource_auteur",
        "ressource",
        "utilisateur",
        ["id_auteur"],
        ["id_utilisateur"],
        ondelete="SET NULL",
    )
    op.create_index("ix_ressource_id_auteur", "ressource", ["id_auteur"], unique=False)

    op.execute("CREATE TYPE statut_compilation AS ENUM ('COMPILE', 'ERREUR')")

    op.create_table(
        "version_document",
        uuid_pk("id_version_document"),
        uuid("id_ressource"),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("contenu_latex", sa.Text(), nullable=False),
        sa.Column("commentaire", sa.Text(), nullable=True),
        uuid("id_auteur"),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("numero >= 1", name="ck_version_document_numero_positif"),
        sa.CheckConstraint(
            "char_length(contenu_latex) <= 1000000", name="ck_version_document_contenu_taille"
        ),
        sa.ForeignKeyConstraint(
            ["id_ressource"],
            ["ressource.id_ressource"],
            name="fk_version_document_ressource",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_auteur"],
            ["utilisateur.id_utilisateur"],
            name="fk_version_document_auteur",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_version_document", name="pk_version_document"),
        sa.UniqueConstraint(
            "id_ressource", "numero", name="uq_version_document_ressource_numero"
        ),
    )
    for colonne in ("id_ressource", "id_auteur"):
        op.create_index(f"ix_version_document_{colonne}", "version_document", [colonne])

    op.create_table(
        "compilation",
        uuid_pk("id_compilation"),
        uuid("id_version_document"),
        sa.Column(
            "statut", postgresql.ENUM(name="statut_compilation", create_type=False), nullable=False
        ),
        sa.Column(
            "date_compilation",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("duree_ms", sa.Integer(), nullable=False),
        sa.Column("pdf", sa.LargeBinary(), nullable=True),
        sa.Column("erreurs", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("journal", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "statut <> 'COMPILE' OR pdf IS NOT NULL", name="ck_compilation_pdf_si_compile"
        ),
        sa.CheckConstraint(
            "statut <> 'ERREUR' OR cardinality(erreurs) >= 1",
            name="ck_compilation_erreurs_si_erreur",
        ),
        sa.CheckConstraint(
            f"pdf IS NULL OR octet_length(pdf) <= {PDF_MAX_OCTETS}", name="ck_compilation_pdf_taille"
        ),
        sa.CheckConstraint("duree_ms >= 0", name="ck_compilation_duree_positive"),
        sa.ForeignKeyConstraint(
            ["id_version_document"],
            ["version_document.id_version_document"],
            name="fk_compilation_version_document",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id_compilation", name="pk_compilation"),
    )
    op.create_index("ix_compilation_id_version_document", "compilation", ["id_version_document"])


def downgrade() -> None:
    op.drop_table("compilation")
    op.drop_table("version_document")
    op.execute("DROP TYPE statut_compilation")
    op.drop_index("ix_ressource_id_auteur", table_name="ressource")
    op.drop_constraint("fk_ressource_auteur", "ressource", type_="foreignkey")
    op.drop_column("ressource", "id_auteur")

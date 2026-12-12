"""0015 — offres, CGV, acceptations, abonnements et places (Sprint 13, US-S13-02, ADR-22).

Révision : 0015_offres_abonnements. Chaînée après 0014 (ADR-08).

ENUM `type_titulaire`, `periodicite`, `statut_abonnement` ; tables `offre`, `cgv`,
`abonnement` (titulaire unique : apprenant ou établissement ; un abonnement en cours par
titulaire), `acceptation_cgv` et `place`. La table `etablissement` existe depuis le
Sprint 2 (annexe A).

Noms identiques aux modèles (`app/models/abonnement.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015_offres_abonnements"
down_revision = "0014_parcours_liens_orientation"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
MAINTENANT = sa.func.now()
TAUX = sa.Numeric(5, 2)
EN_COURS = "statut IN ('EN_ATTENTE_PAIEMENT', 'ACTIF', 'SUSPENDU')"


def enum(nom: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=nom, create_type=False)


def nouvel_uuid(nom: str) -> sa.Column:
    return sa.Column(nom, UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


def date(nom: str, defaut: bool = True, nullable: bool = False) -> sa.Column:
    return sa.Column(
        nom,
        sa.DateTime(timezone=True),
        server_default=MAINTENANT if defaut else None,
        nullable=nullable,
    )


def vers_utilisateur(table: str, colonne: str, nom: str, ondelete: str = "RESTRICT"):
    return sa.ForeignKeyConstraint(
        [colonne], ["utilisateur.id_utilisateur"], name=f"fk_{table}_{nom}", ondelete=ondelete
    )


def upgrade() -> None:
    op.execute("CREATE TYPE type_titulaire AS ENUM ('PARTICULIER', 'ETABLISSEMENT')")
    op.execute("CREATE TYPE periodicite AS ENUM ('MENSUELLE', 'ANNUELLE')")
    op.execute(
        "CREATE TYPE statut_abonnement AS ENUM "
        "('EN_ATTENTE_PAIEMENT', 'ACTIF', 'SUSPENDU', 'RESILIE', 'ANNULE')"
    )

    op.create_table(
        "offre",
        nouvel_uuid("id_offre"),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("libelle", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("type_titulaire", enum("type_titulaire"), nullable=False),
        sa.Column("periodicite", enum("periodicite"), nullable=False),
        sa.Column("prix_ht_centimes", sa.Integer(), nullable=False),
        sa.Column("taux_tva", TAUX, nullable=False),
        sa.Column("nombre_places", sa.Integer(), server_default="1", nullable=False),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        date("date_creation"),
        date("date_modification"),
        sa.CheckConstraint("code ~ '^[A-Z0-9_]{3,40}$'", name="ck_offre_code_format"),
        sa.CheckConstraint("length(btrim(libelle)) > 0", name="ck_offre_libelle_non_vide"),
        sa.CheckConstraint("prix_ht_centimes > 0", name="ck_offre_prix_positif"),
        sa.CheckConstraint("taux_tva >= 0 AND taux_tva <= 100", name="ck_offre_taux_tva"),
        sa.CheckConstraint("nombre_places BETWEEN 1 AND 10000", name="ck_offre_nombre_places"),
        sa.CheckConstraint(
            "type_titulaire = 'ETABLISSEMENT' OR nombre_places = 1",
            name="ck_offre_particulier_une_place",
        ),
        sa.PrimaryKeyConstraint("id_offre", name="pk_offre"),
        sa.UniqueConstraint("code", name="uq_offre_code"),
    )

    op.create_table(
        "cgv",
        nouvel_uuid("id_cgv"),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.Column("juriste", sa.Text(), nullable=False),
        date("date_validation_juridique", defaut=False),
        date("date_publication"),
        sa.Column("id_publicateur", UUID, nullable=True),
        sa.CheckConstraint("length(btrim(version)) > 0", name="ck_cgv_version_non_vide"),
        sa.CheckConstraint("length(btrim(contenu)) >= 100", name="ck_cgv_contenu_minimal"),
        sa.CheckConstraint("length(btrim(juriste)) > 0", name="ck_cgv_juriste_non_vide"),
        sa.CheckConstraint(
            "date_publication >= date_validation_juridique", name="ck_cgv_publiee_apres"
        ),
        vers_utilisateur("cgv", "id_publicateur", "publicateur", "SET NULL"),
        sa.PrimaryKeyConstraint("id_cgv", name="pk_cgv"),
        sa.UniqueConstraint("version", name="uq_cgv_version"),
    )

    op.create_table(
        "abonnement",
        nouvel_uuid("id_abonnement"),
        sa.Column("id_offre", UUID, nullable=False),
        sa.Column("id_souscripteur", UUID, nullable=False),
        sa.Column("id_beneficiaire", UUID, nullable=True),
        sa.Column("id_etablissement", UUID, nullable=True),
        sa.Column(
            "statut",
            enum("statut_abonnement"),
            server_default="EN_ATTENTE_PAIEMENT",
            nullable=False,
        ),
        sa.Column("periodicite", enum("periodicite"), nullable=False),
        sa.Column("prix_ht_centimes", sa.Integer(), nullable=False),
        sa.Column("taux_tva", TAUX, nullable=False),
        sa.Column("prix_ttc_centimes", sa.Integer(), nullable=False),
        sa.Column("nombre_places", sa.Integer(), nullable=False),
        date("date_souscription"),
        date("date_debut", defaut=False, nullable=True),
        date("date_fin", defaut=False, nullable=True),
        sa.CheckConstraint(
            "num_nonnulls(id_beneficiaire, id_etablissement) = 1",
            name="ck_abonnement_titulaire_unique",
        ),
        sa.CheckConstraint(
            "prix_ht_centimes > 0 AND prix_ttc_centimes >= prix_ht_centimes",
            name="ck_abonnement_prix",
        ),
        sa.CheckConstraint("nombre_places >= 1", name="ck_abonnement_nombre_places"),
        sa.CheckConstraint(
            "date_fin IS NULL OR date_debut IS NOT NULL", name="ck_abonnement_fin_apres_debut"
        ),
        sa.ForeignKeyConstraint(
            ["id_offre"], ["offre.id_offre"], name="fk_abonnement_offre", ondelete="RESTRICT"
        ),
        vers_utilisateur("abonnement", "id_souscripteur", "souscripteur"),
        vers_utilisateur("abonnement", "id_beneficiaire", "beneficiaire"),
        sa.ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_abonnement_etablissement",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_abonnement", name="pk_abonnement"),
    )
    op.create_index("ix_abonnement_id_offre", "abonnement", ["id_offre"])
    op.create_index("ix_abonnement_id_souscripteur", "abonnement", ["id_souscripteur"])
    for colonne in ("beneficiaire", "etablissement"):
        op.create_index(
            f"uq_abonnement_{colonne}_en_cours",
            "abonnement",
            [f"id_{colonne}"],
            unique=True,
            postgresql_where=sa.text(EN_COURS),
        )

    op.create_table(
        "acceptation_cgv",
        nouvel_uuid("id_acceptation"),
        sa.Column("id_abonnement", UUID, nullable=False),
        sa.Column("id_cgv", UUID, nullable=False),
        sa.Column("id_utilisateur", UUID, nullable=False),
        date("date_acceptation"),
        sa.ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_acceptation_cgv_abonnement",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id_cgv"], ["cgv.id_cgv"], name="fk_acceptation_cgv_cgv", ondelete="RESTRICT"
        ),
        vers_utilisateur("acceptation_cgv", "id_utilisateur", "utilisateur"),
        sa.PrimaryKeyConstraint("id_acceptation", name="pk_acceptation_cgv"),
        sa.UniqueConstraint("id_abonnement", name="uq_acceptation_cgv_id_abonnement"),
    )
    op.create_index("ix_acceptation_cgv_id_cgv", "acceptation_cgv", ["id_cgv"])
    op.create_index("ix_acceptation_cgv_id_utilisateur", "acceptation_cgv", ["id_utilisateur"])

    op.create_table(
        "place",
        nouvel_uuid("id_place"),
        sa.Column("id_abonnement", UUID, nullable=False),
        sa.Column("numero", sa.SmallInteger(), nullable=False),
        sa.Column("id_utilisateur", UUID, nullable=True),
        date("date_attribution", defaut=False, nullable=True),
        sa.CheckConstraint("numero >= 1", name="ck_place_numero_positif"),
        sa.CheckConstraint(
            "(id_utilisateur IS NULL) = (date_attribution IS NULL)",
            name="ck_place_attribution_datee",
        ),
        sa.ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_place_abonnement",
            ondelete="CASCADE",
        ),
        vers_utilisateur("place", "id_utilisateur", "utilisateur"),
        sa.PrimaryKeyConstraint("id_place", name="pk_place"),
        sa.UniqueConstraint("id_abonnement", "numero", name="uq_place_abonnement_numero"),
        sa.UniqueConstraint(
            "id_abonnement", "id_utilisateur", name="uq_place_abonnement_utilisateur"
        ),
    )
    op.create_index("ix_place_id_abonnement", "place", ["id_abonnement"])


def downgrade() -> None:
    op.drop_table("place")
    op.drop_table("acceptation_cgv")
    op.drop_table("abonnement")
    op.drop_table("cgv")
    op.drop_table("offre")
    op.execute("DROP TYPE statut_abonnement")
    op.execute("DROP TYPE periodicite")
    op.execute("DROP TYPE type_titulaire")

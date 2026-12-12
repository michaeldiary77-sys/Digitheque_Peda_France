"""0017 — remboursements, avoirs, litiges, changement d'offre, places par groupe (Sprint 15).

Révision : 0017_remboursements_places. Chaînée après 0016 (ADR-08). ADR-24.

ENUM `motif_remboursement`, `statut_remboursement`, `statut_litige` ; tables `remboursement`
(référence unique, un EN_COURS par paiement), `avoir` (numérotation annuelle sans trou,
immuable : déclencheur `avoir_immuable` ; la facture d'origine ne change pas) et `litige`.
Colonnes `abonnement.id_offre_suivante`, `place.id_groupe` et `groupe.id_abonnement` (C24).

Noms identiques aux modèles (`app/models/remboursement.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0017_remboursements_places"
down_revision = "0016_paiements_factures"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
MAINTENANT = sa.func.now()
TAUX = sa.Numeric(5, 2)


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


def vers(table: str, colonne: str, cible: str, ondelete: str = "RESTRICT"):
    return sa.ForeignKeyConstraint(
        [colonne], [f"{cible}.{colonne}"], name=f"fk_{table}_{cible}", ondelete=ondelete
    )


def auteur(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["id_auteur"],
        ["utilisateur.id_utilisateur"],
        name=f"fk_{table}_auteur",
        ondelete="SET NULL",
    )


def upgrade() -> None:
    op.execute(
        "CREATE TYPE motif_remboursement AS ENUM "
        "('RETRACTATION', 'GESTE_COMMERCIAL', 'ERREUR', 'LITIGE')"
    )
    op.execute(
        "CREATE TYPE statut_remboursement AS ENUM "
        "('EN_COURS', 'REUSSI', 'REFUSE', 'NON_ABOUTI')"
    )
    op.execute("CREATE TYPE statut_litige AS ENUM ('OUVERT', 'GAGNE', 'PERDU')")

    op.create_table(
        "remboursement",
        nouvel_uuid("id_remboursement"),
        sa.Column("id_paiement", UUID, nullable=False),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("reference_prestataire", sa.Text(), nullable=True),
        sa.Column("motif", enum("motif_remboursement"), nullable=False),
        sa.Column(
            "statut", enum("statut_remboursement"), server_default="EN_COURS", nullable=False
        ),
        sa.Column("montant_centimes", sa.Integer(), nullable=False),
        sa.Column("code_refus", sa.Text(), nullable=True),
        sa.Column("commentaire", sa.Text(), nullable=True),
        sa.Column("id_auteur", UUID, nullable=True),
        date("date_creation"),
        date("date_reglement", defaut=False, nullable=True),
        sa.CheckConstraint("montant_centimes > 0", name="ck_remboursement_montant_positif"),
        sa.CheckConstraint(
            "(statut = 'REUSSI') = (date_reglement IS NOT NULL)", name="ck_remboursement_reglement"
        ),
        sa.CheckConstraint(
            "statut <> 'REFUSE' OR code_refus IS NOT NULL", name="ck_remboursement_refus_motive"
        ),
        vers("remboursement", "id_paiement", "paiement"),
        auteur("remboursement"),
        sa.PrimaryKeyConstraint("id_remboursement", name="pk_remboursement"),
        sa.UniqueConstraint("reference", name="uq_remboursement_reference"),
        sa.UniqueConstraint(
            "reference_prestataire", name="uq_remboursement_reference_prestataire"
        ),
    )
    op.create_index("ix_remboursement_id_paiement", "remboursement", ["id_paiement"])
    op.create_index(
        "uq_remboursement_un_en_cours",
        "remboursement",
        ["id_paiement"],
        unique=True,
        postgresql_where=sa.text("statut = 'EN_COURS'"),
    )

    op.create_table(
        "avoir",
        nouvel_uuid("id_avoir"),
        sa.Column("numero", sa.Text(), nullable=False),
        sa.Column("annee", sa.SmallInteger(), nullable=False),
        sa.Column("rang", sa.Integer(), nullable=False),
        sa.Column("id_facture", UUID, nullable=False),
        sa.Column("id_remboursement", UUID, nullable=False),
        date("date_emission", defaut=False),
        sa.Column("emetteur", sa.Text(), nullable=False),
        sa.Column("client", sa.Text(), nullable=False),
        sa.Column("designation", sa.Text(), nullable=False),
        sa.Column("montant_ht_centimes", sa.Integer(), nullable=False),
        sa.Column("taux_tva", TAUX, nullable=False),
        sa.Column("montant_tva_centimes", sa.Integer(), nullable=False),
        sa.Column("montant_ttc_centimes", sa.Integer(), nullable=False),
        sa.Column("mentions", sa.Text(), nullable=False),
        sa.CheckConstraint("rang >= 1", name="ck_avoir_rang_positif"),
        sa.CheckConstraint(
            "montant_ht_centimes >= 0 AND montant_tva_centimes >= 0 "
            "AND montant_ht_centimes + montant_tva_centimes = montant_ttc_centimes "
            "AND montant_ttc_centimes > 0",
            name="ck_avoir_montants",
        ),
        vers("avoir", "id_facture", "facture"),
        vers("avoir", "id_remboursement", "remboursement"),
        sa.PrimaryKeyConstraint("id_avoir", name="pk_avoir"),
        sa.UniqueConstraint("numero", name="uq_avoir_numero"),
        sa.UniqueConstraint("annee", "rang", name="uq_avoir_annee_rang"),
        sa.UniqueConstraint("id_remboursement", name="uq_avoir_id_remboursement"),
    )
    op.create_index("ix_avoir_id_facture", "avoir", ["id_facture"])
    op.execute(
        """
        CREATE FUNCTION avoir_immuable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Un avoir émis ne se modifie pas et ne se supprime pas.'
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER avoir_immuable BEFORE UPDATE OR DELETE ON avoir "
        "FOR EACH ROW EXECUTE FUNCTION avoir_immuable()"
    )

    op.create_table(
        "litige",
        nouvel_uuid("id_litige"),
        sa.Column("id_paiement", UUID, nullable=False),
        sa.Column("reference_prestataire", sa.Text(), nullable=False),
        sa.Column("motif", sa.Text(), nullable=False),
        sa.Column("montant_centimes", sa.Integer(), nullable=False),
        sa.Column("statut", enum("statut_litige"), server_default="OUVERT", nullable=False),
        sa.Column("id_auteur", UUID, nullable=True),
        date("date_ouverture"),
        date("date_cloture", defaut=False, nullable=True),
        sa.CheckConstraint("montant_centimes > 0", name="ck_litige_montant_positif"),
        sa.CheckConstraint("length(btrim(motif)) > 0", name="ck_litige_motif_non_vide"),
        sa.CheckConstraint(
            "(statut = 'OUVERT') = (date_cloture IS NULL)", name="ck_litige_cloture_datee"
        ),
        vers("litige", "id_paiement", "paiement"),
        auteur("litige"),
        sa.PrimaryKeyConstraint("id_litige", name="pk_litige"),
        sa.UniqueConstraint("reference_prestataire", name="uq_litige_reference_prestataire"),
    )
    op.create_index("ix_litige_id_paiement", "litige", ["id_paiement"])

    op.add_column("abonnement", sa.Column("id_offre_suivante", UUID, nullable=True))
    op.create_foreign_key(
        "fk_abonnement_offre_suivante",
        "abonnement",
        "offre",
        ["id_offre_suivante"],
        ["id_offre"],
        ondelete="RESTRICT",
    )
    op.add_column("place", sa.Column("id_groupe", UUID, nullable=True))
    op.create_foreign_key(
        "fk_place_groupe", "place", "groupe", ["id_groupe"], ["id_groupe"], ondelete="SET NULL"
    )
    op.create_index("ix_place_id_groupe", "place", ["id_groupe"])
    op.create_check_constraint(
        "ck_place_groupe_attribuee", "place", "id_groupe IS NULL OR id_utilisateur IS NOT NULL"
    )
    op.add_column("groupe", sa.Column("id_abonnement", UUID, nullable=True))
    op.create_foreign_key(
        "fk_groupe_abonnement",
        "groupe",
        "abonnement",
        ["id_abonnement"],
        ["id_abonnement"],
        ondelete="SET NULL",
    )
    op.create_index("ix_groupe_id_abonnement", "groupe", ["id_abonnement"])


def downgrade() -> None:
    op.drop_index("ix_groupe_id_abonnement", table_name="groupe")
    op.drop_constraint("fk_groupe_abonnement", "groupe", type_="foreignkey")
    op.drop_column("groupe", "id_abonnement")
    op.drop_constraint("ck_place_groupe_attribuee", "place", type_="check")
    op.drop_index("ix_place_id_groupe", table_name="place")
    op.drop_constraint("fk_place_groupe", "place", type_="foreignkey")
    op.drop_column("place", "id_groupe")
    op.drop_constraint("fk_abonnement_offre_suivante", "abonnement", type_="foreignkey")
    op.drop_column("abonnement", "id_offre_suivante")
    op.drop_table("litige")
    op.drop_table("avoir")
    op.execute("DROP FUNCTION avoir_immuable()")
    op.drop_table("remboursement")
    op.execute("DROP TYPE statut_litige")
    op.execute("DROP TYPE statut_remboursement")
    op.execute("DROP TYPE motif_remboursement")

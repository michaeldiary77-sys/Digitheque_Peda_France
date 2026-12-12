"""0016 — moyens de paiement, paiements et factures (Sprint 14, US-S14-02, ADR-23).

Révision : 0016_paiements_factures. Chaînée après 0015 (ADR-08).

ENUM `type_moyen_paiement`, `motif_paiement`, `statut_paiement` ; tables `moyen_paiement`
(aucun numéro de carte : jeton du prestataire, marque, 4 derniers chiffres), `paiement`
(référence unique, pas de double débit) et `facture` (numérotation annuelle sans trou,
immuable : déclencheur `facture_immuable`). Colonnes de période, de délai de grâce et de
renouvellement ajoutées à `abonnement`.

Noms identiques aux modèles (`app/models/paiement.py`, ADR-07).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0016_paiements_factures"
down_revision = "0015_offres_abonnements"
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


def vers(table: str, colonne: str, cible: str) -> sa.ForeignKeyConstraint:
    """Clé étrangère RESTRICT vers `cible` (même nom de colonne des deux côtés)."""
    return sa.ForeignKeyConstraint(
        [colonne], [f"{cible}.{colonne}"], name=f"fk_{table}_{cible}", ondelete="RESTRICT"
    )


def upgrade() -> None:
    op.execute("CREATE TYPE type_moyen_paiement AS ENUM ('CARTE')")
    op.execute(
        "CREATE TYPE motif_paiement AS ENUM ('PREMIERE_PERIODE', 'RENOUVELLEMENT', 'REPRISE')"
    )
    op.execute(
        "CREATE TYPE statut_paiement AS ENUM ('EN_COURS', 'REUSSI', 'REFUSE', 'NON_ABOUTI')"
    )

    op.create_table(
        "moyen_paiement",
        nouvel_uuid("id_moyen_paiement"),
        sa.Column("id_utilisateur", UUID, nullable=False),
        sa.Column("prestataire", sa.Text(), nullable=False),
        sa.Column("jeton_prestataire", sa.Text(), nullable=False),
        sa.Column("type_moyen", enum("type_moyen_paiement"), nullable=False),
        sa.Column("marque", sa.Text(), nullable=False),
        sa.Column("derniers_chiffres", postgresql.CHAR(4), nullable=False),
        sa.Column("mois_expiration", sa.SmallInteger(), nullable=False),
        sa.Column("annee_expiration", sa.SmallInteger(), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default="true", nullable=False),
        date("date_creation"),
        date("date_desactivation", defaut=False, nullable=True),
        sa.CheckConstraint(
            "length(btrim(prestataire)) > 0", name="ck_moyen_paiement_prestataire_non_vide"
        ),
        sa.CheckConstraint(
            "jeton_prestataire !~ '^[0-9 .-]{12,}$'", name="ck_moyen_paiement_jeton_pas_un_numero"
        ),
        sa.CheckConstraint(
            "derniers_chiffres ~ '^[0-9]{4}$'", name="ck_moyen_paiement_derniers_chiffres"
        ),
        sa.CheckConstraint(
            "mois_expiration BETWEEN 1 AND 12", name="ck_moyen_paiement_mois_expiration"
        ),
        sa.CheckConstraint(
            "annee_expiration BETWEEN 2000 AND 2100", name="ck_moyen_paiement_annee_expiration"
        ),
        sa.CheckConstraint(
            "actif OR date_desactivation IS NOT NULL",
            name="ck_moyen_paiement_desactivation_datee",
        ),
        vers("moyen_paiement", "id_utilisateur", "utilisateur"),
        sa.PrimaryKeyConstraint("id_moyen_paiement", name="pk_moyen_paiement"),
        sa.UniqueConstraint("prestataire", "jeton_prestataire", name="uq_moyen_paiement_jeton"),
    )
    op.create_index("ix_moyen_paiement_id_utilisateur", "moyen_paiement", ["id_utilisateur"])

    op.add_column("abonnement", date("fin_periode", defaut=False, nullable=True))
    op.add_column("abonnement", date("date_fin_grace", defaut=False, nullable=True))
    op.add_column(
        "abonnement",
        sa.Column("renouvellement_auto", sa.Boolean(), server_default="true", nullable=False),
    )
    op.add_column("abonnement", sa.Column("id_moyen_paiement", UUID, nullable=True))
    op.create_foreign_key(
        "fk_abonnement_moyen_paiement",
        "abonnement",
        "moyen_paiement",
        ["id_moyen_paiement"],
        ["id_moyen_paiement"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_abonnement_id_moyen_paiement", "abonnement", ["id_moyen_paiement"])
    op.create_check_constraint(
        "ck_abonnement_actif_avec_periode",
        "abonnement",
        "statut <> 'ACTIF' OR (date_debut IS NOT NULL AND fin_periode IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_abonnement_grace_si_actif", "abonnement", "date_fin_grace IS NULL OR statut = 'ACTIF'"
    )

    op.create_table(
        "paiement",
        nouvel_uuid("id_paiement"),
        sa.Column("id_abonnement", UUID, nullable=False),
        sa.Column("id_moyen_paiement", UUID, nullable=False),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("reference_prestataire", sa.Text(), nullable=True),
        sa.Column("motif", enum("motif_paiement"), nullable=False),
        sa.Column("statut", enum("statut_paiement"), server_default="EN_COURS", nullable=False),
        sa.Column("montant_ttc_centimes", sa.Integer(), nullable=False),
        date("periode_debut", defaut=False),
        date("periode_fin", defaut=False),
        sa.Column("code_refus", sa.Text(), nullable=True),
        date("date_creation"),
        date("date_reglement", defaut=False, nullable=True),
        sa.CheckConstraint("montant_ttc_centimes > 0", name="ck_paiement_montant_positif"),
        sa.CheckConstraint("periode_fin > periode_debut", name="ck_paiement_periode"),
        sa.CheckConstraint(
            "(statut = 'REUSSI') = (date_reglement IS NOT NULL)", name="ck_paiement_reglement"
        ),
        sa.CheckConstraint(
            "statut <> 'REFUSE' OR code_refus IS NOT NULL", name="ck_paiement_refus_motive"
        ),
        vers("paiement", "id_abonnement", "abonnement"),
        vers("paiement", "id_moyen_paiement", "moyen_paiement"),
        sa.PrimaryKeyConstraint("id_paiement", name="pk_paiement"),
        sa.UniqueConstraint("reference", name="uq_paiement_reference"),
        sa.UniqueConstraint("reference_prestataire", name="uq_paiement_reference_prestataire"),
    )
    op.create_index("ix_paiement_id_abonnement", "paiement", ["id_abonnement"])
    op.create_index("ix_paiement_id_moyen_paiement", "paiement", ["id_moyen_paiement"])
    op.create_index(
        "uq_paiement_un_en_cours",
        "paiement",
        ["id_abonnement"],
        unique=True,
        postgresql_where=sa.text("statut = 'EN_COURS'"),
    )
    op.create_index(
        "uq_paiement_periode_reussie",
        "paiement",
        ["id_abonnement", "periode_debut"],
        unique=True,
        postgresql_where=sa.text("statut = 'REUSSI'"),
    )

    op.create_table(
        "facture",
        nouvel_uuid("id_facture"),
        sa.Column("numero", sa.Text(), nullable=False),
        sa.Column("annee", sa.SmallInteger(), nullable=False),
        sa.Column("rang", sa.Integer(), nullable=False),
        sa.Column("id_paiement", UUID, nullable=False),
        sa.Column("id_abonnement", UUID, nullable=False),
        date("date_emission", defaut=False),
        sa.Column("emetteur", sa.Text(), nullable=False),
        sa.Column("client", sa.Text(), nullable=False),
        sa.Column("designation", sa.Text(), nullable=False),
        sa.Column("quantite", sa.Integer(), nullable=False),
        sa.Column("montant_ht_centimes", sa.Integer(), nullable=False),
        sa.Column("taux_tva", TAUX, nullable=False),
        sa.Column("montant_tva_centimes", sa.Integer(), nullable=False),
        sa.Column("montant_ttc_centimes", sa.Integer(), nullable=False),
        sa.Column("mentions", sa.Text(), nullable=False),
        sa.CheckConstraint("rang >= 1", name="ck_facture_rang_positif"),
        sa.CheckConstraint("quantite >= 1", name="ck_facture_quantite_positive"),
        sa.CheckConstraint(
            "montant_ht_centimes > 0 AND montant_tva_centimes >= 0 "
            "AND montant_ht_centimes + montant_tva_centimes = montant_ttc_centimes",
            name="ck_facture_montants",
        ),
        vers("facture", "id_paiement", "paiement"),
        vers("facture", "id_abonnement", "abonnement"),
        sa.PrimaryKeyConstraint("id_facture", name="pk_facture"),
        sa.UniqueConstraint("numero", name="uq_facture_numero"),
        sa.UniqueConstraint("annee", "rang", name="uq_facture_annee_rang"),
        sa.UniqueConstraint("id_paiement", name="uq_facture_id_paiement"),
    )
    op.create_index("ix_facture_id_abonnement", "facture", ["id_abonnement"])

    # Une facture émise n'est jamais modifiée ni supprimée (T-S14-07).
    op.execute(
        """
        CREATE FUNCTION facture_immuable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Une facture émise ne se modifie pas et ne se supprime pas.'
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER facture_immuable BEFORE UPDATE OR DELETE ON facture "
        "FOR EACH ROW EXECUTE FUNCTION facture_immuable()"
    )


def downgrade() -> None:
    op.drop_table("facture")
    op.execute("DROP FUNCTION facture_immuable()")
    op.drop_table("paiement")
    op.drop_constraint("ck_abonnement_grace_si_actif", "abonnement", type_="check")
    op.drop_constraint("ck_abonnement_actif_avec_periode", "abonnement", type_="check")
    op.drop_index("ix_abonnement_id_moyen_paiement", table_name="abonnement")
    op.drop_constraint("fk_abonnement_moyen_paiement", "abonnement", type_="foreignkey")
    for colonne in ("id_moyen_paiement", "renouvellement_auto", "date_fin_grace", "fin_periode"):
        op.drop_column("abonnement", colonne)
    op.drop_table("moyen_paiement")
    op.execute("DROP TYPE statut_paiement")
    op.execute("DROP TYPE motif_paiement")
    op.execute("DROP TYPE type_moyen_paiement")

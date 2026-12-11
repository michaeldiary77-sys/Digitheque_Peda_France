"""0005 — 11 tables de profil par rôle et leurs ENUM (annexe A du livrable 1).

Révision : 0005_profils (Sprint 2). Chaînée après 0004 (ADR-08). Profils en 1-1 avec
utilisateur (ADR-01, CASCADE en hypothèse) ; listes provisoires (Q-22, H14).
Les noms de contraintes sont identiques à ceux des modèles (`app/models/profil.py`).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_profils"
down_revision = "0004_droits_audit"
branch_labels = None
depends_on = None

TYPES = {
    "niveau_scolaire": (
        "CP",
        "CE1",
        "CE2",
        "CM1",
        "CM2",
        "6E",
        "5E",
        "4E",
        "3E",
        "2NDE",
        "1RE",
        "TERMINALE",
        "POST_BAC",
    ),
    "objectif_apprentissage": ("SOUTIEN", "REVISION_EXAMEN", "APPROFONDISSEMENT", "REMISE_A_NIVEAU"),
    "statut_enseignant": ("PRIMAIRE", "COLLEGE", "LYCEE", "SUPERIEUR", "FORMATEUR", "AUTRE"),
    "type_etablissement": (
        "ECOLE",
        "COLLEGE",
        "LYCEE",
        "SUPERIEUR",
        "ORGANISME_FORMATION",
        "AUTRE",
    ),
    "type_accompagnement": (
        "SOUTIEN_BENEVOLE",
        "TUTEUR_PARTICULIER",
        "ASSOCIATION",
        "ACCOMPAGNEMENT_FAMILIAL",
        "AUTRE",
    ),
    "maitrise_latex": ("DEBUTANT", "INTERMEDIAIRE", "AVANCE"),
    "qualification_relecteur": ("AGREGATION", "CAPES", "DOCTORAT", "MASTER", "AUTRE"),
    "perimetre_administration": (
        "COMPTES_ROLES",
        "JOURNAL_AUDIT",
        "DROITS_RGPD",
        "OFFRES_ABONNEMENTS",
        "CONTENUS_INDEXATION",
    ),
    "fonction_etablissement": (
        "CHEF_ETABLISSEMENT",
        "DIRECTEUR",
        "GESTIONNAIRE",
        "RESPONSABLE_NUMERIQUE",
        "AUTRE",
    ),
    "lien_parente": ("MERE", "PERE", "TUTEUR_LEGAL", "AUTRE_RESPONSABLE"),
}


def enum(nom: str) -> postgresql.ENUM:
    return postgresql.ENUM(*TYPES[nom], name=nom, create_type=False)


def uuid_pk(nom: str) -> sa.Column:
    return sa.Column(
        nom, postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False
    )


def id_utilisateur() -> sa.Column:
    return sa.Column("id_utilisateur", postgresql.UUID(as_uuid=True), nullable=False)


def date_completion() -> sa.Column:
    return sa.Column(
        "date_completion", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def horodatage(nom: str) -> sa.Column:
    return sa.Column(nom, sa.DateTime(timezone=True), nullable=False)


def fk_utilisateur(table: str, colonne: str = "id_utilisateur") -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [colonne],
        ["utilisateur.id_utilisateur"],
        name=f"fk_{table}_{colonne}",
        ondelete="CASCADE",
    )


def profil(table: str, *elements) -> None:
    """Table de profil : clé primaire = id_utilisateur, aussi clé étrangère (ADR-01)."""
    op.create_table(
        table,
        id_utilisateur(),
        *elements,
        date_completion(),
        fk_utilisateur(table),
        sa.PrimaryKeyConstraint("id_utilisateur", name=f"pk_{table}"),
    )


def niveaux(nom: str, table: str) -> tuple[sa.Column, sa.CheckConstraint]:
    return (
        sa.Column(nom, postgresql.ARRAY(enum("niveau_scolaire")), nullable=False),
        sa.CheckConstraint(f"cardinality({nom}) >= 1", name=f"ck_{table}_niveaux_non_vide"),
    )


def upgrade() -> None:
    for nom, valeurs in TYPES.items():
        op.execute(f"CREATE TYPE {nom} AS ENUM (" + ", ".join(f"'{v}'" for v in valeurs) + ")")

    op.create_table(
        "etablissement",
        uuid_pk("id_etablissement"),
        sa.Column("nom", sa.Text(), nullable=False),
        sa.Column("type_etablissement", enum("type_etablissement"), nullable=False),
        sa.Column("adresse", sa.Text(), nullable=False),
        sa.Column("code_postal", sa.Text(), nullable=True),
        sa.Column("ville", sa.Text(), nullable=False),
        sa.Column("pays", sa.CHAR(2), nullable=False),
        sa.Column("identifiant_officiel", sa.Text(), nullable=True),
        sa.Column("nombre_apprenants_estime", sa.Integer(), nullable=True),
        sa.Column(
            "date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("length(btrim(nom)) > 0", name="ck_etablissement_nom_non_vide"),
        sa.CheckConstraint(
            "nombre_apprenants_estime IS NULL OR nombre_apprenants_estime BETWEEN 1 AND 100000",
            name="ck_etablissement_nombre_apprenants",
        ),
        sa.PrimaryKeyConstraint("id_etablissement", name="pk_etablissement"),
    )

    profil(
        "profil_apprenant",
        sa.Column("niveau", enum("niveau_scolaire"), nullable=False),
        sa.Column("etablissement_frequente", sa.Text(), nullable=True),
        sa.Column("objectif", enum("objectif_apprentissage"), nullable=True),
        sa.Column("notions_a_renforcer", postgresql.ARRAY(sa.Text()), nullable=True),
    )

    profil("profil_parent", sa.Column("telephone", sa.Text(), nullable=True))

    op.create_table(
        "lien_parent_enfant",
        uuid_pk("id_lien_parent_enfant"),
        sa.Column("id_parent", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_enfant", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lien_parente", enum("lien_parente"), nullable=False),
        sa.Column("date_lien", sa.Date(), server_default=sa.text("CURRENT_DATE"), nullable=False),
        horodatage("date_attestation_autorite"),
        sa.CheckConstraint("id_parent <> id_enfant", name="ck_lien_parent_enfant_parent_different"),
        fk_utilisateur("lien_parent_enfant", "id_parent"),
        fk_utilisateur("lien_parent_enfant", "id_enfant"),
        sa.PrimaryKeyConstraint("id_lien_parent_enfant", name="pk_lien_parent_enfant"),
        sa.UniqueConstraint("id_parent", "id_enfant", name="uq_lien_parent_enfant_parent_enfant"),
    )

    profil(
        "profil_enseignant_formateur",
        sa.Column("statut_enseignant", enum("statut_enseignant"), nullable=False),
        *niveaux("niveaux_enseignes", "profil_enseignant_formateur"),
        sa.Column("etablissement_nom", sa.Text(), nullable=False),
        sa.Column("type_etablissement", enum("type_etablissement"), nullable=False),
        sa.Column("ville", sa.Text(), nullable=True),
        sa.Column("pays", sa.CHAR(2), nullable=True),
        sa.Column("annees_experience", sa.SmallInteger(), nullable=True),
        sa.Column("usage_prevu", postgresql.ARRAY(sa.Text()), nullable=True),
        sa.CheckConstraint(
            "annees_experience IS NULL OR annees_experience BETWEEN 0 AND 50",
            name="ck_profil_enseignant_formateur_annees_experience",
        ),
    )

    profil(
        "profil_tuteur",
        sa.Column("type_accompagnement", enum("type_accompagnement"), nullable=False),
        sa.Column("structure", sa.Text(), nullable=True),
        *niveaux("niveaux_accompagnes", "profil_tuteur"),
        horodatage("date_attestation_legitimite"),
    )

    op.create_table(
        "rattachement_tuteur_apprenant",
        uuid_pk("id_rattachement"),
        sa.Column("id_tuteur", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_apprenant", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "date_rattachement",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "id_tuteur <> id_apprenant", name="ck_rattachement_tuteur_apprenant_tuteur_different"
        ),
        fk_utilisateur("rattachement_tuteur_apprenant", "id_tuteur"),
        fk_utilisateur("rattachement_tuteur_apprenant", "id_apprenant"),
        sa.PrimaryKeyConstraint("id_rattachement", name="pk_rattachement_tuteur_apprenant"),
        sa.UniqueConstraint(
            "id_tuteur", "id_apprenant", name="uq_rattachement_tuteur_apprenant_tuteur_apprenant"
        ),
    )

    profil(
        "profil_concepteur",
        sa.Column("qualification", sa.Text(), nullable=False),
        sa.Column("notions_maitrisees", postgresql.ARRAY(sa.Text()), nullable=False),
        *niveaux("niveaux_vises", "profil_concepteur"),
        sa.Column("maitrise_latex", enum("maitrise_latex"), nullable=False),
        sa.Column("organisation_origine", sa.Text(), nullable=True),
        sa.Column("presentation", sa.Text(), nullable=True),
        horodatage("date_engagement_droits_auteur"),
        sa.CheckConstraint(
            "presentation IS NULL OR char_length(presentation) <= 500",
            name="ck_profil_concepteur_presentation",
        ),
    )

    profil(
        "profil_relecteur",
        sa.Column("qualification", enum("qualification_relecteur"), nullable=False),
        sa.Column("domaines_relecture", postgresql.ARRAY(sa.Text()), nullable=False),
        *niveaux("niveaux_relus", "profil_relecteur"),
        sa.Column("annees_experience", sa.SmallInteger(), nullable=True),
        sa.Column("disponibilite_heures_semaine", sa.SmallInteger(), nullable=True),
        horodatage("date_declaration_conflit_interets"),
        horodatage("date_engagement_charte"),
        sa.CheckConstraint(
            "annees_experience IS NULL OR annees_experience BETWEEN 0 AND 50",
            name="ck_profil_relecteur_annees_experience",
        ),
        sa.CheckConstraint(
            "disponibilite_heures_semaine IS NULL OR disponibilite_heures_semaine BETWEEN 1 AND 40",
            name="ck_profil_relecteur_disponibilite",
        ),
    )

    profil(
        "profil_administrateur",
        sa.Column("fonction", sa.Text(), nullable=False),
        sa.Column("perimetre", postgresql.ARRAY(enum("perimetre_administration")), nullable=False),
        sa.Column("telephone_professionnel", sa.Text(), nullable=True),
        horodatage("date_engagement_confidentialite"),
        sa.Column(
            "authentification_renforcee", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.CheckConstraint(
            "cardinality(perimetre) >= 1", name="ck_profil_administrateur_perimetre_non_vide"
        ),
    )

    profil(
        "profil_administrateur_etablissement",
        sa.Column("id_etablissement", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fonction", enum("fonction_etablissement"), nullable=False),
        sa.Column("email_professionnel", sa.Text(), nullable=True),
        sa.Column("telephone", sa.Text(), nullable=True),
        horodatage("date_habilitation"),
        sa.CheckConstraint(
            "email_professionnel IS NULL OR email_professionnel = lower(email_professionnel)",
            name="ck_profil_administrateur_etablissement_email_minuscule",
        ),
        sa.ForeignKeyConstraint(
            ["id_etablissement"],
            ["etablissement.id_etablissement"],
            name="fk_profil_administrateur_etablissement_id_etablissement",
            ondelete="RESTRICT",
        ),
    )

    for table, colonne in INDEX:
        op.create_index(f"ix_{table}_{colonne}", table, [colonne], unique=False)


INDEX = (
    ("lien_parent_enfant", "id_parent"),
    ("lien_parent_enfant", "id_enfant"),
    ("rattachement_tuteur_apprenant", "id_tuteur"),
    ("rattachement_tuteur_apprenant", "id_apprenant"),
    ("profil_administrateur_etablissement", "id_etablissement"),
)

TABLES_ORDRE_CREATION = (
    "etablissement",
    "profil_apprenant",
    "profil_parent",
    "lien_parent_enfant",
    "profil_enseignant_formateur",
    "profil_tuteur",
    "rattachement_tuteur_apprenant",
    "profil_concepteur",
    "profil_relecteur",
    "profil_administrateur",
    "profil_administrateur_etablissement",
)


def downgrade() -> None:
    for table, colonne in reversed(INDEX):
        op.drop_index(f"ix_{table}_{colonne}", table_name=table)
    for table in reversed(TABLES_ORDRE_CREATION):
        op.drop_table(table)
    for nom in reversed(list(TYPES)):
        op.execute(f"DROP TYPE IF EXISTS {nom}")

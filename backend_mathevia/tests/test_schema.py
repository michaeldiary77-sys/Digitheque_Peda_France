"""T-S1-17 (mis à jour en S2 et S6) — 8 + 11 + 11 tables, aucun secret en clair, une tête."""

from __future__ import annotations

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

from app.models import Base
from tests.conftest import config_alembic

TABLES_ATTENDUES = {
    "utilisateur",
    "consentement_rgpd",
    "refus_consentement_rgpd",
    "consentement_parental",
    "session",
    "jeton_reinitialisation",
    "demande_droit_rgpd",
    "evenement_audit",
}

# Sprint 2 : annexe A du livrable 1, migration 0005.
TABLES_PROFIL = {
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
}

# Sprint 6 : référentiel et ressources, migration 0008.
TABLES_S6 = {
    "cycle",
    "niveau",
    "discipline",
    "notion",
    "type_raisonnement",
    "ressource",
    "ressource_notion",
    "livre",
    "fiche_methode",
    "quiz",
    "exercice",
}


def test_trente_tables_existent(moteur):
    tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
    assert tables == TABLES_ATTENDUES | TABLES_PROFIL | TABLES_S6


def test_colonnes_au_total():
    # 46 colonnes du Sprint 1 + 77 de profil (annexe A) + 2 du Sprint 4 (0006)
    # + 51 du Sprint 6 (22 du référentiel, 29 des ressources, 0008).
    assert sum(len(table.columns) for table in Base.metadata.tables.values()) == 176


def test_modeles_conformes_aux_migrations(moteur):
    """Aucun écart entre les modèles SQLAlchemy et le schéma créé par les migrations."""
    with moteur.connect() as connexion:
        ecarts = compare_metadata(
            MigrationContext.configure(connexion, opts={"compare_type": True}), Base.metadata
        )
    assert ecarts == []


def test_aucune_colonne_de_secret_en_clair():
    interdites = {"mot_de_passe", "jeton", "valeur"}
    colonnes = [
        colonne.name for table in Base.metadata.tables.values() for colonne in table.columns
    ]
    assert not [nom for nom in colonnes if nom in interdites]
    for attendue in ("mot_de_passe_hash", "jeton_hash", "valeur_hash"):
        assert attendue in colonnes


def test_une_seule_tete_alembic():
    tetes = ScriptDirectory.from_config(config_alembic()).get_heads()
    assert tetes == ["0008_referentiel_ressources"]

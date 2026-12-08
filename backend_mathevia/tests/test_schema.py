"""T-S1-17 — 8 tables présentes, aucun secret en clair, une seule tête Alembic."""

from __future__ import annotations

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


def test_huit_tables_existent(moteur):
    tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
    assert tables == TABLES_ATTENDUES


def test_quarante_six_colonnes_au_total():
    assert sum(len(table.columns) for table in Base.metadata.tables.values()) == 46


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
    assert tetes == ["0004_droits_audit"]

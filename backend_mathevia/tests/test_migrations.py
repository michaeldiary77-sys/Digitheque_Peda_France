"""T-S1-18 — downgrade base puis upgrade head sur une base dédiée."""

from __future__ import annotations

from alembic import command
from sqlalchemy import create_engine, inspect

from tests.conftest import TEST_URL, _url_avec_base, config_alembic, creer_base, supprimer_base

NOM_BASE = "plateforme_test_mig"


def test_downgrade_puis_upgrade_reconstruit_le_schema():
    url = _url_avec_base(TEST_URL, NOM_BASE)
    cfg = config_alembic(url)
    creer_base(NOM_BASE)
    moteur = create_engine(url)
    try:
        command.upgrade(cfg, "head")
        assert "utilisateur" in inspect(moteur).get_table_names()

        command.downgrade(cfg, "base")
        tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
        assert tables == set()

        command.upgrade(cfg, "head")
        tables = set(inspect(moteur).get_table_names()) - {"alembic_version"}
        assert len(tables) == 52
        assert "evenement_audit" in tables
    finally:
        moteur.dispose()
        supprimer_base(NOM_BASE)

"""T-S16-06 — sauvegarde PostgreSQL et test de restauration (base `plateforme_restauration`).

Ignoré si `pg_dump` manque ou est plus ancien que le serveur, sauf en CI
(`SAUVEGARDE_TESTS_OBLIGATOIRES=1`), où l'absence fait échouer le test.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess

import pytest
from sqlalchemy import create_engine, text

from scripts.sauvegarde import binaire, ecarts, empreinte, restaurer, sauvegarder
from tests.conftest import TEST_URL, _url_avec_base, creer_base, supprimer_base

CIBLE = _url_avec_base(TEST_URL, "plateforme_restauration")


def version_majeure(texte: str) -> int:
    return int(re.search(r"(\d+)", texte).group(1))


@pytest.fixture()
def outils(moteur):
    probleme = None
    if shutil.which(binaire("pg_dump")) is None:
        probleme = "pg_dump introuvable"
    else:
        client = subprocess.run([binaire("pg_dump"), "--version"], capture_output=True, text=True)
        with moteur.connect() as connexion:
            serveur = connexion.scalar(text("SHOW server_version"))
        if version_majeure(client.stdout.split("PostgreSQL)")[-1]) < version_majeure(serveur):
            probleme = f"pg_dump plus ancien que le serveur ({serveur})"
    if probleme:
        if os.getenv("SAUVEGARDE_TESTS_OBLIGATOIRES") == "1":
            pytest.fail(probleme)
        pytest.skip(probleme)


def test_sauvegarde_puis_restauration_identique(outils, moteur, tmp_path):
    with moteur.begin() as connexion:  # au moins une donnée propre à ce test
        connexion.execute(text("CREATE TABLE IF NOT EXISTS temoin_sauvegarde (valeur text)"))
        connexion.execute(text("INSERT INTO temoin_sauvegarde VALUES ('témoin')"))
    try:
        fichier = sauvegarder(TEST_URL, tmp_path, conservation=2)
        assert fichier.exists() and fichier.stat().st_size > 0
        creer_base("plateforme_restauration")
        try:
            restaurer(fichier, CIBLE)
            assert ecarts(TEST_URL, CIBLE) == []  # chaque table, chaque ligne, même révision
            source = empreinte(TEST_URL)
            assert source["temoin_sauvegarde"] >= 1 and empreinte(CIBLE)["temoin_sauvegarde"] >= 1
            restaure = create_engine(CIBLE)
            try:
                with restaure.begin() as connexion:
                    connexion.execute(
                        text(
                            "INSERT INTO evenement_audit (type_evenement, action) "
                            "VALUES ('DROIT_RGPD', 'TEST_RESTAURATION')"
                        )
                    )
                with pytest.raises(Exception), restaure.begin() as connexion:  # noqa: B017
                    connexion.execute(text("DELETE FROM evenement_audit"))  # reste immuable
            finally:
                restaure.dispose()
        finally:
            supprimer_base("plateforme_restauration")
    finally:
        with moteur.begin() as connexion:
            connexion.execute(text("DROP TABLE temoin_sauvegarde"))


def test_conservation_des_sauvegardes(outils, tmp_path):
    for _ in range(3):
        sauvegarder(TEST_URL, tmp_path, conservation=2)
    assert len(list(tmp_path.glob("autoped-*.dump"))) == 2


def test_echec_de_restauration_signale(outils, tmp_path):
    faux = tmp_path / "faux.dump"
    faux.write_bytes(b"pas une sauvegarde")
    with pytest.raises(RuntimeError, match="pg_restore"):
        restaurer(faux, TEST_URL)

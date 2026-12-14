"""Fixtures pytest : base `plateforme_test` reconstruite depuis Alembic.

La base de développement `autoped_dev` n'est jamais modifiée par les tests.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

# Sprint 16 : la limitation par adresse IP est désactivée pour la suite (toutes les requêtes
# viennent de « testclient ») ; `tests/test_securite.py` la réactive.
os.environ.setdefault("LIMITATION_REQUETES", "non")
# Les tests existants s'inscrivent sans code ; test_verification_email.py l'exige.
os.environ.setdefault("VERIFICATION_EMAIL_OBLIGATOIRE", "non")

from app.config import parametres  # noqa: E402


def _url_avec_base(url: str, base: str) -> str:
    return url.rsplit("/", 1)[0] + "/" + base


TEST_URL = os.getenv("TEST_DATABASE_URL") or _url_avec_base(
    parametres.url_base_donnees, "plateforme_test"
)
ADMIN_URL = _url_avec_base(parametres.url_base_donnees, "postgres")
os.environ["DATABASE_URL"] = TEST_URL

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


def config_alembic(url: str = TEST_URL) -> Config:
    cfg = Config(str(RACINE / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def creer_base(nom: str) -> None:
    """Supprime puis recrée une base (aucune connexion active ne reste)."""
    moteur = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    try:
        with moteur.connect() as connexion:
            connexion.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    f"WHERE datname = '{nom}' AND pid <> pg_backend_pid()"
                )
            )
            connexion.execute(text(f"DROP DATABASE IF EXISTS {nom}"))
            connexion.execute(text(f"CREATE DATABASE {nom}"))
    finally:
        moteur.dispose()


def supprimer_base(nom: str) -> None:
    moteur = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    try:
        with moteur.connect() as connexion:
            connexion.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    f"WHERE datname = '{nom}' AND pid <> pg_backend_pid()"
                )
            )
            connexion.execute(text(f"DROP DATABASE IF EXISTS {nom}"))
    finally:
        moteur.dispose()


@pytest.fixture(scope="session")
def moteur():
    creer_base("plateforme_test")
    command.upgrade(config_alembic(), "head")
    moteur_test = create_engine(TEST_URL)
    yield moteur_test
    moteur_test.dispose()


@pytest.fixture()
def session(moteur):
    with Session(moteur) as session_test:
        yield session_test
        session_test.rollback()


@pytest.fixture()
def client(moteur):
    """Client HTTP de l'API branché sur `plateforme_test` (jamais sur autoped_dev)."""
    from fastapi.testclient import TestClient

    from app.db import obtenir_session
    from app.main import app

    def session_de_test():
        with Session(moteur) as session_api:
            yield session_api

    app.dependency_overrides[obtenir_session] = session_de_test
    with TestClient(app) as client_test:
        yield client_test
    app.dependency_overrides.pop(obtenir_session, None)


@pytest.fixture()
def nouveau_client(client):
    """Fabrique un client HTTP par utilisateur : chacun garde son propre cookie de session."""
    from fastapi.testclient import TestClient

    from app.main import app

    clients = []

    def fabriquer():
        client_utilisateur = TestClient(app)
        clients.append(client_utilisateur)
        return client_utilisateur

    yield fabriquer
    for client_utilisateur in clients:
        client_utilisateur.close()


class BoiteCourriel:
    """Remplace l'envoi d'e-mails : les messages sont gardés pour les tests."""

    def __init__(self):
        self.envoyes = []

    def envoyer(self, courriel):
        self.envoyes.append(courriel)


@pytest.fixture()
def boite_courriel():
    from app.main import app
    from app.services.courriel import envoi_courriel

    boite = BoiteCourriel()
    app.dependency_overrides[envoi_courriel] = lambda: boite
    yield boite
    app.dependency_overrides.pop(envoi_courriel, None)

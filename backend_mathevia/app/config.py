"""Paramètres de l'application, lus depuis les variables d'environnement.

En Sprint 0, une classe dataclass suffit ; `pydantic-settings` pourra être
introduit plus tard si la configuration devient plus complexe.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Le fichier .env est ignoré par Git : jamais de mot de passe dans le code.
load_dotenv()


@dataclass(frozen=True)
class Parametres:
    nom_application: str = os.getenv("APP_NAME", "AutoPed")
    environnement: str = os.getenv("ENVIRONNEMENT", "developpement")
    url_base_donnees: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/autoped_dev",
    )
    url_base_donnees_test: str = os.getenv(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test",
    )


parametres = Parametres()

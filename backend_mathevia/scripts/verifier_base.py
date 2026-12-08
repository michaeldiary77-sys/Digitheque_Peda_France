"""Vérifie la connexion à PostgreSQL (étape 1 du Sprint 0).

Usage, depuis le dossier backend_mathevia avec l'environnement virtuel actif :
    python scripts/verifier_base.py
ou :
    python -m scripts.verifier_base

Ce script ne crée aucune table : il prouve seulement que la base vide est joignable.
"""

import sys
from pathlib import Path

# En lançant un fichier situé dans scripts/, Python met scripts/ en tête de
# sys.path. On ajoute la racine du backend pour pouvoir importer le paquet app.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text

from app.config import parametres


def main() -> None:
    moteur = create_engine(
        parametres.url_base_donnees,
        connect_args={"connect_timeout": 5},
    )
    with moteur.connect() as connexion:
        version = connexion.execute(text("SELECT version()")).scalar_one()
    print("Connexion PostgreSQL OK :", version)


if __name__ == "__main__":
    main()

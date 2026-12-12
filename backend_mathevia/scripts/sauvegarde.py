"""Sauvegarde et restauration PostgreSQL (Sprint 16, T-S16-06, ADR-25).

    python -m scripts.sauvegarde sauvegarder [dossier]     # format personnalisé pg_dump
    python -m scripts.sauvegarde restaurer FICHIER URL_CIBLE
    python -m scripts.sauvegarde verifier URL_CIBLE          # compare avec DATABASE_URL

- Le mot de passe passe par la variable PGPASSWORD du processus enfant : il n'apparaît
  ni dans la ligne de commande (visible par `ps`) ni dans la sortie.
- Les sauvegardes sont nommées `autoped-AAAAMMJJ-HHMMSS.dump` ; seules les
  `SAUVEGARDE_CONSERVATION` plus récentes sont gardées (14 par défaut).
- `pg_dump` doit être de la même version majeure que le serveur (ou plus récent).
  `PG_BIN` désigne au besoin le dossier des binaires (`/usr/lib/postgresql/18/bin`).
- La vérification compare, table par table, le nombre de lignes et la révision Alembic :
  une restauration n'est « réussie » que si tout est identique.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

DOSSIER_DEFAUT = Path(os.getenv("SAUVEGARDE_DOSSIER", "sauvegardes"))
CONSERVATION = int(os.getenv("SAUVEGARDE_CONSERVATION", "14"))


def binaire(nom: str) -> str:
    dossier = os.getenv("PG_BIN")
    return str(Path(dossier) / nom) if dossier else nom


def connexion_libpq(url: str) -> tuple[list[str], dict[str, str]]:
    """Options de connexion pour pg_dump / pg_restore et environnement (mot de passe)."""
    adresse = make_url(url)
    options = [
        f"--host={adresse.host or 'localhost'}",
        f"--port={adresse.port or 5432}",
        f"--username={adresse.username or 'postgres'}",
        f"--dbname={adresse.database}",
    ]
    environnement = dict(os.environ)
    if adresse.password:
        environnement["PGPASSWORD"] = adresse.password
    return options, environnement


def executer(commande: list[str], environnement: dict[str, str]) -> None:
    resultat = subprocess.run(commande, env=environnement, capture_output=True, text=True)
    if resultat.returncode != 0:
        raise RuntimeError(f"{Path(commande[0]).name} a échoué : {resultat.stderr.strip()}")


def sauvegarder(url: str, dossier: Path = DOSSIER_DEFAUT, conservation: int = CONSERVATION) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"autoped-{datetime.now(UTC):%Y%m%d-%H%M%S-%f}.dump"
    options, environnement = connexion_libpq(url)
    executer(
        [
            binaire("pg_dump"),
            "--format=custom",
            "--no-owner",
            "--no-privileges",
            *options,
            f"--file={fichier}",
        ],
        environnement,
    )
    anciennes = sorted(dossier.glob("autoped-*.dump"))[:-conservation]
    for ancienne in anciennes:
        ancienne.unlink()
    return fichier


def restaurer(fichier: Path, url_cible: str) -> None:
    """Restaure dans une base existante (vide de préférence) ; remplace les objets."""
    options, environnement = connexion_libpq(url_cible)
    executer(
        [
            binaire("pg_restore"),
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "--exit-on-error",
            *options,
            str(fichier),
        ],
        environnement,
    )


def empreinte(url: str) -> dict[str, int | str]:
    """Nombre de lignes par table et révision Alembic."""
    moteur = create_engine(url)
    try:
        tables = sorted(inspect(moteur).get_table_names())
        with moteur.connect() as connexion:
            resultat: dict[str, int | str] = {
                table: connexion.scalar(text(f'SELECT count(*) FROM "{table}"')) for table in tables
            }
            resultat["revision_alembic"] = connexion.scalar(
                text("SELECT version_num FROM alembic_version")
            )
        return resultat
    finally:
        moteur.dispose()


def ecarts(source: str, cible: str) -> list[str]:
    a, b = empreinte(source), empreinte(cible)
    return [
        f"{cle} : {a.get(cle)} ≠ {b.get(cle)}" for cle in sorted(a | b) if a.get(cle) != b.get(cle)
    ]


def main(arguments: list[str]) -> int:
    from app.config import parametres

    if not arguments or arguments[0] not in {"sauvegarder", "restaurer", "verifier"}:
        print(__doc__)
        return 2
    action = arguments[0]
    if action == "sauvegarder":
        dossier = Path(arguments[1]) if len(arguments) > 1 else DOSSIER_DEFAUT
        print(f"Sauvegarde : {sauvegarder(parametres.url_base_donnees, dossier)}")
    elif action == "restaurer":
        restaurer(Path(arguments[1]), arguments[2])
        print("Restauration terminée.")
    else:
        differences = ecarts(parametres.url_base_donnees, arguments[1])
        print("Restauration conforme." if not differences else "\n".join(differences))
        return 1 if differences else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

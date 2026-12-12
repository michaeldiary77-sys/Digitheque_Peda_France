"""Mesure des temps de réponse (Sprint 16, T-S16-08, ADR-25).

Contre un serveur démarré (recette, préproduction) :

    python -m scripts.mesure_temps --url http://localhost:8000 --repetitions 50

Sans serveur, en processus (client de test FastAPI, base de DATABASE_URL) :

    python -m scripts.mesure_temps --en-processus

Les mesures connectées utilisent MESURE_EMAIL et MESURE_MOT_DE_PASSE (jamais affichés) ; sans
eux, seules les routes publiques sont mesurées. Le script compare p95 aux seuils de
`SEUILS_MS` et sort en erreur (code 1) si un seuil est dépassé. La limitation des requêtes du
serveur mesuré doit être relâchée (LIMITATION_REQUETES=non) pendant la mesure.
"""

from __future__ import annotations

import argparse
import math
import os
import statistics
import time
from dataclasses import dataclass

#: Seuils provisoires (p95, millisecondes) à valider en atelier T-S16-01.
SEUILS_MS = {"lecture": 300.0, "recherche": 500.0, "connexion": 1000.0}

PUBLIQUES = [
    ("lecture", "GET", "/sante"),
    ("lecture", "GET", "/referentiel"),
    ("lecture", "GET", "/offres"),
    ("lecture", "GET", "/ressources"),
    ("recherche", "GET", "/ressources?q=fraction"),
]
CONNECTEES = [
    ("lecture", "GET", "/profil"),
    ("lecture", "GET", "/souscriptions"),
    ("lecture", "GET", "/factures"),
]


@dataclass(frozen=True)
class Mesure:
    categorie: str
    route: str
    n: int
    p50: float
    p95: float
    maximum: float
    erreurs: int

    @property
    def seuil(self) -> float:
        return SEUILS_MS[self.categorie]

    @property
    def conforme(self) -> bool:
        return self.erreurs == 0 and self.p95 <= self.seuil


def centile(valeurs: list[float], rang: float) -> float:
    """Centile par la méthode du rang le plus proche (pas d'interpolation)."""
    if not valeurs:
        raise ValueError("aucune valeur")
    triees = sorted(valeurs)
    return triees[max(0, math.ceil(rang / 100 * len(triees)) - 1)]


def resumer(categorie: str, route: str, durees: list[float], erreurs: int) -> Mesure:
    return Mesure(
        categorie,
        route,
        len(durees),
        round(statistics.median(durees), 1),
        round(centile(durees, 95), 1),
        round(max(durees), 1),
        erreurs,
    )


def chronometrer(client, methode: str, route: str, repetitions: int, **options):
    durees, erreurs = [], 0
    for _ in range(repetitions):
        debut = time.perf_counter()
        reponse = client.request(methode, route, **options)
        durees.append((time.perf_counter() - debut) * 1000)
        if reponse.status_code >= 400:
            erreurs += 1
    return durees, erreurs


def mesurer(client, repetitions: int, email: str | None, mot_de_passe: str | None):
    mesures = []
    for categorie, methode, route in PUBLIQUES:
        mesures.append(
            resumer(categorie, route, *chronometrer(client, methode, route, repetitions))
        )
    if email and mot_de_passe:
        identifiants = {"email": email, "mot_de_passe": mot_de_passe}
        # Peu de connexions : chaque échec compte pour le verrouillage du compte.
        n = min(repetitions, 5)
        durees, erreurs = chronometrer(client, "POST", "/auth/connexion", n, json=identifiants)
        mesures.append(resumer("connexion", "/auth/connexion", durees, erreurs))
        for categorie, methode, route in CONNECTEES:
            mesures.append(
                resumer(categorie, route, *chronometrer(client, methode, route, repetitions))
            )
    return mesures


def rapport(mesures: list[Mesure]) -> str:
    lignes = [
        "| Route | Catégorie | n | p50 (ms) | p95 (ms) | max (ms) | Seuil p95 | Erreurs "
        "| Verdict |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for m in mesures:
        verdict = "conforme" if m.conforme else "HORS SEUIL"
        lignes.append(
            f"| `{m.route}` | {m.categorie} | {m.n} | {m.p50} | {m.p95} | {m.maximum} | "
            f"{m.seuil:.0f} | {m.erreurs} | {verdict} |"
        )
    return "\n".join(lignes)


def main() -> None:
    analyse = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyse.add_argument("--url", default="http://localhost:8000")
    analyse.add_argument("--repetitions", type=int, default=30)
    analyse.add_argument("--en-processus", action="store_true")
    args = analyse.parse_args()
    email, mot_de_passe = os.getenv("MESURE_EMAIL"), os.getenv("MESURE_MOT_DE_PASSE")
    if args.en_processus:
        os.environ.setdefault("LIMITATION_REQUETES", "non")
        from fastapi.testclient import TestClient

        from app.main import app

        with TestClient(app) as client:
            client.get("/sante")  # échauffement
            mesures = mesurer(client, args.repetitions, email, mot_de_passe)
    else:
        import httpx

        with httpx.Client(base_url=args.url, timeout=10) as client:
            client.get("/sante")
            mesures = mesurer(client, args.repetitions, email, mot_de_passe)
    print(rapport(mesures))
    if not all(m.conforme for m in mesures):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

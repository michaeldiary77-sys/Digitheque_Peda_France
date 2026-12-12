"""Exporte le contrat d'API (Sprint 16, T-S16-10, ADR-25).

    python -m scripts.export_openapi

Écrit `docs/openapi.json` (OpenAPI 3, trié, stable) et `docs/API_ROUTES.md` (index des
routes par thème). Un test échoue si ces fichiers ne correspondent plus au code : après
avoir ajouté ou modifié une route, relancer ce script et committer les deux fichiers.
"""

from __future__ import annotations

import json
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CONTRAT = RACINE / "docs" / "openapi.json"
INDEX = RACINE / "docs" / "API_ROUTES.md"
METHODES = ("get", "post", "put", "patch", "delete")


def contrat() -> dict:
    from app.main import app

    return app.openapi()


def en_json(schema: dict) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def index_routes(schema: dict) -> str:
    themes: dict[str, list[str]] = {}
    for chemin, operations in sorted(schema["paths"].items()):
        for methode in METHODES:
            if methode in operations:
                operation = operations[methode]
                theme = (operation.get("tags") or ["divers"])[0]
                resume = operation.get("summary", "").replace("|", "\\|")
                themes.setdefault(theme, []).append(
                    f"| `{methode.upper()}` | `{chemin}` | {resume} |"
                )
    total = sum(len(lignes) for lignes in themes.values())
    morceaux = [
        "# Index des routes de l'API AutoPed",
        "",
        "Fichier généré par `python -m scripts.export_openapi` : ne pas le modifier à la main.",
        f"Contrat complet : [`openapi.json`](openapi.json). {total} opérations.",
    ]
    for theme in sorted(themes):
        morceaux += ["", f"## {theme}", "", "| Méthode | Route | Résumé |", "|---|---|---|"]
        morceaux += themes[theme]
    return "\n".join(morceaux) + "\n"


def main() -> None:
    schema = contrat()
    CONTRAT.write_text(en_json(schema), encoding="utf-8")
    INDEX.write_text(index_routes(schema), encoding="utf-8")
    print(f"{CONTRAT.relative_to(RACINE)} et {INDEX.relative_to(RACINE)} écrits.")


if __name__ == "__main__":
    main()

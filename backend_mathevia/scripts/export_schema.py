r"""Génère docs/SCHEMA_SQL_GENERE.md depuis la base PostgreSQL réelle.

Le document de référence reste `docs/SCHEMA_RELATIONNEL.md` (diagramme Mermaid).
Ce script produit un inventaire SQL vérifiable après `alembic upgrade head`.

Usage (depuis backend_mathevia, base de test recommandée) :

    $env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test"
    .\.venv\Scripts\python.exe scripts\export_schema.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from sqlalchemy import create_engine, inspect, text  # noqa: E402

from app.config import parametres  # noqa: E402

SORTIE = RACINE / "docs" / "SCHEMA_SQL_GENERE.md"
TABLES_IGNOREES = {"alembic_version"}


def lister_enums(connexion) -> dict[str, list[str]]:
    lignes = connexion.execute(
        text(
            "SELECT t.typname, e.enumlabel "
            "FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid "
            "ORDER BY t.typname, e.enumsortorder"
        )
    )
    enums: dict[str, list[str]] = {}
    for nom, valeur in lignes:
        enums.setdefault(nom, []).append(valeur)
    return enums


def types_exacts(connexion) -> dict[tuple[str, str], str]:
    lignes = connexion.execute(
        text(
            "SELECT table_name, column_name, "
            "CASE WHEN data_type = 'USER-DEFINED' THEN udt_name ELSE data_type END "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public'"
        )
    )
    return {(table, colonne): type_ for table, colonne, type_ in lignes}


def main() -> None:
    moteur = create_engine(parametres.url_base_donnees)
    inspecteur = inspect(moteur)
    with moteur.connect() as connexion:
        enums = lister_enums(connexion)
        types = types_exacts(connexion)

    lignes: list[str] = [
        "# Schéma SQL généré — zone 1 (Sprint 1)",
        "",
        "> Fichier généré par `python scripts/export_schema.py`. Ne pas éditer à la main.",
        "> Source : base PostgreSQL après `alembic upgrade head`.",
        "",
        "## Tables",
        "",
    ]

    for nom_table in sorted(inspecteur.get_table_names()):
        if nom_table in TABLES_IGNOREES:
            continue
        lignes.append(f"### `{nom_table}`")
        lignes.append("")
        lignes.append("| Colonne | Type | NULL | Défaut |")
        lignes.append("| --- | --- | --- | --- |")
        for colonne in inspecteur.get_columns(nom_table):
            nullable = "oui" if colonne["nullable"] else "non"
            defaut = colonne.get("default") or ""
            type_ = types.get((nom_table, colonne["name"]), str(colonne["type"]))
            lignes.append(f"| `{colonne['name']}` | `{type_}` | {nullable} | {defaut} |")

        pks = inspecteur.get_pk_constraint(nom_table).get("constrained_columns") or []
        if pks:
            lignes.append("")
            lignes.append(f"**Clé primaire :** `{', '.join(pks)}`")

        for fk in inspecteur.get_foreign_keys(nom_table):
            colonnes = ", ".join(fk["constrained_columns"])
            cible = ", ".join(fk["referred_columns"])
            regle = fk.get("options", {}).get("ondelete", "")
            suffixe = f" (ON DELETE {regle})" if regle else ""
            lignes.append(
                f"**Clé étrangère :** `{colonnes}` → `{fk['referred_table']}.{cible}`{suffixe}"
            )

        for uq in inspecteur.get_unique_constraints(nom_table):
            lignes.append(f"**Unique :** `{', '.join(uq['column_names'])}` ({uq['name']})")

        for ck in inspecteur.get_check_constraints(nom_table):
            lignes.append(f"**CHECK :** `{ck['name']}` — `{ck['sqltext']}`")

        for index in inspecteur.get_indexes(nom_table):
            colonnes = ", ".join(index["column_names"])
            lignes.append(f"**Index :** `{index['name']}` sur `{colonnes}`")

        lignes.append("")

    if enums:
        lignes.append("## Types ENUM")
        lignes.append("")
        for nom, valeurs in sorted(enums.items()):
            lignes.append(f"- `{nom}` : {', '.join(f'`{v}`' for v in valeurs)}")
        lignes.append("")

    SORTIE.write_text("\n".join(lignes), encoding="utf-8")
    print(f"Schéma écrit dans {SORTIE}")


if __name__ == "__main__":
    main()

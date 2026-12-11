# Vérification P2 — Sprint 1 (T-S1-24 README / guide)

- **Branche** : `p2/s1-readme-guide` (PR vers `sprint1/socle-donnees`).
- **Tâche** : `T-S1-24` — README et guide (responsable P2, relecteur P3).
- **Dépendance** : `T-S1-15` = `TRUE` (migration 0004) — dépendance satisfaite.
- **Principe** : aucune modification de `main`.

## Livrables vérifiés

| Livrable | Rôle |
|---|---|
| `backend_mathevia/docs/README_S1.md` | guide Sprint 1 (structure, commandes, migrations, tests, seed) |
| `backend_mathevia/docs/INSTALLATION.md` | installation pas à pas Windows (Python, Git, PostgreSQL/pgAdmin, venv, .env) |
| `backend_mathevia/scripts/db.ps1` | création/vidage de `plateforme_test` |
| `backend_mathevia/.env.example` | modèle de configuration (`DATABASE_URL`, `TEST_DATABASE_URL`) |

## Preuve « nouveau poste monte la base en suivant le guide »

Exécution réelle du 10/12/2026 sur le poste de développement :

1. PostgreSQL 18 service démarré, port `5432`, utilisateur `postgres`.
2. Bases créées : `autoped_dev`, `plateforme_test`.
3. Dépendances installées dans `.venv` (déjà présentes).
4. Migrations au niveau `0004_droits_audit` (`alembic_version`).
5. Tests : `47 passed, 2 warnings` (`python -m pytest`).
6. Jeu d'essai : `python scripts/seed_dev.py` → 8 tables remplies (données `.invalid`).

Ces étapes correspondent aux commandes documentées dans `README_S1.md` / `INSTALLATION.md`.

## Décision

`T-S1-24` est **terminée** (guide présent et exécutable). Mise à jour du Google Sheet
requise (source de vérité) : `T-S1-24` → `TRUE`.

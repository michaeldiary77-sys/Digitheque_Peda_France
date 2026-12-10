# Contribution P1 — vérification et outillage du Sprint 1

- **Auteur** : P1
- **Branche** : `p1/adr00-et-schema`, créée depuis `sprint1/socle-donnees`
- **Objet** : compléter le socle du Sprint 1 sans dupliquer le backend existant.

## Constat de départ

Le Sprint 1 est déjà livré sur la branche `sprint1/socle-donnees` :

- 8 tables, 46 colonnes, 8 clés étrangères, 4 migrations chaînées ;
- 47 tests et CI verte le 03/12/2026 ;
- la migration `0001_utilisateur` (tâche **T-S1-08**) est présente et testée.

Cette branche n'ajoute donc pas une deuxième implémentation : elle apporte les éléments
manquants repérés pendant la relecture.

## Apports

| Apport | Fichier | Raison |
| --- | --- | --- |
| ADR-00 : plan de sprints retenu (17 sprints, sans IA) | `docs/adr/ADR-00-plan-sprints.md` | Le dossier `info/` proposait 12 sprints avec IA ou 17 sans IA ; la décision de l'équipe n'était pas tracée dans un ADR |
| Générateur d'inventaire SQL | `scripts/export_schema.py` | Vérifier le schéma réellement appliqué (colonnes, FK, CHECK, index, ENUM) sans pgAdmin |
| Inventaire généré | `docs/SCHEMA_SQL_GENERE.md` | Preuve lisible du schéma après `alembic upgrade head` |
| Correction documentaire | `docs/README_S1.md` | Le README annonçait 13 CHECK ; les migrations et le dictionnaire en contiennent **11** |

## Vérifications réalisées

- Inventaire généré depuis une base migrée : **8 tables, 46 colonnes, 8 FK, 11 CHECK, 3 UNIQUE**.
- Noms des contraintes et types conformes au `DICTIONNAIRE_DONNEES_V2.md`.
- CI de la branche `sprint1/socle-donnees` : succès du 03/12/2026 (47 tests).
- Script vérifié avec Ruff 0.17.6 (configuration du projet).

## Commande de reproduction

Depuis `backend_mathevia`, après `alembic upgrade head` :

```powershell
$env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test"
.\.venv\Scripts\python.exe scripts\export_schema.py
```

Le fichier `docs/SCHEMA_SQL_GENERE.md` est alors régénéré.

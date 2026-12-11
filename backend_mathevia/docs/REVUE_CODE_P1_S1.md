# Revue de code P1 - Sprint 1 (T-S1-25)

- **Date** : 2026-12-11
- **Rôle** : P1 (relecteur / auteur selon tâche)
- **Périmètre** : revue du socle Sprint 1 mergé sur `sprint1/socle-donnees` (PR #1 à #4) + contrôle de cohérence avant intégration dans `main`.

## Contexte vérifié

- Branche de référence : `sprint1/socle-donnees` (HEAD `c466196`).
- PR mergées : #1 (P1, ADR-00 + inventaire SQL), #2 (P3, vérification), #3 (P3, clôture T-S1-19/23), #4 (P2/P3, preuve T-S1-24).
- CI GitHub Actions verte sur les PR/runs vérifiés.
- Exécution locale de référence (session précédente) : `alembic upgrade head`, `pytest` 62 passed sur la copie locale de travail ; la branche équipe porte 47 tests (suite équipe) verts en CI.

## Revue P1

| Élément | Résultat | Note |
| --- | --- | --- |
| Migrations 0001-0004 | OK | Chaîne unique (`0001_utilisateur` -> `0002_consentements` -> `0003_session_jeton` -> `0004_droits_audit`), `down_revision` cohérent, `downgrade` présent. |
| Modèles SQLAlchemy | OK | 8 tables alignées sur le dictionnaire v2 (UUID, TIMESTAMPTZ, ENUM natifs, CHECK, FK). |
| Sécurité / RGPD | OK | Pas de secret en clair : `mot_de_passe_hash`, `jeton_hash`, `valeur_hash`. E-mails normalisés en minuscules. `ON DELETE RESTRICT` sur tables de preuve, `CASCADE` limité session/jeton. |
| Tests | OK | Couverture schéma, contraintes, migrations down/up, seed `.invalid`, non-régression santé. |
| Seed | OK | Données fictives `.invalid` uniquement, aucune donnée réelle. |
| CI | OK | Ruff + format + `alembic upgrade head` + pytest sur PostgreSQL. |
| Docs | OK | ADR-00 à ADR-10, dictionnaire, schéma relationnel, schéma SQL généré, guide d'installation, README S1. |

## Points de vigilance (non bloquants)

- `main` est encore sur le README initial (histoires Git non liées) : l'intégration doit passer par une PR explicite.
- La branche `feature/US-S1-03-tests-utilisateur` est une implémentation parallèle à la racine (historique sans ancêtre commun) : ne pas la fusionner telle quelle, elle remplacerait `backend_mathevia/`.
- T-S1-25 requiert la revue de P1, P2, P3 et P4. P2 et P3 ont tracé leur revue/vérification ; cette note trace la revue P1. La revue P4 reste à confirmer par P4.

## Décision P1

Le socle Sprint 1 est **acceptable pour intégration dans `main`** via PR (revue P1). Les validations humaines restantes (confirmation revue P4, signatures PO/juriste si exigées) sont à consigner hors code.

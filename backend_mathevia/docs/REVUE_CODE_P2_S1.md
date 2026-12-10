# Revue de code P2 — Sprint 1 (T-S1-25)

**Date** : 2026-12-10  
**Rôle** : P2 (réviseur / auteur selon tâche)  
**Périmètre revu** : livrables Sprint 1 P2 + points de contrôle transverses (sans modifier les tâches des autres personnes)

## Contexte vérifié

- Branche : `sprint1/socle-donnees` (HEAD local `64e2258`).
- PR ouverte : #1 `p1/adr00-et-schema` -> `sprint1/socle-donnees` (auteur P1).
- Contrôle local exécuté : `ruff check .` OK, `ruff format --check .` OK (51 fichiers).
- Tests pytest non exécutés à terme dans cet environnement local (base PostgreSQL de test non accessible / erreurs de connexion). La CI GitHub Actions est configurée pour lancer ruff + migrations + pytest sur Postgres 18.

## Revue des livrables P2

| Tâche | Livrable | Résultat revue | Note |
|---|---|---|---|
| T-S1-02 | `backend_mathevia/docs/adr/ADR-01` à `ADR-10` | OK | 10 ADR présents, cohérents avec dictionnaire v2 et migrations. |
| T-S1-07 | `app/models/base.py`, `enums.py`, `utilisateur.py` | OK | 9 colonnes + 4 CHECK + enum/valeur par défaut conformes au dictionnaire. |
| T-S1-15 | `migrations/versions/0004_droits_audit.py` | OK | Chaînée après 0003, une seule tête (`0004_droits_audit`), FK `ON DELETE RESTRICT`, 9 valeurs enum audit, CHECK traitement RGPD. |
| T-S1-22 | `.github/workflows/ci.yml` | OK | Python 3.14 + Postgres 18, ruff check/format, `alembic upgrade head`, `pytest` avec `TEST_DATABASE_URL` dédié. |
| T-S1-24 | `backend_mathevia/docs/README_S1.md` (+ docs associées) | OK avec point de synchro | README S1 complet. Attention : PR #1 modifie aussi README_S1 (correction CHECK 13→11) ; réconcilier avant merge pour éviter conflit. |
| T-S1-29 | modèle `RefusConsentementRGPD` | OK | Table anonyme 2 colonnes, sans FK, conforme H27/Q-08. |

## Revue transversale (lecture P2, sans reprise des tâches autres)

- **Chaîne migrations** : 0001 → 0002 → 0003 → 0004, une seule tête attendue. Conforme.
- **RGPD/sécurité** : pas de secret en clair (hash/empreintes uniquement), e-mails normalisés minuscules, `ON DELETE RESTRICT` sur tables de preuve, `CASCADE` limité session/jeton.
- **Tests** : couverture présente (schéma, contraintes, migration down/up, seed `.invalid`, non-régression santé).
- **Docs de clôture** : `CLOTURE_S1.md` / `DECISIONS_S1.md` identifient correctement les validations humaines restantes (Q-06/Q-08/Q-24/Q-25/Q-26, signatures, démo pgAdmin).

## Points à traiter (équipe / coordination)

1. **PR #1** : revue fonctionnelle OK côté périmètre (ADR-00 + inventaire SQL + correction README). À fusionner après résolution du conflit potentiel sur `docs/README_S1.md`.
2. **T-S1-25** : consigner les revues des autres PR/commits dans le canal d’équipe (ou PR comments) ; cette note trace la revue P2.
3. **Validation humaine** : signatures PO/juriste/atelier et démo pgAdmin restent à faire (hors code).
4. **Sheet backlog** : mettre à jour les statuts réels avec preuves (commit/CI/PR) — le sheet exporté est en retard sur le dépôt.

## Conclusion P2

Les livrables P2 du Sprint 1 sont techniquement en place et cohérents avec le dictionnaire v2 / ADR / migrations. Aucun correctif code P2 supplémentaire requis à cette étape ; le reste dépend de la synchronisation GitHub (merge PR #1) et des validations humaines.

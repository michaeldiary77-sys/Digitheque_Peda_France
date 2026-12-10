# Vérification P3 — Sprint 1 (zone 1)

- **Branche** : `p3/sprint1-verification`, créée depuis `origin/main` (`e56c1a6`).
- **Portée** : les 5 tâches dont P3 est responsable et qui étaient encore à `FALSE`
  dans le Google Sheet : `T-S1-11`, `T-S1-12`, `T-S1-19`, `T-S1-23`, `T-S1-25`.
- **Principe** : aucune modification de `main`. Ce document sert de preuve pour la revue
  et pour la mise à jour du backlog.

## Synthèse

| Tâche | Livrable attendu | Preuve principale | Statut proposé |
|---|---|---|---|
| `T-S1-11` | Migration 0002 : 3 tables de consentement | `migrations/versions/0002_consentements.py` + 13 tests | **Terminé** |
| `T-S1-12` | Tests des consentements | `tests/test_consentements.py` (13 tests) | **Terminé** |
| `T-S1-19` | Script de jeu d'essai | `scripts/seed_dev.py` + `tests/test_seed.py` | **Terminé** |
| `T-S1-23` | Schéma relationnel | `docs/SCHEMA_RELATIONNEL.md` | **Terminé** |
| `T-S1-25` | Revues de code (P1–P4, 1 h chacun) | 1 PR ouverte, aucune revue enregistrée | **À faire (humain)** |

## Environnement et preuves d'exécution

- Python `3.14.6`, environnement `.venv` de `backend_mathevia`.
- `ruff 0.17.6` : `ruff check .` → « All checks passed! » ;
  `ruff format --check .` → « 48 files already formatted ».
- `pytest 9.2.0` : **47 tests collectés**, répartis ainsi :

| Fichier | Tests |
|---|---:|
| `tests/test_consentements.py` | 13 |
| `tests/test_utilisateur.py` | 11 |
| `tests/test_session.py` | 7 |
| `tests/test_rgpd_audit.py` | 7 |
| `tests/test_schema.py` | 4 |
| `tests/test_sante.py` | 3 |
| `tests/test_migrations.py` | 1 |
| `tests/test_seed.py` | 1 |
| **Total** | **47** |

- **Run de référence du 08/12/2026** (commit `64e2258`, même code que `main`) :
  `47 passed, 2 warnings in 35.50s`.
- **Ré-exécution du 10/12/2026** : bloquée par un incident Windows PostgreSQL
  (`0xC0000142` puis `could not reserve shared memory region`, erreur 487), avant
  toute assertion. Les erreurs observées sont des erreurs de connexion, pas des
  échecs fonctionnels. Voir « Limite connue » plus bas.

## Détail par tâche

### T-S1-11 — Migration 0002 consentements

Fichier : `backend_mathevia/migrations/versions/0002_consentements.py`.

- Crée les 3 tables exigées : `consentement_rgpd`, `refus_consentement_rgpd`,
  `consentement_parental`.
- `ENUM statut_consentement_parental` à 3 valeurs : `EN_ATTENTE`, `CONFIRME`, `REFUSE`.
- `CHECK` sur `consentement_rgpd.decision` (toujours vrai) :
  `ck_consentement_rgpd_decision_vraie`.
- `CHECK` sur la date de décision :
  `ck_consentement_parental_date_si_decision`
  (`statut = 'EN_ATTENTE' OR date_decision IS NOT NULL`).
- `CHECK` email parent en minuscules et parent différent de l'utilisateur.
- Clés étrangères `ON DELETE RESTRICT` (hypothèse Q-06 documentée).
- `downgrade()` supprime les 3 tables, les index et le type ENUM.
- Preuve fonctionnelle : 13 tests dans `tests/test_consentements.py`.

### T-S1-12 — Tests des consentements

Fichier : `backend_mathevia/tests/test_consentements.py` (13 tests).

Couvre notamment : utilisateur obligatoire, décision fausse interdite, historique de
plusieurs lignes, date par défaut, refus anonyme à exactement 2 colonnes et sans clé
étrangère, consentement parental en attente/refusé/confirmé, parent différent,
email en minuscules, parent nul ou lié.

### T-S1-19 — Script de jeu d'essai

Fichier : `backend_mathevia/scripts/seed_dev.py`.

- `TABLES` contient bien les 8 tables de la zone 1.
- Les emails utilisent le domaine réservé `.invalid`.
- Aucun secret en clair : hash Argon2id factice et empreintes SHA-256.
- Preuve : `tests/test_seed.py` vérifie 8 tables non vides, uniquement des adresses
  `.invalid` et l'absence de mot de passe en clair.

### T-S1-23 — Schéma relationnel

Fichier : `backend_mathevia/docs/SCHEMA_RELATIONNEL.md`.

- 8 tables, 46 colonnes.
- Diagramme ER Mermaid complet.
- Clés étrangères et règles `ON DELETE` documentées (`RESTRICT` pour les preuves RGPD,
  `CASCADE` pour les données techniques).
- Types ENUM natifs listés.
- Les 11 tables de profil de l'annexe A sont explicitement renvoyées au Sprint 2.

### T-S1-25 — Revues de code

- Une seule PR est actuellement ouverte : **PR #1**
  (`p1/adr00-et-schema`, correction du README S1).
- Aucune trace de revue formelle (commentaire d'approbation, checklist signée) n'est
  disponible dans le dépôt.
- Cette tâche ne peut donc **pas** être marquée terminée automatiquement : elle relève
  d'une validation humaine de P1, P2, P3 et P4.

Checklist proposée avant clôture :

- [ ] Relire la PR #1 et y laisser une revue explicite.
- [ ] Vérifier que chaque demande de fusion du Sprint 1 a au moins un relecteur.
- [ ] Signer la ligne `T-S1-25` dans le Google Sheet.

## Mise à jour du Google Sheet

Le Google Sheet reste la source de vérité. L'agent n'a pas d'accès API Google :
les bascules suivantes sont à faire manuellement.

| `id_tache` | Statut actuel | Statut proposé |
|---|---|---|
| `T-S1-11` | `FALSE` | `TRUE` |
| `T-S1-12` | `FALSE` | `TRUE` |
| `T-S1-19` | `FALSE` | `TRUE` |
| `T-S1-23` | `FALSE` | `TRUE` |
| `T-S1-25` | `FALSE` | `FALSE` (revue humaine à faire) |

## Limite connue (environnement, hors code)

Le service PostgreSQL local est configuré sur le port **5317** (et non 5432) et son
mot de passe n'est pas `postgres`. Surtout, **pgAdmin 4 écoute aussi sur le port 5317**
(`python.exe` de `pgAdmin 4`), ce qui empêche PostgreSQL de démarrer tant que ce port
est occupé. Il faut remettre PostgreSQL sur `5432` (ou déplacer pgAdmin) dans
`postgresql.conf`.

Le 10/12/2026, un cluster temporaire a par ailleurs échoué avec l'erreur Windows
`0xC0000142` / `could not reserve shared memory region` (erreur 487), un incident connu
lié à l'ASLR et à la mémoire partagée. Le run de référence du 08/12/2026 reste valable :
le code n'a pas changé entre-temps.

Pour rejouer les tests dès que PostgreSQL fonctionne :

```powershell
cd backend_mathevia
.\.venv\Scripts\activate
$env:DATABASE_URL="postgresql+psycopg://<user>:<mot_de_passe>@localhost:5317/autoped_dev"
$env:TEST_DATABASE_URL="postgresql+psycopg://<user>:<mot_de_passe>@localhost:5317/plateforme_test"
python -m pytest
```

# Vérification P3 — Sprint 1 (zone 1)

- **Branche** : `p3/sprint1-verification`, ouverte en PR vers `sprint1/socle-donnees`.
- **Portée** : les 5 tâches dont P3 est responsable et qui étaient encore à `FALSE`
  dans le Google Sheet : `T-S1-11`, `T-S1-12`, `T-S1-19`, `T-S1-23`, `T-S1-25`.
- **Principe** : aucune modification de `main`. Ce document sert de preuve pour la revue
  et pour la mise à jour du backlog.
- **Règle de dépendance** : une tâche P3 n'est validée que si **toutes** ses tâches
  amont sont déjà à `TRUE` dans le Google Sheet. Sinon elle reste `FALSE` en attendant
  le développeur responsable de la tâche amont.

## Synthèse

| Tâche | Livrable attendu | Preuve principale | Statut Sheet | Statut proposé |
|---|---|---|---|---|
| `T-S1-11` | Migration 0002 : 3 tables de consentement | `migrations/versions/0002_consentements.py` + 13 tests | `TRUE` | **Terminé** |
| `T-S1-12` | Tests des consentements | `tests/test_consentements.py` (13 tests) | `TRUE` | **Terminé** |
| `T-S1-19` | Script de jeu d'essai | `scripts/seed_dev.py` + `tests/test_seed.py` | `FALSE` | **En attente de `T-S1-15`** (P2) |
| `T-S1-23` | Schéma relationnel | `docs/SCHEMA_RELATIONNEL.md` | `FALSE` | **En attente de `T-S1-15`** (P2) |
| `T-S1-25` | Revues de code (P1–P4, 1 h chacun) | 1 PR ouverte, aucune revue enregistrée | `FALSE` | **À faire (humain)** |

### Dépendances vérifiées (export du Sheet)

| Tâche | Dépend de | État des dépendances | Décision |
|---|---|---|---|
| `T-S1-11` | `T-S1-08`, `T-S1-04` | toutes `TRUE` | ✅ validée |
| `T-S1-12` | `T-S1-11`, `T-S1-26`, `T-S1-29`, `T-S1-09` | toutes `TRUE` | ✅ validée |
| `T-S1-19` | `T-S1-15` | `T-S1-15` = `FALSE` | ⛔ bloquée |
| `T-S1-23` | `T-S1-15` | `T-S1-15` = `FALSE` | ⛔ bloquée |
| `T-S1-25` | aucune (revues humaines) | — | ⛔ validation humaine |

> `T-S1-15` (migration 0004 `demande_droit_rgpd` / `evenement_audit`) est sous la
> responsabilité de **P2**. Dès qu'elle passera à `TRUE`, `T-S1-19` et `T-S1-23`
> pourront être validées à leur tour.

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
- **Ré-exécution du 10/12/2026 sur le service PostgreSQL local** (port `5432`,
  `postgres:postgres`) : **`47 passed, 2 warnings in 64.72s`**.
- Les échecs de connexion observés le 10/12/2026 venaient d'un cluster temporaire
  instable (erreur Windows `0xC0000142` / `could not reserve shared memory region`,
  erreur 487), pas du code ni du service. L'environnement a été réparé : voir
  « Environnement local » plus bas.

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
- **Statut** : livrable prêt, mais la tâche dépend de `T-S1-15` (P2), encore `FALSE`
  dans le Sheet. Elle **reste donc `FALSE`** jusqu'à la clôture de `T-S1-15`.

### T-S1-23 — Schéma relationnel

Fichier : `backend_mathevia/docs/SCHEMA_RELATIONNEL.md`.

- 8 tables, 46 colonnes.
- Diagramme ER Mermaid complet.
- Clés étrangères et règles `ON DELETE` documentées (`RESTRICT` pour les preuves RGPD,
  `CASCADE` pour les données techniques).
- Types ENUM natifs listés.
- Les 11 tables de profil de l'annexe A sont explicitement renvoyées au Sprint 2.
- **Statut** : livrable prêt, mais la tâche dépend de `T-S1-15` (P2), encore `FALSE`
  dans le Sheet. Elle **reste donc `FALSE`** jusqu'à la clôture de `T-S1-15`.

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

Le Google Sheet reste la source de vérité. État vérifié par export CSV après
intervention dans l'onglet `backlog_sprint1_taches_4personnes` :

| `id_tache` | Avant | Après | Commentaire |
|---|---|---|---|
| `T-S1-11` | `FALSE` (identifiant vide en `A12`) | **`TRUE`** | identifiant `T-S1-11` restauré en `A12`, statut validé |
| `T-S1-12` | `FALSE` | **`TRUE`** | dépendances toutes `TRUE` |
| `T-S1-19` | `FALSE` | **`FALSE`** | ⛔ attend `T-S1-15` (P2) |
| `T-S1-23` | `FALSE` | **`FALSE`** | ⛔ attend `T-S1-15` (P2) |
| `T-S1-25` | `FALSE` | **`FALSE`** | revue humaine P1/P2/P3/P4 à faire |

Après ces écritures, l'export CSV du Sheet donne `T-S1-11` = `TRUE`,
`T-S1-12` = `TRUE`, `T-S1-19` = `FALSE`, `T-S1-23` = `FALSE`, `T-S1-25` = `FALSE`.

## Environnement local (réparé le 10/12/2026)

L'environnement PostgreSQL de la machine de développement a été remis en état :

| Élément | Avant | Après |
|---|---|---|
| Service `postgresql-x64-18` | arrêté | **en marche** (démarrage automatique) |
| Port | `5317` | **`5432`** |
| Mot de passe `postgres` | inconnu | **`postgres`** |
| `pg_hba.conf` | — | **`scram-sha-256`** |
| Base `autoped_dev` | absente | **créée** |
| Base `plateforme_test` | absente | **créée** |
| Serveur enregistré dans pgAdmin | `localhost:5317` | **`localhost:5432`** |

Le run de référence du 08/12/2026 et la ré-exécution du 10/12/2026 donnent le même
résultat (`47 passed`). L'incident `0xC0000142` ne concernait que des clusters
temporaires lancés hors service ; le service Windows réel démarre et fonctionne
normalement.

Pour rejouer les tests :

```powershell
cd backend_mathevia
.\.venv\Scripts\activate
$env:DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/autoped_dev"
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test"
python -m pytest
```

Sauvegardes créées lors de la réparation :

- `C:\Program Files\PostgreSQL\18\data\postgresql.conf.bak_20261210_101316`
- `C:\Program Files\PostgreSQL\18\data\pg_hba.conf.bak_20261210_101316`
- `C:\Users\ANDRY\AppData\Roaming\pgAdmin\pgadmin4.db.bak_20261210_101452`

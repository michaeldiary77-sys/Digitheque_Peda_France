# Sprint 1 — Socle de données de la zone 1 (AutoPed)

**Période** : 24/11/2026 → 03/12/2026 · **Branche** : `sprint1/socle-donnees` · **Référentiel** : `Sprint1_Zone1_Livrables_1_a_4_v2.pdf`

## Objectif

Fournir un schéma SQL **versionné, testé et reproductible** pour les comptes, les consentements, les sessions et la conformité RGPD. Aucune IA agentique, aucun RAG, aucun paiement, aucune interface React dans ce sprint. Les profils par rôle sont reportés au Sprint 2.

## Périmètre livré

| Livrable | Contenu |
|---|---|
| L1 | `docs/DICTIONNAIRE_DONNEES_V2.md` — 8 tables, 46 colonnes, 6 ENUM, 11 CHECK, 8 FK |
| L1 | `docs/SCHEMA_RELATIONNEL.md` — diagramme Mermaid et règles `ON DELETE` |
| L1 | `docs/adr/ADR-00` à `ADR-10` — plan de sprints et décisions de conception |
| L2/L3 | Contraintes traduites en tests pytest (`tests/test_*.py`) |
| L4 | `migrations/versions/0001` à `0004`, `scripts/db.ps1`, `scripts/seed_dev.py`, CI |

Les **10 ADR** couvrent : table commune + profils 1-1, e-mail unique, ENUM/CHECK, TIMESTAMPTZ/UUID, SHA-256, Argon2id, préfixes de contraintes, migrations chaînées, e-mail minuscule, jeu d'essai fictif. L'**ADR-00** fixe le plan de sprints retenu : 17 sprints (S0 à S16), sans IA agentique ni RAG.

## Structure

```
backend_mathevia/
├── app/
│   ├── config.py              # .env, DATABASE_URL, TEST_DATABASE_URL
│   ├── models/                # 8 tables SQLAlchemy (base, enums, 5 fichiers)
│   └── main.py                # GET /sante, /docs (Sprint 0, inchangé)
├── migrations/
│   ├── env.py                 # URL prise dans .env ou TEST_URL, jamais dans alembic.ini
│   └── versions/
│       ├── 0001_utilisateur.py
│       ├── 0002_consentements.py
│       ├── 0003_session_jeton.py
│       └── 0004_droits_audit.py
├── tests/                     # conftest.py + 7 modules de tests
├── scripts/
│   ├── db.ps1                 # Create / Drop / Empty de plateforme_test
│   ├── export_schema.py       # génère docs/SCHEMA_SQL_GENERE.md depuis la base
│   └── seed_dev.py            # jeu d'essai fictif (.invalid)
├── docs/                      # dictionnaire, schéma, ADR, guides S0
├── pyproject.toml             # Ruff 0.17.6
└── requirements.txt
.github/workflows/ci.yml       # lint, format, migrations, pytest sur PostgreSQL 18
```

## Installation et commandes

L'utilisateur installe lui-même Python 3.14.10 et PostgreSQL 18.7. Depuis `backend_mathevia` :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Le fichier `.env` (ignoré par Git) contient :

```
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/autoped_dev
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test
```

**Les migrations ne sont jamais appliquées à `autoped_dev` par les tests.** La base de test est recréée automatiquement par `tests/conftest.py`.

```powershell
# 1. Préparer la base de test (mot de passe demandé, jamais écrit dans le script)
.\scripts\db.ps1 -Action Empty

# 2. Appliquer les 4 migrations — toujours sur plateforme_test pendant le Sprint 1
$env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/plateforme_test"
.\.venv\Scripts\alembic.exe upgrade head

# 3. Charger les données fictives (plateforme_test par défaut)
.\.venv\Scripts\python.exe scripts\seed_dev.py

# 4. Qualité et tests (sur plateforme_test)
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest

# 5. Inventaire SQL du schéma réel (facultatif)
.\.venv\Scripts\python.exe scripts\export_schema.py
```

`scripts/export_schema.py` produit `docs/SCHEMA_SQL_GENERE.md` : colonnes, types, clés, contraintes et index réellement présents en base. Il permet de comparer le schéma appliqué au dictionnaire sans passer par pgAdmin.

Vérification manuelle du cycle complet des migrations (base `plateforme_test_mig`, supprimée ensuite) : le test `tests/test_migrations.py` fait `upgrade head → downgrade base → upgrade head`.

## Résultat attendu

- 4 révisions Alembic chaînées, **une seule tête** (`0004_droits_audit`) — vérifiée en CI.
- 8 tables présentes après `upgrade head`, aucune après `downgrade base`.
- `refus_consentement_rgpd` : exactement 2 colonnes, aucune FK.
- Aucune colonne de secret en clair : uniquement `mot_de_passe_hash`, `jeton_hash`, `valeur_hash`.
- Tous les e-mails de test se terminent par `.invalid`.
- `GET /sante` reste vert (3 tests du Sprint 0 conservés).

## Tests automatisés

| Module | Vérifie |
|---|---|
| `test_utilisateur.py` | 9 colonnes, e-mail unique/minuscule, nom/prenom non vides, date de naissance réservée aux apprenants, enum, defaults |
| `test_consentements.py` | `decision` vrai, historique multiple, refus anonyme à 2 colonnes sans FK, 3 statuts parentaux, date de décision cohérente |
| `test_session.py` | empreintes uniques VARCHAR(64), expiration/fermeture après ouverture, `utilise = false` |
| `test_rgpd_audit.py` | `date_traitement` cohérent, auteur nullable, 9 valeurs d'audit |
| `test_schema.py` | 8 tables, 46 colonnes, une seule tête Alembic |
| `test_migrations.py` | cycle `upgrade → downgrade → upgrade` |
| `test_seed.py` | 8 tables remplies, `.invalid`, aucun secret clair |
| `test_sante.py` | non-régression Sprint 0 |

## Sécurité et données

- Aucun mot de passe, jeton ou e-mail réel dans le code, les migrations, les tests ou la CI.
- `.env` ignoré par Git ; `alembic.ini` ne contient pas d'URL.
- Le jeu d'essai utilise des empreintes factices et des adresses `.invalid` (ADR-10).
- `details` d'audit ne contient jamais de secret.

## Décisions en attente (non bloquantes)

| Réf. | Point | Décideur |
|---|---|---|
| Q-06 | `RESTRICT` et anonymisation partielle au lieu de la suppression physique | PO + juriste |
| Q-08 | CHECK `decision = vrai` | Atelier de conception |
| Q-24/Q-25 | Migration `0005` des 11 tables de profil au Sprint 2 | PO + chef de projet |
| Q-26 | Durée du lien parental (7 j) et version du texte d'information | PO |

La clôture administrative du Sprint 0 (DoD signée, atelier de 2 h) reste à formaliser ; le développement Sprint 1 a démarré sur la base des décisions techniques validées.

## Prochaine étape

Sprint 2 : migration `0005` (11 tables de profil), route d'inscription avec hachage Argon2id (ADR-06) et normalisation e-mail en minuscules (ADR-09). Le choix du prestataire de paiement et le calendrier S13–S15 restent ouverts.

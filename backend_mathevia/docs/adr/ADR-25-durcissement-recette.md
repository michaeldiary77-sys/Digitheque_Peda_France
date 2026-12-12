# ADR-25 — Durcissement, sauvegardes, mesures et recette

- **Statut** : Proposé (12/12/2026). Tient lieu de compte rendu provisoire de l'atelier
  T-S16-01 (périmètre de recette, seuils de performance, hébergement UE), qui reste à tenir.
- **Source** : backlog S16 (T-S16-01 à T-S16-14) ; ADR-06 (Argon2id), ADR-12 (cookie de
  session), ADR-14 (audit immuable), ADR-23 (paiements).

## Contexte
Les Sprints 1 à 15 livrent les fonctions F1 à F6. Avant la recette, il manque :
- une protection contre les requêtes en masse (devinette de mots de passe, cartes) ;
- les en-têtes HTTP de sécurité ;
- une sauvegarde de PostgreSQL dont la restauration a été essayée ;
- des temps de réponse mesurés ;
- une traçabilité exigences → tests et un procès-verbal de recette.

## Décision
**Limitation des requêtes** (`app/securite.py`, T-S16-05)
- Fenêtre glissante d'une minute, par adresse IP et par famille :

| Famille | Routes | Limite par défaut |
|---|---|---|
| authentification | `POST /auth/connexion`, `/auth/inscription`, `/auth/mot-de-passe/…` | 10 |
| paiement | `/moyens-paiement`, `/souscriptions/{id}/paiement`, `/souscriptions/{id}/retractation` | 20 |
| général | toute requête | 300 |

- Au-delà : **429** avec `Retry-After` (secondes) et `X-Limite` (la famille).
- Le compteur est **en mémoire, par processus**. Avec plusieurs processus Uvicorn, la limite
  réelle est multipliée par leur nombre : en production, la doubler par `limit_req` sur le
  proxy (nginx), ou passer à un cache partagé (Redis) si besoin.
- `X-Forwarded-For` n'est lu que si `PROXY_DE_CONFIANCE=oui`, sinon un client pourrait
  choisir son adresse.
- **Verrou de compte** : après `CONNEXION_MAX_ECHECS` (10) échecs en 15 minutes sur un même
  e-mail, la connexion répond 429 (`Retry-After: 900`), même avec le bon mot de passe.
  L'événement `CONNEXION_BLOQUEE` est journalisé. Le verrou se lève seul.
- Une requête annonçant plus de `TAILLE_MAX_REQUETE_KO` (1 024 Ko) reçoit **413**.

**En-têtes de sécurité**
- Sur toutes les réponses, erreurs 429 et 413 comprises : `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`,
  `Cross-Origin-Opener-Policy`.
- Sauf sur la documentation : `Content-Security-Policy: default-src 'none'` et
  `Cache-Control: no-store`. L'API ne sert que du JSON et des PDF, et les données
  personnelles ne doivent pas rester dans un cache.
- `Strict-Transport-Security` en production.
- `/docs`, `/redoc` et `/openapi.json` sont **fermés en production**, sauf avec
  `DOCS_EN_PRODUCTION=oui`. Le contrat reste publié dans le dépôt (`docs/openapi.json`).

**Sauvegardes** (`scripts/sauvegarde.py`, T-S16-06)
- Sauvegarde par `pg_dump --format=custom --no-owner --no-privileges`.
- On garde les `SAUVEGARDE_CONSERVATION` (14) plus récentes.
- Restauration par `pg_restore --clean --if-exists --exit-on-error`.
- La commande `verifier` compare l'empreinte (lignes par table, révision Alembic) de la base
  source et de la base restaurée.
- Le test `tests/test_sauvegarde.py` sauvegarde puis restaure dans une base vierge. Il
  vérifie l'identité des données et que le déclencheur d'audit immuable survit à la
  restauration. En CI il est obligatoire (`SAUVEGARDE_TESTS_OBLIGATOIRES=1`, client
  PostgreSQL 18).
- Le mot de passe passe par `PGPASSWORD` et n'apparaît jamais dans la ligne de commande.

**Purge** (`scripts/purge.py`, T-S16-07)
- Une fois par jour, suppression des sessions expirées ou fermées depuis plus de
  `PURGE_SESSIONS_JOURS` (30) jours et des jetons de réinitialisation expirés.

**Mesures** (`scripts/mesure_temps.py`, T-S16-08)
- p50, p95 et maximum par route, comparés à des seuils provisoires (p95) :
  - lecture : 300 ms ;
  - recherche : 500 ms ;
  - connexion : 1 000 ms (Argon2id est volontairement lent).
- Le script sort en erreur si un seuil est dépassé. En CI, seul son fonctionnement est
  vérifié, car les temps y sont instables.

**Contrat d'API** (`scripts/export_openapi.py`)
- `docs/openapi.json` et `docs/API_ROUTES.md` sont générés.
- Un test échoue s'ils ne suivent plus le code, et chaque opération doit avoir un résumé.

**Recette**
- Le test de bout en bout `tests/test_systeme.py` traverse F1 à F6 avec un seul jeu de
  comptes.
- Matrice exigences → tests : `docs/MATRICE_EXIGENCES.md`.
- PV : `docs/PV_RECETTE_S16.md`, à signer.

## Conséquences
- `tests/conftest.py` désactive la limitation (`LIMITATION_REQUETES=non`) ; les tests de
  sécurité la réactivent localement.
- Le verrou ne révèle pas si un e-mail est inscrit : une adresse inconnue est verrouillée
  de la même façon, par un compteur en mémoire sur l'empreinte SHA-256 de l'adresse (rien
  n'est écrit en base, ADR-14). Les tentatives refusées par le verrou ne le prolongent pas.
- Un tiers peut verrouiller le compte d'un utilisateur légitime pendant 15 minutes ; c'est
  accepté (la réinitialisation du mot de passe reste ouverte).
- Aucune table ni migration nouvelle : la révision de tête reste `0017_remboursements_places`.

## Points ouverts (atelier T-S16-01)
- Définition officielle de F1 à F6 : le découpage de la matrice est provisoire.
- Seuils de performance et volumétrie cible.
- Hébergeur UE (données, sauvegardes hors site, chiffrement des sauvegardes).
- Durée de conservation du journal d'audit et des comptes inactifs (voir
  `docs/VERIFICATION_RGPD_S16.md`).

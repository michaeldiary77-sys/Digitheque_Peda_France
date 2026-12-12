# Sprint 16 — Durcissement, sauvegardes, mesures et recette

Objectif (backlog S16) : préparer la mise en service et la recette du backend.
- Protéger l'API contre les requêtes en masse.
- Sauvegarder PostgreSQL et prouver la restauration.
- Mesurer les temps de réponse.
- Vérifier le RGPD.
- Relier chaque exigence à un test.
- Produire la documentation d'exploitation et le PV de recette.

Décisions : [ADR-25](adr/ADR-25-durcissement-recette.md). Aucune migration (annexe L du
dictionnaire).

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S16-01, T-S16-02 | Décisions provisoires (périmètre, seuils, hébergement : points ouverts), dictionnaire, contrat d'API | `docs/adr/ADR-25-durcissement-recette.md`, annexe L, `docs/openapi.json`, `docs/API_ROUTES.md` |
| T-S16-03 | Matrice F1–F6 → tests (découpage provisoire), 40 exigences, toutes testées | `docs/MATRICE_EXIGENCES.md` |
| T-S16-04 | Test système de bout en bout, anomalies classées | `tests/test_systeme.py`, `docs/PV_RECETTE_S16.md` § 3 |
| T-S16-05 | Revue de sécurité. Limitation des requêtes, verrou de compte sans énumération, en-têtes, taille maximale, docs fermées en production | `docs/REVUE_SECURITE_S16.md`, `app/securite.py`, `app/routers/auth.py`, `tests/test_securite.py` |
| T-S16-06 | Sauvegarde, restauration et vérification ; test de restauration obligatoire en CI | `scripts/sauvegarde.py`, `tests/test_sauvegarde.py`, `.github/workflows/ci.yml` |
| T-S16-07 | Vérification RGPD (7 écarts notés) et purge des sessions et jetons échus | `docs/VERIFICATION_RGPD_S16.md`, `scripts/purge.py`, `tests/test_purge.py` |
| T-S16-08 | Mesure p50 et p95, comparaison aux seuils | `scripts/mesure_temps.py`, `tests/test_performances.py`, `docs/MESURES_PERFORMANCES.md` |
| T-S16-09 | Anomalies bloquantes corrigées : A1 à A4 du PV | voir ci-dessus |
| T-S16-10 | Documentation de l'API, guide d'installation en production, guide de formation | `docs/API.md`, `docs/INSTALLATION.md` (nouvelle partie), `docs/GUIDE_FORMATION.md` |
| T-S16-11 | PV de recette, **à signer** | `docs/PV_RECETTE_S16.md` |
| T-S16-12 | CI : client PostgreSQL 18, sauvegarde obligatoire, contrat d'API vérifié | `.github/workflows/ci.yml`, `tests/test_contrat_api.py` |
| T-S16-13 | README | ce fichier, `README.md` racine |

## Contrat d'API (changements)

| Route | Changement |
|---|---|
| Toutes | En-têtes de sécurité. 429 (`Retry-After`, `X-Limite`) au-delà des limites par IP. 413 au-delà de 1 024 Ko |
| `POST /auth/connexion` | 429 (`Retry-After: 900`) après 10 échecs en 15 minutes sur la même adresse, connue ou non |
| `/docs`, `/redoc`, `/openapi.json` | 404 en production, sauf `DOCS_EN_PRODUCTION=oui` |

## Démonstration (T-S16-12)

```bash
python -m pytest tests/test_systeme.py -q          # parcours F1 → F6
python -m pytest tests/test_securite.py -q         # 429, verrou, en-têtes, 413
python -m scripts.sauvegarde sauvegarder           # puis restaurer / verifier
python -m scripts.mesure_temps --en-processus      # tableau p50 / p95 / seuils
python -m scripts.export_openapi                   # contrat d'API
```

## Points ouverts
- Atelier T-S16-01 : définition officielle de F1–F6, seuils, volumétrie, hébergeur UE.
- Écarts RGPD E1 à E7 (hébergement, audit, comptes inactifs, sauvegardes chiffrées).
- Risques R1 à R7 (limitation à doubler sur nginx, `pip-audit`, chiffrement des sauvegardes).
- Mesure des performances et test de charge sur l'environnement de recette.
- T-S16-14 : revue de code de la PR.
- T-S16-11 : signatures du PV.

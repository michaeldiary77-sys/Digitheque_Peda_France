# AutoPed — dépôt de code

Plateforme pédagogique de mathématiques. **Périmètre actuel : backend + frontend uniquement**
(pas d'IA agentique, pas de RAG, pas d'indexation pour l'instant).

> Les dossiers gardent leur ancien nom `*_mathevia` ; le produit s'appelle bien **AutoPed**.

## Structure

| Dossier | Contenu | État |
|---|---|---|
| `backend_mathevia/` | API FastAPI, base PostgreSQL, tests | **Sprints 1 à 16 livrés** : recette en cours, voir [`PV_RECETTE_S16.md`](backend_mathevia/docs/PV_RECETTE_S16.md) |
| `frontend_mathevia/` | Interface React (Vite, TypeScript, mocks MSW) | Socle en place, voir [`frontend_mathevia/README.md`](frontend_mathevia/README.md) |

Chaque partie a son propre CI, déclenché seulement quand son dossier change :
`.github/workflows/ci.yml` (backend) et `.github/workflows/frontend-ci.yml` (frontend).

## Backend : où lire quoi

| Besoin | Document |
|---|---|
| Installer un poste, mettre en production | [`INSTALLATION.md`](backend_mathevia/docs/INSTALLATION.md), [`DEPLOIEMENT_RAILWAY.md`](backend_mathevia/docs/DEPLOIEMENT_RAILWAY.md) |
| Utiliser l'API | [`API.md`](backend_mathevia/docs/API.md), [`API_ROUTES.md`](backend_mathevia/docs/API_ROUTES.md), [`openapi.json`](backend_mathevia/docs/openapi.json) |
| Former un administrateur ou un développeur | [`GUIDE_FORMATION.md`](backend_mathevia/docs/GUIDE_FORMATION.md) |
| Décisions d'architecture | [`docs/adr/`](backend_mathevia/docs/adr/) (ADR-00 à ADR-25) |
| Ce que livre chaque sprint | `backend_mathevia/docs/README_S1.md` à [`README_S16.md`](backend_mathevia/docs/README_S16.md) |
| Données | [`DICTIONNAIRE_DONNEES_V2.md`](backend_mathevia/docs/DICTIONNAIRE_DONNEES_V2.md), [`SCHEMA_RELATIONNEL.md`](backend_mathevia/docs/SCHEMA_RELATIONNEL.md) |
| Recette | [`MATRICE_EXIGENCES.md`](backend_mathevia/docs/MATRICE_EXIGENCES.md), [`REVUE_SECURITE_S16.md`](backend_mathevia/docs/REVUE_SECURITE_S16.md), [`VERIFICATION_RGPD_S16.md`](backend_mathevia/docs/VERIFICATION_RGPD_S16.md), [`MESURES_PERFORMANCES.md`](backend_mathevia/docs/MESURES_PERFORMANCES.md), [`PV_RECETTE_S16.md`](backend_mathevia/docs/PV_RECETTE_S16.md) |

## Sprint 0 (historique)

Objectif : un poste prêt, un dépôt Git, une base vide et `GET /sante` qui répond « ok ».

- Guide d'installation : [`backend_mathevia/docs/INSTALLATION.md`](backend_mathevia/docs/INSTALLATION.md)
- Definition of Done : [`backend_mathevia/docs/DEFINITION_OF_DONE.md`](backend_mathevia/docs/DEFINITION_OF_DONE.md)
- Backlog estimé S1–S5 : [`backend_mathevia/docs/BACKLOG_S1_S5.md`](backend_mathevia/docs/BACKLOG_S1_S5.md)
- Atelier de formation (2 h) : [`backend_mathevia/docs/ATELIER_S0.md`](backend_mathevia/docs/ATELIER_S0.md)

Règle du plan de sprints : **un outil nouveau à la fois** — React et Docker ne sont pas introduits pendant le Sprint 0.

## Stack retenue

Python **3.14.10** · FastAPI · Uvicorn · Pydantic · PostgreSQL **18.7** · pgAdmin **9.19** ·
SQLAlchemy 2 · Alembic · pytest · Git/GitHub · VS Code.

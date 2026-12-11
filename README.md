# AutoPed — dépôt de code

Plateforme pédagogique de mathématiques. **Périmètre actuel : backend + frontend uniquement**
(pas d'IA agentique, pas de RAG, pas d'indexation pour l'instant).

> Les dossiers gardent leur ancien nom `*_mathevia` ; le produit s'appelle bien **AutoPed**.

## Structure

| Dossier | Contenu | État |
|---|---|---|
| `backend_mathevia/` | API FastAPI, base PostgreSQL, tests | **Sprint 0 en cours** |
| `frontend_mathevia/` | Interface React (Vite, TypeScript, mocks MSW) | Socle en place, voir [`frontend_mathevia/README.md`](frontend_mathevia/README.md) |

Chaque partie a son propre CI, déclenché seulement quand son dossier change :
`.github/workflows/ci.yml` (backend) et `.github/workflows/frontend-ci.yml` (frontend).

## Sprint 0

Objectif : un poste prêt, un dépôt Git, une base vide et `GET /sante` qui répond « ok ».

- Guide d'installation : [`backend_mathevia/docs/INSTALLATION.md`](backend_mathevia/docs/INSTALLATION.md)
- Definition of Done : [`backend_mathevia/docs/DEFINITION_OF_DONE.md`](backend_mathevia/docs/DEFINITION_OF_DONE.md)
- Backlog estimé S1–S5 : [`backend_mathevia/docs/BACKLOG_S1_S5.md`](backend_mathevia/docs/BACKLOG_S1_S5.md)
- Atelier de formation (2 h) : [`backend_mathevia/docs/ATELIER_S0.md`](backend_mathevia/docs/ATELIER_S0.md)

Règle du plan de sprints : **un outil nouveau à la fois** — React et Docker ne sont pas introduits pendant le Sprint 0.

## Stack retenue

Python **3.14.10** · FastAPI · Uvicorn · Pydantic · PostgreSQL **18.7** · pgAdmin **9.19** ·
SQLAlchemy 2 · Alembic · pytest · Git/GitHub · VS Code.

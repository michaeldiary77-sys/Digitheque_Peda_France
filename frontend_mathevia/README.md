# AutoPed — frontend React

Dossier réservé à l'interface web d'AutoPed.

**Hors périmètre du Sprint 0.** Le plan de sprints demande explicitement de n'introduire
qu'un outil nouveau à la fois et de ne pas lancer React et Docker en même temps.
Le frontend consommera l'API FastAPI en HTTP/JSON.

## Pour plus tard (versions gratuites vérifiées en novembre 2026)

| Outil | Version proposée | Remarque |
|---|---|---|
| Node.js | **26.13.1 LTS** | À installer avant le frontend : le Node 25.9.0 actuel est EOL |
| React | 19.3 | — |
| Vite | 8.3.8 | — |
| Tailwind CSS | 4.3.5 | — |

## Design system (document « Prompts Stitch »)

- Couleur primaire indigo `#3949AB`, accent ambre `#F59E0B`.
- Approche **mobile-first** : concevoir d'abord pour 360 px de large.
- Les règles métier restent dans le backend et dans les contraintes SQL, jamais dans React.

# Definition of Done — AutoPed

À valider et **signer par le chef de projet / Product Owner** pour clore le Sprint 0,
puis réutiliser telle quelle à chaque sprint (plan de sprints, section B6).

## Critères (un élément n'est « fini » que si toutes les cases sont cochées)

- [ ] Le code a été relu par une deuxième personne (ou relu et commenté en binôme).
- [ ] Les tests unitaires et d'intégration passent (`python -m pytest`).
- [ ] Toute modification du schéma SQL est décrite par une migration versionnée (Alembic, dès S1).
- [ ] Le endpoint est documenté et visible dans `/docs` (OpenAPI).
- [ ] Aucune donnée personnelle superflue n'est collectée ou stockée.
- [ ] La démonstration de fin de sprint a réussi sur le poste concerné.
- [ ] Les critères d'acceptation de la story sont validés par le Product Owner.

## Critères spécifiques au Sprint 0

- [ ] `GET /sante` renvoie un code 200 et `{"statut":"ok"}` sur tous les postes.
- [ ] La documentation interactive `/docs` s'ouvre.
- [ ] Le test pytest « `/sante` renvoie 200 » passe.
- [ ] La connexion à une base PostgreSQL vide a été vérifiée (`scripts/verifier_base.py`).
- [ ] Le dépôt Git existe, l'arborescence B3 est en place et l'environnement virtuel est créé.
- [ ] Le backlog S1–S5 est estimé (planning poker).
- [ ] Le tableau de sprint et le calendrier des cérémonies sont en place.

## Signature

| Rôle | Nom | Date | Signature |
|---|---|---|---|
| Chef de projet / Product Owner | | | |
| Développeur backend | | | |
| Développeur frontend | | | |

*Document de travail : les noms d'endpoints, de tables et de colonnes proposés dans le plan de
sprints sont à valider avec l'équipe technique.*

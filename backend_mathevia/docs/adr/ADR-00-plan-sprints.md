# ADR-00 — Plan de sprints retenu

- **Statut** : Décidé (Sprint 0, 18/11/2026)
- **Source** : `docs/ATELIER_S0.md` (17 sprints prévus), `README.md` (périmètre sans IA)

## Contexte

Le dossier de conception (`info/`) contient deux découpages possibles :

- un plan de **12 sprints** (S0 à S11) intégrant un assistant IA avec RAG ;
- un plan de **17 sprints** (S0 à S16) couvrant le backend et le frontend sans IA.

Sans décision explicite, l'équipe risque de préparer des story points et des migrations pour deux périmètres différents.

## Décision

Le plan retenu est celui **sans IA agentique** :

- **17 sprints** (S0 à S16), environ **34 semaines** ;
- périmètre actuel : **backend + frontend** uniquement ;
- pas de RAG, pas d'indexation, pas d'assistant IA dans les sprints planifiés ;
- le paiement (prestataire, offres, calendrier S13-S15) reste une décision ouverte.

Le Sprint 1 (socle de données de la zone 1) est commun aux deux plans : il ne dépend pas de ce choix.

## Justification

- Le README du dépôt annonce explicitement « pas d'IA agentique, pas de RAG, pas d'indexation pour l'instant ».
- `docs/ATELIER_S0.md` fixe le vocabulaire de l'équipe sur « 17 sprints prévus (S0 à S16) ».
- Le backlog S1-S5 est déjà découpé sur cette base.

## Conséquences

- Les ADR-01 à ADR-10 portent uniquement sur le socle de données du Sprint 1.
- Les sujets IA/RAG sont hors périmètre : ils feraient l'objet d'un nouvel ADR s'ils revenaient dans le plan.
- Toute remise en cause du plan (retour à 12 sprints, ajout de l'IA) doit être tracée dans un nouvel ADR et validée par le PO.
- Le Sprint 2 enchaîne sur la migration `0005` (11 tables de profil), conformément à `docs/README_S1.md`.

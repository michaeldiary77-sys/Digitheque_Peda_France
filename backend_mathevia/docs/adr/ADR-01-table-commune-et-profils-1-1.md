# ADR-01 — Table commune et profils en relation 1-1

- **Statut** : Décidé (24/11/2026)
- **Source** : C67, H3, C6, Q-16 ; dossier v2 des livrables

## Contexte
Huit rôles sont prévus. Faut-il une table par rôle dès le Sprint 1, ou une table commune ?

## Décision
`utilisateur` est la **table commune** : identité minimale (C63), un seul rôle par compte (H3), état du compte (C7). Le Visiteur n'est pas une table (C6). Les profils par rôle seront des tables en relation **1-1** avec `utilisateur` (Sprint 2, annexe A du livrable 1).

## Conséquences
- Aucune table de profil n'est créée dans les 8 tables du Sprint 1.
- Un changement de rôle conserve l'ancienne ligne de profil ; seul le profil du rôle courant compte (Q-16, option B).
- Aucune contrainte composite « rôle ↔ table de profil » : elle bloquerait le changement de rôle.

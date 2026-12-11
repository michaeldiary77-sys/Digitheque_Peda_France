# ADR-08 — Migrations chaînées, une seule tête Alembic

- **Statut** : Décidé (24/11/2026)
- **Source** : incohérence n° 3 du dossier v2, livrable 4

## Contexte
Le CSV prévoyait trois migrations le même jour. Deux migrations créées en parallèle produiraient plusieurs têtes Alembic.

## Décision
Les migrations sont écrites **l'une après l'autre**, dans l'ordre :
`0001` utilisateur → `0002` consentements → `0003` session/jeton → `0004` droits RGPD/audit.
Un seul auteur de migration à la fois ; fusion avant de commencer la suivante. Une seule tête Alembic est vérifiée dans la CI.

## Conséquences
- Chaque révision `down_revision` pointe sur la précédente.
- Les tables de profil formeront la migration `0005` au Sprint 2 (Q-25), pas une branche parallèle.

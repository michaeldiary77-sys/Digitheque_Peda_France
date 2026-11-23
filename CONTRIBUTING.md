# Règles de collaboration

## Branches
- `main` : toujours fonctionnelle, jamais de commit direct.
- Une branche par story : `feature/US-S1-04-table-utilisateur`.

## Commits
Format : `US-S1-04: crée la table utilisateur` (une idée par commit, à l'impératif).

## Pull request
1. Pousser sa branche, ouvrir une PR vers `main` avec le modèle fourni.
2. Un relecteur (un autre membre, jamais l'auteur) répond avant la prochaine séance, sous 24 h.
3. P3 et P4 sont relus par P1 ou P2 ; P1 et P2 se relisent entre eux.
4. Fusion en « Squash and merge » par l'auteur, après approbation et tests verts.
5. Supprimer la branche après fusion.

## Migrations
Une migration par story, chaînées (ADR-08). Ne jamais modifier une migration déjà fusionnée.
Avant de fusionner : `alembic heads` doit afficher une seule tête.

## Definition of Done (extrait)
Code relu, `pytest` vert, `ruff check` sans erreur, migration testée dans les deux sens,
aucun secret ni donnée réelle dans le dépôt.

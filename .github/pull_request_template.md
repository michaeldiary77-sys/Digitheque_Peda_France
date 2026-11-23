## Story
US-S1-xx : ...

## Ce qui change
-

## Comment vérifier
1. `alembic upgrade head`
2. `pytest`

## Liste de contrôle
- [ ] Tests ajoutés ou mis à jour et verts
- [ ] Migration testée : monter puis descendre (`alembic downgrade -1`)
- [ ] `ruff check .` sans erreur
- [ ] Aucun mot de passe, aucun fichier .env, aucune donnée réelle d'élève
- [ ] Contraintes citées (ex. C63) et documents `docs/` à jour

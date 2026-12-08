# ADR-07 — Préfixes de noms de contraintes

- **Statut** : Décidé (24/11/2026)
- **Source** : dossier v2 des livrables, conventions du livrable 1

## Contexte
Les contraintes doivent être identifiables de façon uniforme dans les migrations, les tests et les messages d'erreur.

## Décision
Nommage `snake_case` sans accent. Préfixes : `pk_`, `fk_`, `uq_`, `ck_`, `ix_`. La convention est appliquée dans `app/models/base.py` (SQLAlchemy) **et** dans les migrations Alembic écrites à la main.

## Conséquences
- `uq_utilisateur_email`, `ck_utilisateur_email_minuscule`, `fk_session_utilisateur`, etc.
- Les tests peuvent vérifier les noms de contraintes dans `information_schema`.

# ADR-05 — Empreintes SHA-256 pour les jetons

- **Statut** : Décidé (24/11/2026)
- **Source** : C68, dossier v2 des livrables

## Contexte
Une session et un lien de réinitialisation portent des valeurs secrètes. Leur stockage en clair en base permettrait une usurpation.

## Décision
Seule l'**empreinte SHA-256** est conservée : `session.jeton_hash` et `jeton_reinitialisation.valeur_hash`, `VARCHAR(64) NOT NULL UNIQUE` (hexadécimal). Le jeton en clair n'est remis qu'au client.

## Conséquences
- Un test vérifie l'absence de colonne de secret en clair (`test_schema.py`).
- Unicité des empreintes garantie par la base.

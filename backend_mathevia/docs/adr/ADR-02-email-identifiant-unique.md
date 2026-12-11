# ADR-02 — E-mail unique comme identifiant de connexion

- **Statut** : Décidé (24/11/2026)
- **Source** : H3 (confirmée), C63, C69

## Contexte
Le message « compte déjà existant » impose un identifiant unique. Aucun nom d'utilisateur distinct n'est demandé.

## Décision
`utilisateur.email` est `TEXT NOT NULL`, unique via `uq_utilisateur_email`. L'e-mail est le seul identifiant de connexion. La normalisation en minuscules est imposée par ADR-09.

## Conséquences
- Doublon → violation de `uq_utilisateur_email` (testé en Sprint 1).
- Pas de colonne `login` supplémentaire.

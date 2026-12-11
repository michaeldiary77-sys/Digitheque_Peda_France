# ADR-10 — Jeu d'essai fictif, aucune donnée réelle

- **Statut** : Décidé (24/11/2026)
- **Source** : ADR-10 du dossier v2, T-S1-19, T-S1-20

## Contexte
Le Sprint 1 crée des tables qui accueilleront des données de mineurs.

## Décision
Tout jeu d'essai utilise des adresses en `.invalid` et des empreintes factices. Aucun mot de passe en clair, aucun jeton en clair, aucune donnée réelle d'élève, de parent ou d'enseignant. La table `refus_consentement_rgpd` ne contient volontairement aucune donnée personnelle (H27).

## Conséquences
- `test_seed.py` échoue si une adresse ne se termine pas par `.invalid`.
- Les migrations et les tests ne contiennent aucun secret ni donnée personnelle.

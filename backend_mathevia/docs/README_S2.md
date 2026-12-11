# Sprint 2 — Inscription minimale et profil par rôle

Objectif (plan de sprints, S2) : un visiteur crée un compte avec les 5 informations minimales,
puis complète le formulaire propre à son rôle.

## Ce qui est livré

| Élément | Fichier | Règles |
|---|---|---|
| 11 tables de profil et 10 ENUM | `migrations/versions/0005_profils.py`, `app/models/profil.py` | Annexe A du livrable 1, ADR-01, ADR-07 |
| Inscription `POST /auth/inscription` | `app/routers/auth.py` | C63 (5 champs), C65 (4 rôles libres), H3 (409), ADR-06, ADR-09 |
| État du compte `GET /profil` | `app/routers/profil.py` | C66 : profil complet dérivé, non stocké |
| Profils `PUT /profil/apprenant`, `/parent`, `/enseignant`, `/tuteur` | `app/routers/profil.py` | C64, C7, H26 v2 |
| Hachage Argon2id | `app/security.py` | ADR-06 (m = 19 Mo, t = 2, p = 1) |
| Âge et activation | `app/services/comptes.py` | H4 (moins de 15 ans), C7 |

## Règles d'activation (C7)

- Après l'inscription : `EN_ATTENTE_ACTIVATION`, profil incomplet.
- Profil complété : `ACTIF`, **sauf** un apprenant de moins de 15 ans, qui reste
  `EN_ATTENTE_ACTIVATION` avec `consentement_parental_requis = true` (traité au Sprint 4).

## Provisoire jusqu'au Sprint 3 (remplacé)

> Depuis le Sprint 3, l'en-tête `X-Utilisateur-Id` est supprimé : voir `README_S3.md`.

La connexion n'existe pas encore. Les routes `/profil` lisent l'utilisateur dans l'en-tête
`X-Utilisateur-Id` (identifiant renvoyé par l'inscription), **refusé en production**.
Au Sprint 3, seule la dépendance `utilisateur_courant` (`app/dependances.py`) changera.

## Démonstration dans `/docs`

1. `POST /auth/inscription` avec un rôle `APPRENANT` ; noter `id_utilisateur`.
2. `PUT /profil/apprenant` avec l'en-tête `X-Utilisateur-Id` : date de naissance, niveau (`4E`).
3. `GET /profil` : `profil_complet = true`, statut selon l'âge.

## Hors Sprint 2

- Consentement RGPD avant la création du compte (C1) et demande au parent : Sprint 4.
- Profils des 4 rôles attribués (tables créées, routes avec la gestion des comptes) : Sprint 5.
- Listes de valeurs provisoires (Q-22, H14) : niveaux, types d'établissement, notions.
- Les adresses en `.invalid` (ADR-10) ne sont acceptées que hors production.

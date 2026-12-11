# Sprint 3 — Connexion et routes protégées

Objectif (plan de sprints, S3, 18 points) : se connecter, se déconnecter, retrouver l'accès
par mot de passe oublié ; toutes les routes privées refusent les accès anonymes (401) et les
rôles non autorisés (403).

## Ce qui est livré

| Story | Élément | Fichier | Règles |
|---|---|---|---|
| S3-1 | `POST /auth/connexion` | `app/routers/auth.py` | DS_04, C2, C70, US-INS-09/10 |
| S3-2 | `POST /auth/deconnexion` | `app/routers/auth.py` | US-INS-11 |
| S3-3 | `POST /auth/mot-de-passe/demande` et `/reinitialiser` | `app/routers/auth.py` | DS_06, C3, C72, US-INS-12 |
| S3-4 | `utilisateur_courant`, `exiger_roles` | `app/dependances.py` | 401 / 403 |
| — | Sessions, jetons, audit des échecs | `app/services/authentification.py` | ADR-05, ADR-12 |
| — | Envoi d'e-mails (console en dev) | `app/services/courriel.py` | provisoire |

Aucune migration : les tables `session`, `jeton_reinitialisation` et `evenement_audit`
existent depuis le Sprint 1.

## Réponse de connexion

`EtatCompte` + `etape_suivante`, qui dit au frontend où aller :

| `etape_suivante` | Cas |
|---|---|
| `COMPLETER_PROFIL` | le formulaire du rôle n'est pas rempli |
| `ATTENTE_CONSENTEMENT_PARENTAL` | apprenant de moins de 15 ans (Sprint 4) |
| `ESPACE` | compte actif : espace du rôle |

## Routes protégées

| Route | Accès |
|---|---|
| `GET /profil` | tout utilisateur connecté |
| `PUT /profil/apprenant`, `/parent`, `/enseignant`, `/tuteur` | le rôle correspondant |
| `POST /assistant/questions` | apprenant connecté |

L'en-tête provisoire `X-Utilisateur-Id` du Sprint 2 est **supprimé**.

## Démonstration dans `/docs`

1. `POST /auth/inscription`, puis `POST /auth/connexion` : le navigateur reçoit le cookie.
2. `GET /profil` : 200. `PUT /profil/enseignant` avec un compte apprenant : **403**.
3. `POST /auth/deconnexion`, puis `GET /profil` : **401**.
4. `POST /auth/mot-de-passe/demande` : le lien s'affiche dans la console du serveur ;
   `POST /auth/mot-de-passe/reinitialiser` avec le jeton du lien.

## Hypothèses à valider

- 5 demandes de réinitialisation par heure ; lien valable 30 min ; session de 12 h (Q-10).
- Pas de blocage automatique après échecs répétés : ils sont comptés dans l'audit
  (US-INS-09) ; un seuil de blocage reste à décider.
- Prestataire d'e-mails à choisir (variable à ajouter au déploiement).

## Tests

`tests/test_connexion.py`, `tests/test_mot_de_passe.py`, `tests/test_authentification_unitaires.py`.
`tests/test_profils.py` se connecte désormais par cookie (un client HTTP par utilisateur).

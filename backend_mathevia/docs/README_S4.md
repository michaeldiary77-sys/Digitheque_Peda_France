# Sprint 4 — Consentements RGPD et parental

Objectif (plan de sprints, S4, 23 points) : recueillir, retirer et prouver le consentement
RGPD ; faire valider par un parent le compte d'un élève de moins de 15 ans.
Démonstration : parcours complet d'un élève de moins de 15 ans.

## Ce qui est livré

| Story | Élément | Fichier | Règles |
|---|---|---|---|
| S4-1 | Accord RGPD à l'inscription, retrait, nouvel accord | `app/routers/auth.py`, `app/routers/consentements.py` | DS_02, C1, H27 |
| S4-2 | Lien d'accord envoyé au parent, décision du parent | `app/routers/consentements.py` | DS_03, C8, H4 |
| S4-3 | Historique daté, événements d'audit | `app/services/consentements.py` | ADR-13 |
| S4-4 | Adresse du parent dans le profil apprenant (< 15 ans) | `app/routers/profil.py` | C8, H4 |
| — | Migration `0006_consentements_parcours` | `migrations/versions/` | ADR-08, ADR-13 |

## Migration 0006

- Suppression de `ck_consentement_rgpd_decision_vraie` : `consentement_rgpd` garde
  l'historique des acceptations **et des retraits**.
- `consentement_parental` : ajout de `jeton_hash` (empreinte SHA-256 du lien, unique) et de
  `date_demande` (point de départ des 7 jours de validité).

## Routes

| Route | Accès | Effet |
|---|---|---|
| `POST /auth/inscription` | public | champ `consentement_rgpd` obligatoire ; `false` → refus anonyme, **400**, aucun compte |
| `GET /consentements` | connecté | état et historique daté |
| `POST /consentements/rgpd` | connecté | redonner son accord |
| `POST /consentements/rgpd/retrait` | connecté | retrait daté, sessions fermées, e-mail |
| `POST /consentements/parental/demande` | apprenant | envoyer ou renvoyer le lien (3 par 24 h, sinon **429**) |
| `POST /consentements/parental/consulter` | lien du parent | prénom et nom de l'enfant, date limite |
| `POST /consentements/parental/decision` | lien du parent | `CONFIRME` ou `REFUSE` + attestation d'autorité parentale |
| `PUT /profil/apprenant` | apprenant | `email_parent` obligatoire avant 15 ans |

Le jeton du lien parental passe dans le **corps** des requêtes, jamais dans l'adresse
d'appel de l'API. Le frontend lit le jeton dans sa page `/consentement-parental/{jeton}`.

## État du compte

`EtatCompte` reçoit `consentement_rgpd` et `consentement_parental` (`EN_ATTENTE`,
`CONFIRME`, `REFUSE` ou nul). Nouvelle étape, prioritaire sur les autres :

| `etape_suivante` | Cas |
|---|---|
| `CONSENTEMENT_RGPD` | consentement retiré : le redonner (ou demander la suppression, Sprint 5) |
| `COMPLETER_PROFIL` | le formulaire du rôle n'est pas rempli |
| `ATTENTE_CONSENTEMENT_PARENTAL` | apprenant de moins de 15 ans sans accord confirmé |
| `ESPACE` | compte actif |

Après un retrait, les routes protégées répondent **403**, sauf `GET /profil`,
`GET /consentements` et `POST /consentements/rgpd`. L'assistant IA exige en plus un compte
`ACTIF` : un élève qui attend l'accord parental reçoit **403**.

## Démonstration dans `/docs`

1. `POST /auth/inscription` avec `consentement_rgpd: true`, puis `POST /auth/connexion`.
2. `PUT /profil/apprenant` avec une date de naissance de moins de 15 ans et `email_parent` :
   le compte reste `EN_ATTENTE_ACTIVATION` ; l'e-mail au parent s'affiche dans la console.
3. `POST /assistant/questions` : **403** (compte pas encore activé).
4. Avec le jeton du lien : `POST /consentements/parental/consulter`, puis
   `POST /consentements/parental/decision` avec `CONFIRME` et l'attestation.
5. `GET /profil` : `ACTIF`, étape `ESPACE`. `GET /consentements` : décisions datées.

## Hypothèses à valider

- Vérification du parent par simple lien e-mail (H4), seuil de 15 ans.
- Lien valable 7 jours (Q-26) ; 3 envois par 24 h.
- Texte d'information RGPD (C1) et texte de l'e-mail au parent : provisoires.
- Retrait de l'accord par le parent une fois donné : non prévu (demande d'authentifier le
  parent, à voir au Sprint 5).
- Fin du CHECK `decision = vrai` (Q-08) : voir ADR-13.

## Impact sur le frontend

- Inscription : envoyer `consentement_rgpd` (le front envoie aujourd'hui `consentementRgpd`
  vers `/auth/register` : écart de contrat déjà signalé).
- Profil apprenant : champ « e-mail d'un parent » si l'âge saisi est inférieur à 15 ans.
- Nouvelles pages : redonner son consentement, réponse du parent (`/consentement-parental/{jeton}`).

## Tests

`tests/test_parcours_consentements.py` (dont `test_parcours_complet_eleve_de_moins_de_15_ans`).
`tests/test_consentements.py` : le retrait (`decision = faux`) est désormais accepté.
